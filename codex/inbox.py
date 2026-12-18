r"""The email agent's tools for Codex (or any assistant that can run commands).

Same job as email_agent.py, but the thinking is done by Codex on your ChatGPT plan,
so you need no Claude key. Plain Python 3.10+, nothing to install.

There is deliberately NO send command. It reads your inbox (without marking anything
read) and saves reply DRAFTS. You read them in Gmail and press Send yourself.

    python3 inbox.py list                      the emails from the last 24 hours, as JSON
    python3 inbox.py draft <id> --file r.txt   save a reply draft to email <id>
    python3 inbox.py report --file rep.md      save the morning report in ../outbox/

Add --pretend to any command to use the five sample emails: nothing real is touched.
Windows: use  py  in place of  python3.
"""

import argparse
import email
import email.utils
import imaplib
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from email.header import decode_header, make_header
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the my-first-agent folder: .env, knowledge/, runs/, outbox/
TODAY = datetime.now().strftime("%Y-%m-%d")
RUN_DIR = ROOT / "runs" / TODAY
DRAFTED = ROOT / "runs" / "drafted.json"  # shared with email_agent.py, so no email is ever drafted twice
SEEN_FILE = RUN_DIR / "codex-seen.json"  # the emails listed today: drafts are only allowed for these


def say(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def stop(text: str) -> None:
    say({"error": text})
    sys.exit(1)


def load_gmail() -> tuple[str, str]:
    """Read the two Gmail lines from ../.env without printing them."""
    env_file = ROOT / ".env"
    values = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                name, value = line.split("=", 1)
                values[name.strip()] = value.strip().strip('"').strip("'")
    address = values.get("GMAIL_ADDRESS") or os.environ.get("GMAIL_ADDRESS", "")
    password = values.get("GMAIL_APP_PASSWORD") or os.environ.get("GMAIL_APP_PASSWORD", "")
    if not address or not password:
        stop("No Gmail details. Add GMAIL_ADDRESS and GMAIL_APP_PASSWORD to the .env file in the "
             "my-first-agent folder, or try it first with --pretend.")
    return address, password.replace(" ", "")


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


def _imap(address: str, password: str):
    box = imaplib.IMAP4_SSL("imap.gmail.com")
    box.login(address, password)
    return box


def _drafts_folder(box) -> str:
    # Gmail names the folder in your language ("[Gmail]/Drafts", "[Gmail]/Brouillons"), so find it by its flag.
    for line in box.list()[1]:
        line = line.decode()
        if "\\Drafts" in line:
            return line.rsplit(' "/" ', 1)[-1].strip()
    raise RuntimeError("No Drafts folder found in this Gmail account")


def _drafted() -> set:
    return set(json.loads(DRAFTED.read_text(encoding="utf-8"))) if DRAFTED.exists() else set()


def _read_text(path: str | None) -> str:
    if path:
        return Path(path).read_text(encoding="utf-8").strip()
    return sys.stdin.read().strip()


def cmd_list(hours: int, pretend: bool) -> None:
    hours = max(1, min(hours, 168))
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    me = "" if pretend else load_gmail()[0].lower()
    done, out, seen = _drafted(), [], {}

    if pretend:
        samples = json.loads((ROOT / "sample_inbox.json").read_text(encoding="utf-8"))
        messages = []
        for i, s in enumerate(samples, 1):
            when = email.utils.format_datetime(datetime.now(timezone.utc) - timedelta(hours=int(s["hours_ago"])))
            messages.append((str(i), {**s, "date": when, "reply_to": "", "references": ""}))
    else:
        address, password = load_gmail()
        box = _imap(address, password)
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
        seen[mid] = rec
        out.append({k: rec[k] for k in ("id", "from", "subject", "date", "already_drafted", "text")})

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    SEEN_FILE.write_text(json.dumps({"pretend": pretend, "emails": seen}, ensure_ascii=False, indent=1), encoding="utf-8")
    (RUN_DIR / "emails.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    say({"count": len(out), "emails": out})


def cmd_draft(email_id: str, text: str, pretend: bool) -> None:
    if not SEEN_FILE.exists():
        stop("Run  inbox.py list  first, then draft using an id from it.")
    seen = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    if seen.get("pretend") != pretend:
        stop("The list was made in the other mode. Run  inbox.py list  again in this mode.")
    rec = seen["emails"].get(str(email_id))
    if not rec:
        stop("Unknown id. Use an id from today's  inbox.py list.")
    if rec["message_id"] in _drafted():
        stop("A draft for this email was already saved. Skip it.")
    if len(text) < 20:
        stop("The reply is too short. Write the full reply.")

    address = "me@example.com" if pretend else load_gmail()[0]
    to = rec["reply_to"] or rec["from"]
    subject = rec["subject"] if rec["subject"].lower().startswith("re:") else "Re: " + rec["subject"]
    draft = EmailMessage()
    draft["From"] = address
    draft["To"] = to
    draft["Subject"] = subject
    if rec["message_id"]:
        draft["In-Reply-To"] = rec["message_id"]
        draft["References"] = (rec["references"] + " " + rec["message_id"]).strip()
    draft.set_content(text)

    if pretend:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        path = RUN_DIR / f"draft-{rec['id']}.txt"
        path.write_text(f"To: {to}\nSubject: {subject}\n\n{text}\n", encoding="utf-8")
        where = str(path.relative_to(ROOT))
    else:
        box = _imap(*load_gmail())
        box.append(_drafts_folder(box), "(\\Draft)", imaplib.Time2Internaldate(time.time()), bytes(draft))
        box.logout()
        where = "Gmail Drafts"

    done = _drafted()
    done.add(rec["message_id"])
    DRAFTED.parent.mkdir(parents=True, exist_ok=True)
    DRAFTED.write_text(json.dumps(sorted(done)), encoding="utf-8")
    say({"saved": True, "to": to, "subject": subject, "where": where})


def cmd_report(text: str) -> None:
    if not text:
        stop("The report is empty.")
    outbox = ROOT / "outbox"
    outbox.mkdir(exist_ok=True)
    path = outbox / f"email-report-{TODAY}.md"
    path.write_text(text + "\n", encoding="utf-8")
    say({"saved": True, "file": str(path.relative_to(ROOT))})


def main() -> None:
    p = argparse.ArgumentParser(description="Inbox tools for the email agent. No send command, by design.")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("list", help="emails from the last N hours (default 24)")
    a.add_argument("--hours", type=int, default=24)
    a.add_argument("--pretend", action="store_true")
    d = sub.add_parser("draft", help="save a reply draft to one listed email")
    d.add_argument("id")
    d.add_argument("--file", help="file holding the reply text (default: read it from stdin)")
    d.add_argument("--pretend", action="store_true")
    r = sub.add_parser("report", help="save the morning report in ../outbox/")
    r.add_argument("--file", help="file holding the report (default: read it from stdin)")
    r.add_argument("--pretend", action="store_true")
    args = p.parse_args()
    try:
        if args.cmd == "list":
            cmd_list(args.hours, args.pretend)
        elif args.cmd == "draft":
            cmd_draft(args.id, _read_text(args.file), args.pretend)
        else:
            cmd_report(_read_text(args.file))
    except imaplib.IMAP4.error as e:
        stop("Gmail did not accept the login: make a new app password and paste all 16 letters. (" + str(e)[:80] + ")")
    except OSError as e:
        stop("Could not reach Gmail. Check the internet connection, and that Codex was started with network "
             "access on (see AGENTS.md). (" + str(e)[:80] + ")")


if __name__ == "__main__":
    main()
