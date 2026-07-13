"""
Email channel adapter. Unlike voice (webhook-driven) and Slack (event-driven),
email needs polling — there's no real-time push for a plain inbox. Run this
as a scheduled job (cron every 1-2 minutes, or a simple `while True` + sleep
for the demo).

This intentionally reuses the exact same process_turn() function as the
other two channels — that's the point of the shared engine.
"""

import imaplib
import smtplib
import email
import os
import time
from email.mime.text import MIMEText
from app.conversation_engine import process_turn
from app.main import handle_handoff

IMAP_HOST = os.environ["EMAIL_IMAP_HOST"]
IMAP_USER = os.environ["EMAIL_IMAP_USER"]
IMAP_PASS = os.environ["EMAIL_IMAP_PASS"]
SMTP_HOST = os.environ["EMAIL_SMTP_HOST"]

TRANSCRIPTS: dict[str, list[dict]] = {}  # keyed by sender address


def fetch_unread():
    mail = imaplib.IMAP4_SSL(IMAP_HOST)
    mail.login(IMAP_USER, IMAP_PASS)
    mail.select("inbox")
    _, data = mail.search(None, "UNSEEN")
    messages = []
    for num in data[0].split():
        _, msg_data = mail.fetch(num, "(RFC822)")
        msg = email.message_from_bytes(msg_data[0][1])
        sender = email.utils.parseaddr(msg["From"])[1]
        body = msg.get_payload(decode=True).decode(errors="ignore") if not msg.is_multipart() else \
            next(p.get_payload(decode=True).decode(errors="ignore") for p in msg.walk() if p.get_content_type() == "text/plain")
        messages.append((sender, body.strip()))
    mail.logout()
    return messages


def send_reply(to_addr: str, body: str):
    msg = MIMEText(body)
    msg["Subject"] = "Re: Your London accommodation search"
    msg["From"] = IMAP_USER
    msg["To"] = to_addr
    with smtplib.SMTP(SMTP_HOST, 587) as server:
        server.starttls()
        server.login(IMAP_USER, IMAP_PASS)
        server.send_message(msg)


def poll_loop(interval_seconds: int = 60):
    while True:
        for sender, body in fetch_unread():
            history = TRANSCRIPTS.setdefault(sender, [])
            history.append({"role": "user", "content": body})

            reply, lead = process_turn(history, channel="email", contact=sender)
            history.append({"role": "assistant", "content": reply})
            send_reply(sender, reply)

            if lead.ready_for_handoff:
                handle_handoff(lead, student_name=sender)

        time.sleep(interval_seconds)


if __name__ == "__main__":
    poll_loop()
