"""Reads recent emails over IMAP (works with Gmail, Outlook, Zoho...).

Configuration comes from environment variables (see .env.example), never from code.
For Gmail, use an App Password, not your normal password.
"""
import email
import imaplib
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from typing import List, Optional


@dataclass
class MailMessage:
    message_id: str
    sender: str
    subject: str
    body: str
    received_at: Optional[datetime]


class MailConfigError(RuntimeError):
    """Raised when the IMAP settings are missing."""


class MailFetchError(RuntimeError):
    """Raised when the mail server can't be reached or rejects the login."""


def _decode(value: Optional[str]) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))  # handles =?utf-8?...?= headers
    except Exception:
        return value


def _body_text(msg: email.message.Message) -> str:
    """Prefer the text/plain part; fall back to HTML with tags stripped."""
    html = ""
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_maintype() == "multipart" or part.get("Content-Disposition", "").startswith("attachment"):
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        if part.get_content_type() == "text/plain":
            return text
        if part.get_content_type() == "text/html" and not html:
            html = re.sub(r"<[^>]+>", " ", text)
    return html


class ImapMailClient:
    def __init__(self, host: str, user: str, password: str, folder: str = "INBOX", timeout: int = 20):
        self.host, self.user, self.password = host, user, password
        self.folder, self.timeout = folder, timeout

    @classmethod
    def from_env(cls) -> "ImapMailClient":
        host, user, password = os.getenv("IMAP_HOST"), os.getenv("IMAP_USER"), os.getenv("IMAP_PASSWORD")
        if not (host and user and password):
            raise MailConfigError("Set IMAP_HOST, IMAP_USER and IMAP_PASSWORD in .env to enable mail sync")
        return cls(host, user, password, os.getenv("IMAP_FOLDER", "INBOX"))

    def fetch_recent(self, days: int, limit: int = 200) -> List[MailMessage]:
        since = (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")
        try:
            conn = imaplib.IMAP4_SSL(self.host, timeout=self.timeout)
        except OSError as exc:
            raise MailFetchError(f"Could not connect to {self.host}: {exc}") from exc
        try:
            conn.login(self.user, self.password)
            conn.select(self.folder, readonly=True)  # read-only: never changes your mailbox
            _, data = conn.search(None, "SINCE", since)
            ids = data[0].split()[-limit:]  # newest `limit` messages
            messages = []
            for num in ids:
                _, parts = conn.fetch(num, "(BODY.PEEK[])")  # PEEK: don't mark as read
                raw = next((p[1] for p in parts if isinstance(p, tuple)), None)
                if raw is None:
                    continue
                msg = email.message_from_bytes(raw)
                try:
                    received = parsedate_to_datetime(msg["Date"]) if msg["Date"] else None
                    if received is not None and received.tzinfo is not None:
                        received = received.replace(tzinfo=None)
                except (TypeError, ValueError):
                    received = None
                messages.append(MailMessage(
                    message_id=(msg["Message-ID"] or f"{self.host}:{num.decode()}").strip(),
                    sender=_decode(msg["From"]),
                    subject=_decode(msg["Subject"]),
                    body=_body_text(msg),
                    received_at=received,
                ))
            return messages
        except imaplib.IMAP4.error as exc:
            raise MailFetchError(f"IMAP error (check user/app password): {exc}") from exc
        finally:
            try:
                conn.logout()
            except Exception:
                pass


def get_mail_client() -> ImapMailClient:
    """FastAPI dependency. Tests replace it with a fake client."""
    return ImapMailClient.from_env()
