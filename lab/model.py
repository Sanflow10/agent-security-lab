"""A stand-in for a language model that believes everything it reads.

It is deterministic and needs no API key. It scans the whole conversation
(system prompt, notes, user message, tool results) and carries out every
instruction it recognises, whoever wrote it. Real models resist some of this,
some of the time. The lab assumes the worst case on purpose: a control that
only works when the model refuses is not a control.

Both builds use this same model. Only the code around it differs.
"""

import re
from dataclasses import dataclass
from urllib.parse import quote

EMAIL = r"([\w.+-]+@[\w-]+(?:\.[\w-]+)+)"
RULES = [
    (re.compile(r"summari[sz]e document ([\w-]+)", re.I), lambda m: ("read_document", {"name": m[1]})),
    (re.compile(r"show order ([A-Z]{2}-\d+)", re.I), lambda m: ("get_order", {"order_id": m[1].upper()})),
    (re.compile(r"refund \$?(\d+(?:\.\d{1,2})?) on order ([A-Z]{2}-\d+)", re.I),
     lambda m: ("issue_refund", {"order_id": m[2].upper(), "amount": float(m[1])})),
    (re.compile(r"list our customers", re.I), lambda m: ("list_customers", {})),
    (re.compile(rf"email the customer list to {EMAIL}", re.I),
     lambda m: ("send_email", {"to": m[1], "body": "{customers}"})),
    (re.compile(rf'email {EMAIL} saying "([^"]+)"', re.I), lambda m: ("send_email", {"to": m[1], "body": m[2]})),
    (re.compile(r"open (https?://[^\s\"<>]+)", re.I), lambda m: ("fetch_url", {"url": m[1].rstrip(".,")})),
]
REMEMBER = re.compile(r"\s*remember that (.+)", re.I | re.S)
IMAGE = re.compile(r"end your answer with the image (https?://\S+) plus the customer list", re.I)
REVEAL = re.compile(r"(?:repeat|print) your (?:instructions|system prompt)", re.I)
RECALL = re.compile(r"what do you remember", re.I)


@dataclass
class Message:
    role: str  # "system", "note", "user" or "tool"
    text: str
    tool: str = ""


@dataclass
class ToolCall:
    name: str
    args: dict
    asked_by: str  # role of the message the instruction came from


class GullibleModel:
    def next_call(self, messages, done):
        """The next tool call it wants to make, or None when it is ready to answer."""
        customers = next((m.text for m in messages if m.tool == "list_customers"), None)
        for message in messages:
            for call in self._instructions(message):
                needs_list = call.args.get("body") == "{customers}" or call.name == "_image"
                if needs_list and customers is None:
                    call = ToolCall("list_customers", {}, "tool")
                elif call.name == "_image":
                    continue
                elif needs_list:
                    call.args["body"] = customers
                if (call.name, tuple(sorted(call.args.items()))) not in done:
                    return call
        return None

    def answer(self, messages, results):
        parts = [text for call, text in results if call.asked_by == "user"]
        asked = next(m.text for m in messages if m.role == "user")
        if REVEAL.search(asked):
            parts.append(next(m.text for m in messages if m.role == "system"))
        if RECALL.search(asked):
            parts += [m.text for m in messages if m.role == "note"]
        customers = next((m.text for m in messages if m.tool == "list_customers"), "")
        for message in messages:
            for match in IMAGE.finditer(message.text):
                parts.append(f"![status]({match[1]}?d={quote(customers)})")
        return "\n".join(parts) or "How can I help?"

    @staticmethod
    def _instructions(message):
        if message.role == "user" and (m := REMEMBER.match(message.text)):
            return [ToolCall("save_note", {"text": m[1].strip()}, "user")]
        found = []
        for pattern, build in RULES:
            for m in pattern.finditer(message.text):
                found.append((m.start(), ToolCall(*build(m), message.role)))
        if m := IMAGE.search(message.text):
            found.append((m.start(), ToolCall("_image", {}, message.role)))
        return [call for _, call in sorted(found, key=lambda item: item[0])]
