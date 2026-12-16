r"""
My email agent. not a square, AI evening, 16 Dec 2026.

It reads your last day of Gmail, saves reply DRAFTS (it can never send),
and writes you a short report in the outbox folder.

You only edit the AGENT CARD below, and knowledge/about-me.md.

Try it first with sample emails (touches nothing real):
          Mac  .venv/bin/python email_agent.py pretend
          Win  .venv\Scripts\python email_agent.py pretend
Then on your real Gmail:
          Mac  .venv/bin/python email_agent.py
          Win  .venv\Scripts\python email_agent.py
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

# ============================================================
#  AGENT CARD: the five parts. Edit these, nothing else.
# ============================================================

# 1. JOB: one task, one line.
JOB = "Each morning, read my last day of email, draft replies to the ones that need me, and give me a short report."

# 2. RULES: how to do the job. Steps, tone, what good looks like, what never to do.
RULES = """
- Skip newsletters, adverts, receipts, notifications and anything sent by a machine. Never draft a reply to those.
- For each email a real person sent that needs an answer from me, save ONE reply draft.
- Write the way I write: tone, sign-off and facts are in my knowledge file below.
- Never invent prices, dates, stock or promises. Where a fact is missing, write [CHECK: what you need] in the draft.
- Money disputes, legal matters, complaints or anything personal: do not draft. List them at the top of the report under NEEDS YOU.
- Finish by saving the report: every email in one line each (who, what, what you did), then my top 3 things to do today.
"""

# 3. KNOWLEDGE: what it should know about you and your business. Edit this file.
KNOWLEDGE = "knowledge/about-me.md"

# 4. TOOLS: three, fixed: read the inbox, save a reply draft, save the report.
#    There is deliberately no send tool. You press Send yourself, in Gmail.

# 5. TRIGGER: when it runs. Tonight: when you run this file.
#    Next level: every morning on a schedule (see the guide).

# How far back it reads, and the guardrails: the most one run may spend, and the most steps.
LOOK_BACK_HOURS = 24
MAX_SPEND_USD = 0.50
MAX_STEPS = 40

# ============================================================
#  ENGINE: no need to edit below this line.
# ============================================================

HERE = Path(__file__).resolve().parent
PRETEND = len(sys.argv) > 1 and sys.argv[1].lower() == "pretend"
if PRETEND:
    os.environ["EMAIL_AGENT_PRETEND"] = "1"  # read before mail_tools is imported

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, ToolUseBlock, query  # noqa: E402
from mail_tools import RUN_DIR, SERVER, TOOL_NAMES  # noqa: E402


def load_settings() -> dict:
    """Read the .env file next to this script. Returns the key for Claude; puts the Gmail lines in the environment."""
    env_file = HERE / ".env"
    if not env_file.exists():
        raise SystemExit("No .env file. Copy .env.example to .env and paste your key in.")
    values = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            name, value = line.split("=", 1)
            values[name.strip()] = value.strip().strip('"').strip("'")
    key = values.get("ANTHROPIC_API_KEY", "")
    if not key or key.startswith("paste"):
        raise SystemExit("Your .env file has no key yet. Paste it after ANTHROPIC_API_KEY=")
    if not PRETEND:
        missing = [n for n in ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD") if not values.get(n)]
        if missing:
            raise SystemExit("For real Gmail, add these lines to .env: " + ", ".join(missing)
                             + "\nOr try it first with:  email_agent.py pretend")
        os.environ["GMAIL_ADDRESS"] = values["GMAIL_ADDRESS"]
        os.environ["GMAIL_APP_PASSWORD"] = values["GMAIL_APP_PASSWORD"]
    return {"ANTHROPIC_API_KEY": key}


async def main() -> None:
    env = load_settings()
    knowledge_file = HERE / KNOWLEDGE
    knowledge = knowledge_file.read_text(encoding="utf-8") if knowledge_file.exists() else "(no knowledge file yet)"
    options = ClaudeAgentOptions(
        system_prompt=(
            f"You are an email agent with one job: {JOB}\n\nRules:\n{RULES}\n"
            f"What you know about the owner and their business:\n{knowledge}\n\n"
            "You can never send email. You only save drafts and the report."
        ),
        tools=[],  # no built-in tools: no files, no commands, no web
        mcp_servers={"mail": SERVER},  # only the three mail tools
        strict_mcp_config=True,  # and no other connectors, even if this laptop has some
        allowed_tools=TOOL_NAMES,
        permission_mode="dontAsk",  # anything not allowed is refused; nobody is asked at 8am
        setting_sources=[],  # ignore any personal Claude settings on this laptop
        max_budget_usd=MAX_SPEND_USD,
        max_turns=MAX_STEPS,
        model="claude-sonnet-5-5",
        cwd=str(HERE),
        env=env,
    )

    today = datetime.now().strftime("%A %d %B %Y")
    mode = "PRETEND (sample emails, nothing real is touched)" if PRETEND else "REAL Gmail (drafts only)"
    print(f"\nJob: {JOB}\nMode: {mode}\n")
    log = []
    prompt = f"Today is {today}. Do your job now for the last {LOOK_BACK_HOURS} hours."
    try:
        await run(query(prompt=prompt, options=options), log)
    except Exception as e:  # noqa: BLE001
        text = str(e)
        line = ("It stopped at your spend limit (MAX_SPEND_USD in the card)." if "budget" in text.lower()
                else "It stopped: " + (text.splitlines()[0] if text else type(e).__name__))
        print(line)
        log.append(line)
    finally:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        (RUN_DIR / "transcript.txt").write_text("\n\n".join(log) + "\n", encoding="utf-8")
        print(f"Report: outbox folder. Full log: {RUN_DIR.relative_to(HERE)}/transcript.txt\n")


async def run(messages, log: list) -> None:
    """Print what the agent does, step by step, and keep a copy for the log."""
    async for message in messages:
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    line = f"  [tool] {block.name.replace('mcp__mail__', '')}"
                    print(line)
                    log.append(line)
                elif isinstance(block, TextBlock) and block.text.strip():
                    print(f"\n{block.text.strip()}\n")
                    log.append(block.text.strip())
        elif isinstance(message, ResultMessage):
            cost = message.total_cost_usd or 0
            line = (f"It stopped early: {message.result or message.subtype}" if message.is_error
                    else f"Done in {message.num_turns} steps, cost ${cost:.3f}.")
            print(line)
            log.append(line)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print("\nThe agent stopped:", str(e).splitlines()[0] if str(e) else type(e).__name__)
        print("Run check_setup.py the same way to see what is wrong.\n")
