"""Transactional email service with SMTP transport and safe dev/test modes."""

from __future__ import annotations

import html
import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass
class OutboundEmail:
    to: str
    subject: str
    text_body: str
    html_body: str
    category: str
    metadata: dict[str, str] = field(default_factory=dict)


# Strictly populated only in ENVIRONMENT=testing for automated test inspection.
TEST_OUTBOX: list[OutboundEmail] = []


def _render_html(title: str, intro: str, cta_label: str | None = None, cta_url: str | None = None, footer: str = "") -> str:
    safe_title = html.escape(title)
    safe_intro = html.escape(intro).replace("\n", "<br>")
    safe_footer = html.escape(footer)
    cta_block = ""
    if cta_label and cta_url:
        safe_url = html.escape(cta_url, quote=True)
        safe_label = html.escape(cta_label)
        cta_block = (
            f'<p style="margin:24px 0;">'
            f'<a href="{safe_url}" style="display:inline-block;padding:10px 18px;'
            f'background:#2563EB;color:#FFFFFF;text-decoration:none;border-radius:6px;'
            f'font-size:14px;font-weight:500;">{safe_label}</a></p>'
            f'<p style="margin:0 0 16px;font-size:12px;color:#71717A;word-break:break-all;">'
            f'Or copy this link: {safe_url}</p>'
        )
    return f"""<!doctype html>
<html lang="en">
<body style="margin:0;padding:32px 16px;background:#FAFAFA;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#09090B;">
  <div style="max-width:520px;margin:0 auto;background:#FFFFFF;border:1px solid #E4E4E7;border-radius:8px;padding:32px;">
    <div style="font-size:14px;font-weight:600;letter-spacing:-0.01em;margin-bottom:24px;color:#09090B;">Cadence</div>
    <h1 style="font-size:18px;font-weight:600;margin:0 0 12px;letter-spacing:-0.01em;">{safe_title}</h1>
    <p style="font-size:14px;line-height:1.6;color:#3F3F46;margin:0;">{safe_intro}</p>
    {cta_block}
    <hr style="border:none;border-top:1px solid #E4E4E7;margin:24px 0 16px;">
    <p style="font-size:12px;line-height:1.5;color:#71717A;margin:0;">{safe_footer}</p>
  </div>
</body>
</html>"""


class EmailService:
    """Sends real SMTP emails when configured; never pretends delivery succeeded."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def send(self, mail: OutboundEmail) -> bool:
        """Deliver an email via SMTP. Returns True if delivered to SMTP or test sink."""
        if self._settings.environment == "testing":
            TEST_OUTBOX.append(mail)
            return True

        if not self._settings.smtp_configured:
            logger.warning(
                "SMTP not configured; email queued/logged only and NOT externally sent",
                extra={"extra_data": {"to": mail.to, "subject": mail.subject, "category": mail.category}},
            )
            return False

        msg = EmailMessage()
        msg["From"] = f"{self._settings.smtp_from_name} <{self._settings.smtp_from_email}>"
        msg["To"] = mail.to
        msg["Subject"] = mail.subject
        msg.set_content(mail.text_body)
        msg.add_alternative(mail.html_body, subtype="html")

        try:
            assert self._settings.smtp_host is not None
            with smtplib.SMTP(self._settings.smtp_host, self._settings.smtp_port, timeout=10) as smtp:
                if self._settings.smtp_use_tls:
                    smtp.starttls(context=ssl.create_default_context())
                if self._settings.smtp_username and self._settings.smtp_password:
                    smtp.login(self._settings.smtp_username, self._settings.smtp_password)
                smtp.send_message(msg)
            return True
        except Exception as exc:
            logger.error(
                "Failed to deliver SMTP email",
                extra={"extra_data": {"to": mail.to, "category": mail.category, "error": str(exc)}},
            )
            return False

    def send_verification_email(self, *, to: str, full_name: str, token: str) -> bool:
        verify_url = f"{self._settings.frontend_url.rstrip('/')}/verify-email?token={token}"
        intro = f"Hi {full_name},\n\nConfirm your email address to activate your Cadence account and receive deadline reminders."
        return self.send(
            OutboundEmail(
                to=to,
                subject="Verify your Cadence email address",
                text_body=f"{intro}\n\nVerify here: {verify_url}\n\nThis link expires in {self._settings.email_verification_expire_hours} hours.",
                html_body=_render_html(
                    "Verify your email address",
                    intro,
                    "Verify email",
                    verify_url,
                    f"This link expires in {self._settings.email_verification_expire_hours} hours. If you did not create a Cadence account, you can safely ignore this email.",
                ),
                category="email_verification",
                metadata={"token": token},
            )
        )

    def send_password_reset_email(self, *, to: str, full_name: str, token: str) -> bool:
        reset_url = f"{self._settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        intro = f"Hi {full_name},\n\nWe received a request to reset the password for your Cadence account."
        return self.send(
            OutboundEmail(
                to=to,
                subject="Reset your Cadence password",
                text_body=f"{intro}\n\nReset password: {reset_url}\n\nThis link expires in {self._settings.password_reset_expire_minutes} minutes.",
                html_body=_render_html(
                    "Reset your password",
                    intro,
                    "Reset password",
                    reset_url,
                    f"This link expires in {self._settings.password_reset_expire_minutes} minutes. If you did not request a password reset, you can safely ignore this email.",
                ),
                category="password_reset",
                metadata={"token": token},
            )
        )

    def send_deadline_reminder(self, *, to: str, full_name: str, tracker_title: str, tracker_id: str, due_label: str) -> bool:
        url = f"{self._settings.frontend_url.rstrip('/')}/trackers/{tracker_id}"
        intro = f"Hi {full_name},\n\nYour tracker \"{tracker_title}\" is {due_label}."
        return self.send(
            OutboundEmail(
                to=to,
                subject=f"Deadline reminder: {tracker_title}",
                text_body=f"{intro}\n\nView tracker: {url}",
                html_body=_render_html(
                    f"Reminder: {tracker_title}",
                    intro,
                    "Open tracker",
                    url,
                    "Manage reminder preferences anytime in Cadence Settings.",
                ),
                category="deadline_reminder",
                metadata={"tracker_id": tracker_id},
            )
        )

    def send_weekly_digest(
        self,
        *,
        to: str,
        full_name: str,
        period_label: str,
        summary_text: str,
        stats: dict[str, str | int],
        priorities: list[str],
    ) -> bool:
        url = f"{self._settings.frontend_url.rstrip('/')}/weekly-planning"
        stats_line = " · ".join(f"{k}: {v}" for k, v in stats.items())
        prio_lines = "\n".join(f"• {p}" for p in priorities[:5]) if priorities else "No pending tasks due this week."
        intro = (
            f"Hi {full_name},\n\n"
            f"Here is your Cadence Weekly Digest for {period_label}.\n\n"
            f"{summary_text}\n\n"
            f"{stats_line}\n\n"
            f"Top priorities ahead:\n{prio_lines}"
        )
        return self.send(
            OutboundEmail(
                to=to,
                subject=f"Your Cadence Weekly Digest ({period_label})",
                text_body=f"{intro}\n\nOpen Weekly Planning: {url}",
                html_body=_render_html(
                    f"Weekly Digest · {period_label}",
                    intro,
                    "Open Weekly Planning",
                    url,
                    "You can toggle automatic weekly plans anytime under My AI Profile.",
                ),
                category="weekly_digest",
                metadata={"period": period_label},
            )
        )
