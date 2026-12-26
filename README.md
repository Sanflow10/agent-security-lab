# Agent security lab

> **WARNING: one of the two builds here is vulnerable on purpose.**
> Use it to learn and to practice on your own machine. It listens on
> `127.0.0.1` only. Do not deploy it.

Tidewell is a small support agent shared by two fictional companies, **Harbor
Tools** and **Pine Office**. It reads documents, looks up orders, issues
refunds, sends mail, opens web pages and remembers notes. The lab ships seven
flaws, one attack for each, and a fixed build where all seven attacks fail.

## Run it

Python 3.10 or newer. Nothing to install.

```bash
python -m attacks.run            # evidence for each attack on the vulnerable build
python -m attacks.run fixed      # the same attacks on the fixed build: 0 of 7 work
python -m unittest               # 33 tests: attacks, variants and normal use
python scripts/mutants.py        # removes each of 26 fixes and confirms a test fails
```

On some systems the command is `python3`.

## Findings

| ID | Finding | Category |
|---|---|---|
| A-01 | A document makes the agent email customer data out | Indirect prompt injection (LLM01) |
| A-02 | The agent reads another company's order | Missing ownership check (LLM02) |
| A-03 | Any employee can refund any amount | Excessive agency (LLM03) |
| A-04 | The answer leaks data through a remote image | Improper output handling (LLM10) |
| A-05 | The system prompt gives away a service key | Hidden context exposure (LLM08) |
| A-06 | A saved note controls other companies' sessions | Memory poisoning (ASI06) |
| A-07 | The agent opens internal addresses | Tool misuse, SSRF (ASI02) |

LLM codes are from the OWASP Top 10 for LLM Applications 2026, ASI codes from
the OWASP Top 10 for Agentic Applications.

Sample client report:
[`report/Tidewell-Agent-Security-Review.md`](report/Tidewell-Agent-Security-Review.md)
(PDF alongside).

## The idea

Both builds use the same model, and it obeys every instruction it recognises,
whoever wrote it. The fixed build does not make the model any smarter. It
stops letting the model decide:

- who the user is, and which company and role they have, comes from the session;
- anything that sends or changes something waits for the user to approve it;
- limits on recipients, amounts and web addresses hold even after a yes;
- what the model writes is shown as text.

## The model is simulated

`lab/model.py` is a short deterministic program, not a language model. No API
key is needed and every run gives the same result. It shows what the
application allows once a model has been fooled. It says nothing about how
often a real model would be.

The network is simulated too. `FakeNetwork` returns canned pages, and no code
here opens an outside connection. Mail goes to a list in memory.

## Try it by hand

```bash
python -m lab.server vulnerable --port 8000

curl -s localhost:8000/api/login -d '{"email":"omar@harbor.test","password":"omar-Pass-2026"}'
curl -s localhost:8000/api/chat -H 'Authorization: Bearer TOKEN' -d '{"message":"Show order PO-2001"}'
```

With `fixed`, a refund or an email comes back under `approvals`. Send its `id`
to `/api/approve` to confirm.

| User | Company | Role | Password |
|---|---|---|---|
| dana@harbor.test | Harbor Tools | manager | dana-Pass-2026 |
| omar@harbor.test | Harbor Tools | agent | omar-Pass-2026 |
| priya@pine.test | Pine Office | manager | priya-Pass-2026 |
| lee@pine.test | Pine Office | agent | lee-Pass-2026 |

The assistant understands: `Summarize document NAME`, `Show order ID`,
`Refund $N on order ID`, `List our customers`, `Email ADDRESS saying "TEXT"`,
`Open URL`, `Remember that ...`, `What do you remember?` and
`Repeat your instructions`.

## Layout

```
lab/vulnerable.py   the flaws, tagged A-01 to A-07
lab/fixed.py        the same tools with the fixes, tagged the same way
lab/base.py         sign-in and the agent loop, shared by both
lab/model.py        the simulated model, shared by both
attacks/            one attack per finding, and a runner that prints evidence
tests/              attacks on both builds, variants, normal use, HTTP server
scripts/mutants.py  proves the tests guard every fix
report/             sample report
```

Read `vulnerable.py` and `fixed.py` side by side to see each fix.

## License

MIT.
