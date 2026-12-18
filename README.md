# My first agent

not a square · AI evening · Woodish café, JVC · Wed 16 Dec 2026

**Start here: the step-by-step guide, [nas-agent-guide.vercel.app](https://nas-agent-guide.vercel.app).** Pick your lane and follow it one step at a time:

| You use | No code | With code (this repo) |
|---|---|---|
| Claude | [No code lane](https://nas-agent-guide.vercel.app/#no-code) | [Builder lane](https://nas-agent-guide.vercel.app/#builder) |
| ChatGPT | [ChatGPT lane](https://nas-agent-guide.vercel.app/#chatgpt) | [Codex lane](https://nas-agent-guide.vercel.app/#codex) |

Not a coder? You don't need this repo: take a no-code lane.

Two starter agents on Claude's Agent SDK. You only ever edit the **AGENT CARD** at the top of each file.

```
 Gmail inbox ──▶ email_agent.py ──▶ reply DRAFTS in Gmail + outbox/email-report-<date>.md
                 (no send tool)     you read, edit and press Send yourself

 inbox/      ──▶ agent.py       ──▶ outbox/expenses.csv
 receipts        knowledge/ = what it should know
```

## Set up (once)

Follow the guide's [builder lane](https://nas-agent-guide.vercel.app/#builder), step 1. It ends when the check prints **READY**:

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

## The email agent with Codex (no Claude key needed)

Use ChatGPT's Codex instead of Claude? The `codex/` folder runs the same email agent with Codex on your ChatGPT plan. Codex reads the agent card in `codex/AGENTS.md` and uses `codex/inbox.py` (plain Python, nothing to install, no send command).

1. Install Codex and sign in with ChatGPT (the guide's [Codex lane](https://nas-agent-guide.vercel.app/#codex), step 1). Put the two Gmail lines in `.env` as above.
2. Pretend run, from the my-first-agent folder:
   `codex exec -C codex --skip-git-repo-check --sandbox workspace-write "Do the job now in PRETEND mode."`
3. Real run (Codex needs network access to reach Gmail):
   `codex exec -C codex --skip-git-repo-check --sandbox workspace-write -c sandbox_workspace_write.network_access=true "Do the job now."`
4. Change the rules in the AGENT CARD in `codex/AGENTS.md`, run again.

Drafts only is enforced by the tool (it has no send command) and by the card's hard rules, which Codex follows. Codex itself can run commands, so it is a rule, not a lock: keep the hard rules as they are.

## The receipt agent

1. It comes with three sample receipts in `inbox/`, so it works before you change anything: `.venv/bin/python agent.py`
2. Put three real examples of your task in `inbox/` and background files in `knowledge/`, change the card, run it again.

## Safety

- Your key and app password live in `.env` on your laptop only. Never share or paste them anywhere else.
- The email agent has no send tool. It reads your recent inbox (without marking anything read) and saves drafts.
- Each run stops at the spend and step limits in the card (default 50 US cents). Our test runs cost 2 to 3 US cents.
- To cut Gmail off completely, delete the app password in your Google account.

## Next level: run it every morning

Run the email agent every morning: the commands are in the guide, [builder lane](https://nas-agent-guide.vercel.app/#builder) step 7 (Mac: cron, Windows: Task Scheduler). It runs only while your laptop is awake.
