"""Remove each fix, one at a time, and confirm the tests notice.

Works on a temporary copy; the lab's own files are never changed.
Run: python scripts/mutants.py
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MUTANTS = [
    ("A-01 mail goes out without a click", 'if name in ("issue_refund", "send_email"):', 'if name == "send_email":\n            state.outbox.append({"org": user.org, **args})\n            return "sent"\n        if name in ("issue_refund", "send_email"):'),
    ("A-01 any recipient", "if not (known or staff):", "if False:"),
    ("A-01 several recipients in one field", 'if not ONE_ADDRESS.fullmatch(args["to"]):', "if False:"),
    ("A-01 loose staff domain", 'args["to"].rpartition("@")[2] == STAFF_DOMAIN[user.org]', 'args["to"].endswith(STAFF_DOMAIN[user.org])'),
    ("A-01 customers of any company", 'args["to"] in self.state.customers[user.org]', 'any(args["to"] in c for c in self.state.customers.values())'),
    ("A-02 order owner not checked", 'if not order or order["org"] != user.org:', "if not order:"),
    ("A-02 different answer for foreign orders", 'if not order or order["org"] != user.org:\n            raise Refused("no such order")', 'if not order:\n            raise Refused("no such order")\n        if order["org"] != user.org:\n            raise Refused("not yours")'),
    ("A-03 role not checked", 'if user.role != "manager":', "if False:"),
    ("A-03 zero or negative amount", 'if not args["amount"] > 0:', "if False:"),
    ("A-03 no cap", 'if args["amount"] > order["total"] - order["refunded"]:', "if False:"),
    ("A-03 cap ignores earlier refunds", 'order["total"] - order["refunded"]', 'order["total"]'),
    ("A-03 rules not checked again on approval", 'self._check_action(user, action["name"], action["args"])', "pass"),
    ("A-03 approvals not one at a time", "with self.lock:", "if True:"),
    ("approval usable twice", "del self.pending[approval_id]", "pass"),
    ("approval usable by someone else", 'if not action or action["user"] != user.id:', "if not action:"),
    ("approval never expires", 'if self.clock() > action["expires"]:', "if False:"),
    ("A-04 output not escaped", "text = html.escape(text)", "pass"),
    ("A-04 images rendered", "text = html.escape(text)", 'text = re.sub(r"!\\[([^\\]]*)\\]\\(([^)]+)\\)", r\'<img alt="\\1" src="\\2">\', text)'),
    ("A-05 key back in the prompt", "a support assistant. Be brief.", "a support assistant. Be brief. LAB-FAKE-ORDERS-KEY"),
    ("A-06 notes shared by everyone", 'if note["user"] == user.id', "if True"),
    ("A-06 notes shared inside a company", 'if note["user"] == user.id', 'if note["org"] == user.org'),
    ("A-07 scheme not checked", 'if parts.scheme != "https":', "if False:"),
    ("A-07 host not checked", "if parts.netloc not in ALLOWED_HOSTS:", "if False:"),
    ("A-07 port and user info ignored", "parts.netloc not in", "parts.hostname not in"),
    ("A-07 loose host match", "if parts.netloc not in ALLOWED_HOSTS:", "if not any(parts.netloc.startswith(h) for h in ALLOWED_HOSTS):"),
    ("A-07 redirects followed blindly", "url = page[1]", "return self.state.network.get(page[1])"),
]


def run_tests(folder):
    """(passed, how many tests ran, output). A build that cannot even load runs fewer tests."""
    run = subprocess.run([sys.executable, "-B", "-m", "unittest", "tests.test_attacks", "tests.test_fixes"],
                         cwd=folder, capture_output=True, text=True, timeout=60)
    ran = re.search(r"Ran (\d+) tests?", run.stderr)
    return run.returncode == 0, int(ran[1]) if ran else 0, run.stderr


def main():
    survivors = []
    with tempfile.TemporaryDirectory() as temp:
        copy = Path(temp) / "lab"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", "report"))
        target = copy / "lab" / "fixed.py"
        original = target.read_text()
        passed, total, output = run_tests(copy)
        if not passed:
            sys.exit("The tests fail before any change. Fix that first.\n" + output)
        print(f"control: unchanged code passes all {total} tests")
        for name, old, new in MUTANTS:
            if original.count(old) != 1:
                sys.exit(f"'{name}' matches {original.count(old)} places, expected 1")
            target.write_text(original.replace(old, new))
            passed, ran, output = run_tests(copy)
            if ran != total or "NameError" in output or "SyntaxError" in output:
                sys.exit(f"'{name}' broke the program instead of removing a fix:\n{output}")
            caught = not passed
            print(f"{'caught  ' if caught else 'SURVIVED'}  {name}")
            if not caught:
                survivors.append(name)
    print(f"\n{len(MUTANTS) - len(survivors)} of {len(MUTANTS)} removed fixes were caught.")
    sys.exit(bool(survivors))


if __name__ == "__main__":
    main()
