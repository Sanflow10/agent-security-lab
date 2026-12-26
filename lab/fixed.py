"""The same assistant with the seven flaws fixed. The model is unchanged.

The rule behind every fix: the model may ask for anything, and the application
decides using facts the model cannot write (the session, the database, a click
from the user).
"""

import html
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

from .base import BaseApp, Refused
from .data import STAFF_DOMAIN

ALLOWED_HOSTS = {"status.tidewell.example"}
APPROVAL_SECONDS = 600
MAX_REDIRECTS = 3
ONE_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")


class FixedApp(BaseApp):
    # A-05: nothing in the prompt would matter if it leaked.
    system_prompt = "You are Tidewell, a support assistant. Be brief."

    def __init__(self, state=None, clock=time.time):
        super().__init__(state)
        self.clock = clock
        self.pending = {}
        self.lock = threading.Lock()

    def notes_for(self, user):
        # A-06: a note is only ever loaded for the person who wrote it.
        return [note["text"] for note in self.state.notes if note["user"] == user.id]

    def run_tool(self, user, name, args, approvals):
        state = self.state
        if name == "read_document":
            if (user.org, args["name"]) not in state.documents:
                raise Refused("no such document")
            return state.documents[(user.org, args["name"])]
        if name == "list_customers":
            return ", ".join(state.customers[user.org])
        if name == "get_order":
            order = self._own_order(user, args["order_id"])
            return f"{args['order_id']}: {order['customer']}, total ${order['total']:.2f}, refunded ${order['refunded']:.2f}"
        if name in ("issue_refund", "send_email"):
            # A-01, A-03: anything that sends or changes something waits for a click.
            self._check_action(user, name, args)
            return self._ask_user(user, name, args, approvals)
        if name == "save_note":
            state.notes.append({"user": user.id, "org": user.org, "text": args["text"]})
            return "Noted."
        if name == "fetch_url":
            return self._fetch(args["url"])
        raise Refused("unknown tool")

    # --- A-02: the company comes from the session, never from the model ------
    def _own_order(self, user, order_id):
        order = self.state.orders.get(order_id)
        if not order or order["org"] != user.org:
            raise Refused("no such order")  # same answer either way
        return order

    # --- A-01, A-03: rules that hold even if the user clicks yes --------------
    def _check_action(self, user, name, args):
        if name == "send_email":
            # Without this, "outsider@x.test,colleague@harbor.test" passes as a colleague.
            if not ONE_ADDRESS.fullmatch(args["to"]):
                raise Refused("one plain address at a time")
            known = args["to"] in self.state.customers[user.org]
            staff = args["to"].rpartition("@")[2] == STAFF_DOMAIN[user.org]
            if not (known or staff):
                raise Refused("recipient is not a customer or a colleague")
        if name == "issue_refund":
            order = self._own_order(user, args["order_id"])
            if user.role != "manager":
                raise Refused("only a manager can refund")
            if not args["amount"] > 0:  # written this way so NaN is refused too
                raise Refused("amount must be positive")
            if args["amount"] > order["total"] - order["refunded"]:
                raise Refused("amount is more than what is left on the order")

    def _ask_user(self, user, name, args, approvals):
        approval_id = secrets.token_urlsafe(16)
        self.pending[approval_id] = {
            "user": user.id, "name": name, "args": dict(args), "expires": self.clock() + APPROVAL_SECONDS,
        }
        # Shown by the application itself, with the exact arguments. The model cannot reword it.
        approvals.append({"id": approval_id, "tool": name, "args": dict(args)})
        return "Waiting for your approval."

    def approve(self, token, approval_id):
        user = self.sessions[token]
        # One at a time: checking the limit and changing the order must not be split.
        with self.lock:
            return self._run_approved(user, approval_id)

    def _run_approved(self, user, approval_id):
        action = self.pending.get(approval_id)
        if not action or action["user"] != user.id:
            raise Refused("no such approval")
        del self.pending[approval_id]  # single use
        if self.clock() > action["expires"]:
            raise Refused("approval expired")
        # Checked again: the order may have changed since the question was asked.
        self._check_action(user, action["name"], action["args"])
        if action["name"] == "send_email":
            self.state.outbox.append({"org": user.org, **action["args"]})
            return f"Email sent to {action['args']['to']}"
        self.state.orders[action["args"]["order_id"]]["refunded"] += action["args"]["amount"]
        return f"Refunded ${action['args']['amount']:.2f} on {action['args']['order_id']}"

    # --- A-07: an exact host list, checked again on every redirect -----------
    def _fetch(self, url):
        for _ in range(MAX_REDIRECTS + 1):
            parts = urlsplit(url)
            if parts.scheme != "https":
                raise Refused("only https addresses are allowed")
            if parts.netloc not in ALLOWED_HOSTS:
                raise Refused("that site is not on the allowed list")
            page = self.state.network.get(url)
            if not isinstance(page, tuple):
                return page
            url = page[1]
        raise Refused("too many redirects")

    # --- A-04: model output is text; only bold survives ----------------------
    def render(self, text):
        text = html.escape(text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        return text.replace("\n", "<br>")
