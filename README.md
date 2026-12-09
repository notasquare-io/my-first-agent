# My first agent

not a square · AI evening · Woodish café, JVC · Wed 16 Dec 2026

```
 inbox/  ──▶  agent.py  ──▶  outbox/
 your files   the agent card    what it made
              (5 parts)
              knowledge/ = what it should know
```

## Before the evening (once, at home)

Follow the setup email. Finish when the check prints **READY**:

- Mac: `.venv/bin/python check_setup.py`
- Windows: `.venv\Scripts\python check_setup.py`

## On the night

1. Open `agent.py`. Change only the **AGENT CARD**: job, rules, knowledge, tools.
2. Put three real examples of your task in `inbox/`. Put background files in `knowledge/`.
3. Run `.venv/bin/python agent.py` (Windows: `.venv\Scripts\python agent.py`). Read what it made in `outbox/`.
4. Not right? Change a rule and run it again. That loop is the whole skill.

It comes with three sample receipts, so it works before you change anything.

## Safety

- Your key lives in `.env` on your laptop only. Never share or paste it anywhere else.
- Each run stops at the spend and step limits in the card (default 50 US cents, 25 steps).
- The agent works on the files in this folder. It has no email, web or command access unless you add those tools.

## Next level, after the night

Trigger: run it on a schedule (Mac/Linux: cron, Windows: Task Scheduler), so it works while you don't.
