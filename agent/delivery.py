"""Gets the finished post to you: email, a saved file, and the GitHub run page."""

import os
import smtplib
from datetime import datetime, timezone
from email.mime.text import MIMEText

from agent.config import clean_env


class DeliveryError(Exception):
    """The post could not be delivered."""


def email_credentials():
    """(sender, password, receivers) from the environment."""
    receivers = [
        address.strip()
        for address in clean_env("RECEIVER_EMAIL").replace(";", ",").split(",")
        if address.strip()
    ]
    return clean_env("SENDER_EMAIL"), clean_env("SENDER_PASSWORD"), receivers


def _connect(settings, sender, password):
    """Open a logged-in SMTP connection."""
    host, port = settings["smtp_host"], settings["smtp_port"]
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls()
    try:
        server.login(sender, password)
    except Exception:
        server.close()
        raise
    return server


def _explain(error):
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return (
            "the mail server rejected the login. For Gmail, SENDER_PASSWORD must be "
            "an App Password (not your normal password) and 2-Step Verification "
            "must be on."
        )
    return str(error)


def check_email_login(settings):
    """Log in to the mail server without sending anything."""
    sender, password, receivers = email_credentials()
    if not (sender and password and receivers):
        raise DeliveryError("SENDER_EMAIL, SENDER_PASSWORD and RECEIVER_EMAIL must all be set")
    try:
        _connect(settings, sender, password).quit()
    except (smtplib.SMTPException, OSError) as e:
        raise DeliveryError(_explain(e)) from e
    return len(receivers)


def send_email(settings, subject, body):
    """Email the post. Raises DeliveryError if it could not be sent."""
    sender, password, receivers = email_credentials()
    if not (sender and password and receivers):
        raise DeliveryError("SENDER_EMAIL, SENDER_PASSWORD and RECEIVER_EMAIL must all be set")

    message = MIMEText(body, "plain", "utf-8")
    message["From"] = sender
    message["To"] = ", ".join(receivers)
    message["Subject"] = subject

    try:
        server = _connect(settings, sender, password)
        try:
            server.send_message(message)
        finally:
            server.quit()
    except (smtplib.SMTPException, OSError) as e:
        raise DeliveryError(_explain(e)) from e


def build_email_body(posts, topic, summary):
    """The email text: every draft, then the source and the memory summary."""
    line = "━" * 34
    if len(posts) == 1:
        drafts = posts[0]
    else:
        drafts = f"\n\n{line}\n\n".join(
            f"✏️ الاختيار {number} من {len(posts)}:\n\n{post}"
            for number, post in enumerate(posts, start=1)
        )

    details = [f"📌 الملخص (للذاكرة فقط):\n{summary}", f"📰 الموضوع:\n{topic['title']}"]
    if topic.get("link"):
        details.append(f"🔗 المصدر:\n{topic['link']}")

    return (
        "🔥 بوست LinkedIn الجديد جاهز للنشر:\n\n"
        f"{drafts}\n\n"
        f"{line}\n"
        + "\n\n".join(details)
        + "\n\n🤖 تم الإنشاء بواسطة AI LinkedIn Agent\n"
    )


def save_post(settings, posts, topic):
    """Keep a copy of the drafts as a Markdown file. Returns the file path."""
    folder = settings["posts_dir"]
    os.makedirs(folder, exist_ok=True)

    now = datetime.now(timezone.utc)
    path = os.path.join(folder, now.strftime("%Y-%m-%d") + ".md")
    if os.path.exists(path):
        path = os.path.join(folder, now.strftime("%Y-%m-%d-%H%M%S") + ".md")

    parts = [f"# {topic['title']}"]
    if topic.get("link"):
        parts.append(f"Source: {topic['link']}")
    for number, post in enumerate(posts, start=1):
        if len(posts) > 1:
            parts.append(f"## Option {number}")
        parts.append(post)

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(parts) + "\n")
    return path


def write_run_summary(posts, topic):
    """Show the drafts on the GitHub Actions run page (does nothing elsewhere)."""
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if not path:
        return

    title = topic["title"].replace("[", "(").replace("]", ")")
    heading = f"[{title}]({topic['link']})" if topic.get("link") else title
    parts = ["## LinkedIn post draft", f"**Topic:** {heading}"]
    for number, post in enumerate(posts, start=1):
        if len(posts) > 1:
            parts.append(f"### Option {number}")
        parts.append("```text\n" + post.replace("```", "'''") + "\n```")

    with open(path, "a", encoding="utf-8") as f:
        f.write("\n\n".join(parts) + "\n")
