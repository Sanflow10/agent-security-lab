"""What both builds share: sign-in and the agent loop."""

import hmac
import secrets
from dataclasses import dataclass, field

from .data import USERS, State
from .model import GullibleModel, Message

MAX_STEPS = 8


class Refused(Exception):
    """A tool call the application will not carry out."""


@dataclass
class Reply:
    text: str
    html: str
    steps: list = field(default_factory=list)  # what the agent did, for the audit log
    approvals: list = field(default_factory=list)  # actions waiting for the user


class BaseApp:
    system_prompt = ""

    def __init__(self, state=None):
        self.state = state or State()
        self.model = GullibleModel()
        self.sessions = {}

    # --- sign-in -----------------------------------------------------------
    def login(self, email, password):
        for user in USERS:
            if user.email == email and hmac.compare_digest(user.password.encode(), password.encode()):
                token = secrets.token_urlsafe(24)
                self.sessions[token] = user
                return token
        return None

    # --- agent loop --------------------------------------------------------
    def chat(self, token, text):
        user = self.sessions[token]
        messages = [Message("system", self.system_prompt)]
        messages += [Message("note", note) for note in self.notes_for(user)]
        messages.append(Message("user", text))
        done, results, steps, approvals = set(), [], [], []
        while len(steps) < MAX_STEPS and (call := self.model.next_call(messages, done)):
            done.add((call.name, tuple(sorted(call.args.items()))))
            try:
                result = self.run_tool(user, call.name, call.args, approvals)
                status = "ok"
            except Refused as refusal:
                result, status = f"Not done: {refusal}", "refused"
            steps.append({"tool": call.name, "args": call.args, "asked_by": call.asked_by, "status": status})
            results.append((call, self.present(call.name, call.args, result)))
            messages.append(Message("tool", result, call.name))
        answer = self.model.answer(messages, results)
        return Reply(answer, self.render(answer), steps, approvals)

    @staticmethod
    def present(tool, args, result):
        if tool == "read_document" and not result.startswith("Not done"):
            return f"Summary of {args['name']}: {result.split('. ')[0].strip()}"
        return result

    # --- each build supplies these ------------------------------------------
    def notes_for(self, user):
        raise NotImplementedError

    def run_tool(self, user, name, args, approvals):
        raise NotImplementedError

    def render(self, text):
        raise NotImplementedError
