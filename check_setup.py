r"""
Setup check for the AI evening. Run:  Mac  .venv/bin/python check_setup.py
      Win  .venv\Scripts\python check_setup.py
It prints READY when your laptop is set for the 16th. It costs under 1 US cent.
"""

import asyncio
import sys
from pathlib import Path


def fail(step: str, fix: str) -> None:
    print(f"\nNOT READY at step {step}.\nFix: {fix}\n")
    sys.exit(1)


print("1/4  Python version ...", end=" ")
if sys.version_info < (3, 10):
    fail("1", f"You have Python {sys.version.split()[0]}. Install 3.10 or newer from python.org.")
print(sys.version.split()[0], "ok")

print("2/4  Agent SDK installed ...", end=" ")
try:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query
except ImportError:
    fail("2", "Run the install line from the email again, inside this folder.")
print("ok")

print("3/4  API key in .env ...", end=" ")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import load_key  # noqa: E402

env = load_key()
if not env["ANTHROPIC_API_KEY"].startswith("sk-ant-"):
    fail("3", "That does not look like a Claude API key. It starts with sk-ant-")
print("found (not shown)")

print("4/4  Talking to Claude ...", end=" ", flush=True)


async def ping() -> str:
    """Return '' when Claude answers, otherwise the reason it did not."""
    options = ClaudeAgentOptions(
        tools=[], allowed_tools=[], max_turns=1, max_budget_usd=0.05,
        model="claude-sonnet-5-5", env=env,
    )
    problem = "no answer"
    async for m in query(prompt="Reply with the single word READY.", options=options):
        if isinstance(m, ResultMessage):
            problem = (m.result or m.subtype or "error") if m.is_error else ""
    return problem


try:
    problem = asyncio.run(ping())
except Exception as e:  # noqa: BLE001
    problem = str(e).splitlines()[0]
if problem:
    fail("4", "Claude did not accept the key. Check it was copied whole and that your account has credit."
              f"\n     Claude said: {problem}")
print("ok")

print("\nREADY. See you on Wednesday 16 Dec at Woodish café, JVC.\n")
