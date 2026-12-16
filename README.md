# My first agent

not a square · AI evening · Woodish café, JVC · Wed 16 Dec 2026

Two starter agents on Claude's Agent SDK. You only ever edit the **AGENT CARD** at the top of each file.

```
 Gmail inbox ──▶ email_agent.py ──▶ reply DRAFTS in Gmail + outbox/email-report-<date>.md
                 (no send tool)     you read, edit and press Send yourself

 inbox/      ──▶ agent.py       ──▶ outbox/expenses.csv
 receipts        knowledge/ = what it should know
```

## Before the evening (once, at home)

Follow the guide's builder lane, step 1. It ends when the check prints **READY**:

- Mac: `.venv/bin/python check_setup.py`
- Windows: `.venv\Scripts\python check_setup.py`

For the email agent, add two lines to `.env` (make the app password at myaccount.google.com/apppasswords, with 2-Step Verification on):

```
GMAIL_ADDRESS=you@gmail.com
GMAIL_APP_PASSWORD=abcd efgh ijkl mnop
```

## The email agent

1. Try it on five sample emails first (touches nothing real): `.venv/bin/python email_agent.py pretend`
2. Put your business, tone and facts in `knowledge/about-me.md`.
3. Change the rules in the AGENT CARD in `email_agent.py`.
4. Run it on your Gmail: `.venv/bin/python email_agent.py`, then open Gmail Drafts.
5. Not right? Change one rule and run it again. That loop is the whole skill.

Windows: use `.venv\Scripts\python` in place of `.venv/bin/python`.

## The receipt agent

1. It comes with three sample receipts in `inbox/`, so it works before you change anything: `.venv/bin/python agent.py`
2. Put three real examples of your task in `inbox/` and background files in `knowledge/`, change the card, run it again.

## Safety

- Your key and app password live in `.env` on your laptop only. Never share or paste them anywhere else.
- The email agent has no send tool. It reads your recent inbox (without marking anything read) and saves drafts.
- Each run stops at the spend and step limits in the card (default 50 US cents). Our test runs cost 2 to 3 US cents.
- To cut Gmail off completely, delete the app password in your Google account.

## Next level, after the night

Run the email agent every weekday morning: the commands are in the guide, builder lane step 7 (Mac: cron, Windows: Task Scheduler). It runs only while your laptop is awake.
