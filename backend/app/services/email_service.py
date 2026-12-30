"""Transactional SMTP email delivery service for CareerPilot AI."""

from email.message import EmailMessage
import logging
import smtplib
import ssl

from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import AppException

logger = logging.getLogger(__name__)


def send_password_reset_otp_email(
    *,
    recipient_email: str,
    recipient_name: str,
    otp_code: str,
    expires_minutes: int,
) -> None:
    """Send a 6-digit password reset OTP email via configured SMTP server.

    Never logs OTP codes, SMTP passwords, or sensitive message content.
    """
    settings = get_settings()
    if not settings.is_smtp_configured:
        raise AppException(
            "Email service is not configured on the server.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    host = (settings.smtp_host or "").strip()
    port = int(settings.smtp_port)
    user = (settings.smtp_user or "").strip()
    raw_password = (settings.smtp_password or "").strip()
    # Gmail app passwords are often pasted with visual spaces; normalize cleanly.
    password = raw_password.replace(" ", "") if "gmail" in host.lower() else raw_password
    sender = (settings.smtp_from or user).strip()

    first_name = (recipient_name or "there").strip().split()[0]

    msg = EmailMessage()
    msg["Subject"] = f"{settings.app_name} — Your Password Reset Code"
    msg["From"] = sender
    msg["To"] = recipient_email

    plain_body = (
        f"Hi {first_name},\n\n"
        f"We received a request to reset your {settings.app_name} password.\n\n"
        f"Your 6-digit verification code is: {otp_code}\n\n"
        f"This code expires in {expires_minutes} minutes and can only be used once.\n"
        f"If you did not request this, you can safely ignore this email.\n\n"
        f"— {settings.app_name} Team"
    )
    html_body = f"""\
<!DOCTYPE html>
<html>
  <body style="margin:0;padding:24px;background-color:#F6F1E7;font-family:Inter,Arial,sans-serif;color:#3D4A32;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background-color:#FAF7F1;border:1px solid rgba(61,74,50,0.16);border-radius:16px;overflow:hidden;">
      <tr>
        <td style="background-color:#3D4A32;padding:22px 28px;color:#F6F1E7;">
          <p style="margin:0;font-size:18px;font-weight:700;letter-spacing:-0.02em;">
            CareerPilot <span style="color:#A3B18A;">AI</span>
          </p>
        </td>
      </tr>
      <tr>
        <td style="padding:28px;">
          <p style="margin:0 0 12px;font-size:15px;font-weight:600;">Hi {first_name},</p>
          <p style="margin:0 0 20px;font-size:14px;line-height:1.6;color:#4E5E40;">
            We received a request to reset your CareerPilot AI password. Enter the verification code below to set your new password:
          </p>
          <div style="margin:0 0 20px;padding:16px 20px;background-color:#ECE5D8;border:1px dashed #A3B18A;border-radius:12px;text-align:center;">
            <span style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:30px;font-weight:800;letter-spacing:0.28em;color:#3D4A32;">
              {otp_code}
            </span>
          </div>
          <p style="margin:0 0 12px;font-size:13px;line-height:1.6;color:#4E5E40;">
            This code expires in <strong>{expires_minutes} minutes</strong> and can only be used once.
          </p>
          <p style="margin:0;font-size:12px;line-height:1.5;color:rgba(61,74,50,0.65);">
            If you didn&apos;t request a password reset, you can safely ignore this email.
          </p>
        </td>
      </tr>
    </table>
  </body>
</html>
"""
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    try:
        if settings.smtp_secure or port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15, context=context) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(user, password)
                server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning("SMTP password reset delivery failed: %s", type(exc).__name__)
        raise AppException(
            "Unable to send verification email right now. Please try again shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
