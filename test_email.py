
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

email = os.getenv("EMAIL_ADDRESS")
password = os.getenv("EMAIL_PASSWORD")

try:
    msg = EmailMessage()
    msg["Subject"] = "DocuMate AI - Test Alert"
    msg["From"] = email
    msg["To"] = email

    msg.set_content(
        "Hello! This is a test email from DocuMate AI."
    )

    print("Connecting to Gmail...")

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
        server.set_debuglevel(1)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(email, password)
        server.send_message(msg)

    print("EMAIL SENT SUCCESSFULLY!")

except Exception as e:
    print("EMAIL ERROR:", repr(e))
