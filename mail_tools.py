"""The email agent's three tools: read the inbox, save a reply draft, save the report.

There is deliberately NO send tool. The agent can never send an email: you read
its drafts in Gmail and press Send yourself.

Pretend mode reads sample_inbox.json and writes everything to the runs folder.
It touches nothing real, so you can try the agent before you connect Gmail.
"""

import email
import email.utils
import imaplib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from email.header import decode_header, make_header
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from claude_agent_sdk import create_sdk_mcp_server, tool

HERE = Path(__file__).resolve().parent
RUN_DIR = HERE / "runs" / datetime.now().strftime("%Y-%m-%d")
STATE = HERE / "runs" / "drafted.json"  # emails already drafted, so a second run makes no duplicates
PRETEND = os.environ.get("EMAIL_AGENT_PRETEND") == "1"
SEEN: dict[str, dict] = {}  # emails read in THIS run: the agent may only draft replies to these
REPORT_SAVED = False


def _ok(obj) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(obj, ensure_ascii=False, indent=1)}]}


def _err(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": "ERROR: " + text}], "is_error": True}


def _h(value) -> str:
    return str(make_header(decode_header(value))) if value else ""


def _text(msg) -> str:
    """Plain text of an email, HTML stripped, cut to 4,000 characters."""
    body = ""
    parts = list(msg.walk()) if msg.is_multipart() else [msg]
    for wanted in ("text/plain", "text/html"):
        for part in parts:
            if part.get_content_type() == wanted and "attachment" not in str(part.get("Content-Disposition", "")):
                raw = part.get_payload(decode=True) or b""
                body = raw.decode(part.get_content_charset() or "utf-8", "replace")
                if wanted == "text/html":
                    body = re.sub(r"<[^>]+>", " ", body)
                break
        if body:
            break
    return re.sub(r"\s+", " ", body).strip()[:4000]


def _imap():
    box = imaplib.IMAP4_SSL("imap.gmail.com")
    box.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"].replace(" ", ""))
    return box


def _drafts_folder(box) -> str:
    # Gmail names the folder in your language ("[Gmail]/Drafts", "[Gmail]/Brouillons"), so find it by its flag.
    for line in box.list()[1]:
        line = line.decode()
        if "\\Drafts" in line:
            return line.rsplit(' "/" ', 1)[-1].strip()
    raise RuntimeError("No Drafts folder found in this Gmail account")


def _drafted() -> set:
    return set(json.loads(STATE.read_text(encoding="utf-8"))) if STATE.exists() else set()


@tool(
    "list_new_emails",
    "List the emails received in the inbox in the last N hours. Read-only: nothing is marked as read. "
    "Returns id, from, subject, date, already_drafted and the text of each email.",
    {"hours": int},
)
async def list_new_emails(args):
    hours = max(1, min(int(args.get("hours") or 24), 168))
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    me = os.environ.get("GMAIL_ADDRESS", "").lower()
    done, out = _drafted(), []

    if PRETEND:
        samples = json.loads((HERE / "sample_inbox.json").read_text(encoding="utf-8"))
        messages = []
        for i, s in enumerate(samples, 1):
            hrs = int(re.sub(r"\D", "", s["hours_ago"]) or 0) if isinstance(s["hours_ago"], str) else int(s["hours_ago"])
            when = email.utils.format_datetime(datetime.now(timezone.utc) - timedelta(hours=hrs))
            messages.append((str(i), {**s, "date": when, "reply_to": "", "references": ""}))
    else:
        box = _imap()
        box.select("INBOX", readonly=True)
        since = (cutoff - timedelta(days=1)).strftime("%d-%b-%Y")
        uids = box.uid("search", None, f"(SINCE {since})")[1][0].split()[-60:]
        messages = []
        for uid in uids:
            data = box.uid("fetch", uid, "(BODY.PEEK[])")[1]  # PEEK leaves unread mail unread
            msg = email.message_from_bytes(data[0][1])
            messages.append((uid.decode(), {
                "from": _h(msg["From"]), "subject": _h(msg["Subject"]), "date": msg["Date"] or "",
                "message_id": msg["Message-ID"] or "", "reply_to": _h(msg["Reply-To"]),
                "references": msg["References"] or "", "text": _text(msg),
            }))
        box.logout()

    for mid, rec in messages:
        try:
            when = email.utils.parsedate_to_datetime(rec["date"])
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            if when < cutoff:
                continue
        except (TypeError, ValueError):
            pass
        if me and me == email.utils.parseaddr(rec["from"])[1].lower():
            continue  # skip mail you sent yourself
        rec["id"] = mid
        rec["already_drafted"] = rec["message_id"] in done
        SEEN[mid] = rec
        out.append({k: rec[k] for k in ("id", "from", "subject", "date", "already_drafted", "text")})

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    (RUN_DIR / "emails.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return _ok({"count": len(out), "emails": out})


@tool(
    "save_reply_draft",
    "Save a reply to one email as a DRAFT in Gmail. It never sends. Works only for an id returned by "
    "list_new_emails in this run, and only once per email.",
    {"email_id": str, "reply_text": str},
)
async def save_reply_draft(args):
    rec = SEEN.get(str(args.get("email_id")))
    text = (args.get("reply_text") or "").strip()
    if not rec:
        return _err("Unknown email_id. Call list_new_emails first and use an id from it.")
    if rec["already_drafted"]:
        return _err("A draft for this email was saved on an earlier run. Skip it.")
    if len(text) < 20:
        return _err("The reply is too short. Write the full reply.")

    to = rec["reply_to"] or rec["from"]
    subject = rec["subject"] if rec["subject"].lower().startswith("re:") else "Re: " + rec["subject"]
    draft = EmailMessage()
    draft["From"] = os.environ.get("GMAIL_ADDRESS", "me@example.com")
    draft["To"] = to
    draft["Subject"] = subject
    if rec["message_id"]:
        draft["In-Reply-To"] = rec["message_id"]
        draft["References"] = (rec["references"] + " " + rec["message_id"]).strip()
    draft.set_content(text)

    if PRETEND:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        path = RUN_DIR / f"draft-{rec['id']}.txt"
        path.write_text(f"To: {to}\nSubject: {subject}\n\n{text}\n", encoding="utf-8")
        where = str(path.relative_to(HERE))
    else:
        box = _imap()
        folder = _drafts_folder(box)
        box.append(folder, "(\\Draft)", imaplib.Time2Internaldate(time.time()), bytes(draft))
        box.logout()
        where = "Gmail Drafts"

    done = _drafted()
    done.add(rec["message_id"])
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(sorted(done)), encoding="utf-8")
    rec["already_drafted"] = True
    return _ok({"saved": True, "to": to, "subject": subject, "where": where})


@tool(
    "save_report",
    "Save your report for the owner as a file in the outbox folder. Call it once, at the end.",
    {"report": str},
)
async def save_report(args):
    global REPORT_SAVED
    report = (args.get("report") or "").strip()
    if REPORT_SAVED:
        return _err("The report was already saved in this run.")
    if not report:
        return _err("The report is empty.")
    outbox = HERE / "outbox"
    outbox.mkdir(exist_ok=True)
    path = outbox / f"email-report-{datetime.now().strftime('%Y-%m-%d')}.md"
    path.write_text(report + "\n", encoding="utf-8")
    REPORT_SAVED = True
    return _ok({"saved": True, "file": str(path.relative_to(HERE))})


SERVER = create_sdk_mcp_server(name="mail", version="1.0.0", tools=[list_new_emails, save_reply_draft, save_report])
TOOL_NAMES = ["mcp__mail__list_new_emails", "mcp__mail__save_reply_draft", "mcp__mail__save_report"]
