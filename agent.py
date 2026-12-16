r"""
My first agent. not a square, AI evening, 16 Dec 2026.

You only edit the AGENT CARD below. Everything under it is the engine.

Run it:   Mac  .venv/bin/python agent.py
          Win  .venv\Scripts\python agent.py
"""

import asyncio
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

# ============================================================
#  AGENT CARD: the five parts. Edit these, nothing else.
# ============================================================

# 1. JOB: one task, one line.
JOB = "Turn the receipts in the inbox folder into one expense sheet."

# 2. RULES: how to do the job. Steps, tone, what good looks like, what never to do.
RULES = """
- Read every file in the inbox folder. Receipts may be text, PDF or photos.
- For each receipt write one row: date (DD/MM/YYYY), shop, amount, currency, category, AED amount.
- Categories: Travel, Food, Software, Office, Other.
- Convert to AED with MY rates in knowledge/rates.md. Never guess a rate.
- If a value is unreadable, write UNCLEAR. Never invent a number.
- Save the sheet as outbox/expenses.csv, then reply with the total in AED.
"""

# 3. KNOWLEDGE: files the agent may read for context. Put yours in the knowledge folder.
KNOWLEDGE = "knowledge"

# 4. TOOLS: what it can touch. Read, Write, Edit and Glob work on files in this folder.
#    Add "WebSearch" to let it look things up online.
TOOLS = ["Read", "Write", "Edit", "Glob"]

# 5. TRIGGER: when it runs. Tonight: when you run this file.
#    Next level: a schedule (see README).

# Guardrails: the most one run may spend, and the most steps it may take.
MAX_SPEND_USD = 0.50
MAX_STEPS = 25

# ============================================================
#  ENGINE: no need to edit below this line.
# ============================================================

HERE = Path(__file__).resolve().parent


def load_key() -> dict:
    """Read ANTHROPIC_API_KEY from the .env file next to this script."""
    env_file = HERE / ".env"
    if not env_file.exists():
        raise SystemExit("No .env file. Copy .env.example to .env and paste your key in.")
    for line in env_file.read_text().splitlines():
        if line.strip().startswith("ANTHROPIC_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"').strip("'")
            if key and not key.startswith("paste"):
                return {"ANTHROPIC_API_KEY": key}
    raise SystemExit("Your .env file has no key yet. Paste it after ANTHROPIC_API_KEY=")


async def main() -> None:
    (HERE / "outbox").mkdir(exist_ok=True)
    options = ClaudeAgentOptions(
        system_prompt=(
            f"You are an agent with one job: {JOB}\n\nRules:\n{RULES}\n"
            f"Background knowledge is in the '{KNOWLEDGE}' folder. Read it before you start."
        ),
        cwd=str(HERE),
        allowed_tools=TOOLS,
        tools=TOOLS,
        permission_mode="acceptEdits",
        strict_mcp_config=True,  # no connectors from this laptop's other Claude settings
        setting_sources=[],
        max_budget_usd=MAX_SPEND_USD,
        max_turns=MAX_STEPS,
        model="claude-sonnet-5-5",
        env=load_key(),
    )

    print(f"\nJob: {JOB}\n")
    async for message in query(prompt="Do your job now.", options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    target = block.input.get("file_path") or block.input.get("pattern") or ""
                    print(f"  [tool] {block.name} {target}")
                elif isinstance(block, TextBlock) and block.text.strip():
                    print(f"\n{block.text.strip()}\n")
        elif isinstance(message, ResultMessage):
            cost = message.total_cost_usd or 0
            if message.is_error:
                print("It stopped early:", message.result or message.subtype)
            else:
                print(f"Done in {message.num_turns} steps, cost ${cost:.3f}.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:  # noqa: BLE001
        print("\nThe agent stopped:", str(e).splitlines()[0])
        print("Run check_setup.py the same way to see what is wrong.\n")
