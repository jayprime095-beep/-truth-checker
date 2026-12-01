
import os
from pathlib import Path

import resend
from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent / ".env")


def send_admin_otp(to_email, otp_code, purpose="EMAIL_VERIFICATION"):
    """Send a six-digit administrator verification code."""

    api_key = os.getenv("RESEND_API_KEY")

    if not api_key:
        raise RuntimeError("Resend API key is not configured.")

    sender = os.getenv(
        "RESEND_FROM_EMAIL",
        "onboarding@resend.dev"
    )

    if purpose == "SENSITIVE_ACTION":
        subject = "Truth Checker - Security Confirmation"
        heading = "Confirm your security action"
        description = (
            "Use this code to confirm a sensitive action "
            "on your Truth Checker administrator account."
        )
    else:
        subject = "Truth Checker - Email Verification"
        heading = "Verify your email address"
        description = "Use this code to verify your administrator email."

    resend.api_key = api_key

    params = {
        "from": sender,
        "to": [to_email],
        "subject": subject,
        "html": f"""
            <div style="font-family: Arial, sans-serif;">
                <h2>Truth Checker</h2>
                <h3>{heading}</h3>
                <p>{description}</p>
                <h1 style="letter-spacing: 6px;">{otp_code}</h1>
                <p>This code expires in 10 minutes.</p>
                <p>Never share this code with anyone.</p>
                <p>If you did not request this code, ignore this email.</p>
            </div>
        """
    }

    return resend.Emails.send(params)
