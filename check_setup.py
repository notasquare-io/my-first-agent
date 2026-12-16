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


print("1/5  Python version ...", end=" ")
if sys.version_info < (3, 10):
    fail("1", f"You have Python {sys.version.split()[0]}. Install 3.10 or newer from python.org.")
print(sys.version.split()[0], "ok")

print("2/5  Agent SDK installed ...", end=" ")
try:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query
except ImportError:
    fail("2", "Run the install line from the email again, inside this folder.")
print("ok")

print("3/5  API key in .env ...", end=" ")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import load_key  # noqa: E402

env = load_key()
if not env["ANTHROPIC_API_KEY"].startswith("sk-ant-"):
    fail("3", "That does not look like a Claude API key. It starts with sk-ant-")
print("found (not shown)")

print("4/5  Talking to Claude ...", end=" ", flush=True)


async def ping() -> str:
    """Return '' when Claude answers, otherwise the reason it did not."""
    options = ClaudeAgentOptions(
        tools=[], allowed_tools=[], max_turns=1, max_budget_usd=0.05, strict_mcp_config=True, setting_sources=[],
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

print("5/5  Gmail, for the email agent ...", end=" ", flush=True)
settings = {}
for line in (Path(__file__).resolve().parent / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        name, value = line.split("=", 1)
        settings[name.strip()] = value.strip().strip('"').strip("'")
if not settings.get("GMAIL_ADDRESS") or not settings.get("GMAIL_APP_PASSWORD"):
    print("skipped (no GMAIL lines in .env yet; the receipt agent and pretend mode still work)")
else:
    import imaplib
    try:
        box = imaplib.IMAP4_SSL("imap.gmail.com")
        box.login(settings["GMAIL_ADDRESS"], settings["GMAIL_APP_PASSWORD"].replace(" ", ""))
        box.logout()
    except Exception as e:  # noqa: BLE001
        fail("5", "Gmail did not accept the app password. Make a new one at myaccount.google.com/apppasswords "
                  "(2-Step Verification must be on) and paste all 16 letters."
                  f"\n     Gmail said: {str(e)[:120]}")
    print("ok")

print("\nREADY. See you on Wednesday 16 Dec at Woodish café, JVC.\n")
