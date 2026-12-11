
from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename
import sqlite3
import os
import uuid
import smtplib
from email.message import EmailMessage
from datetime import datetime, date
from dotenv import load_dotenv

app = Flask(__name__)

# ---------------- CONFIGURATION ----------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "database", "documate.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}


# ---------------- DATABASE CONNECTION ----------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------- INITIALIZE DATABASE ----------------

def initialize_database():

    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_name TEXT NOT NULL,
            document_type TEXT,
            file_path TEXT NOT NULL,
            issue_date TEXT,
            expiry_date TEXT NOT NULL,
            uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS alert_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER,
            reminder_type TEXT,
            sent_date TEXT,
            UNIQUE(document_id, reminder_type)
        )
    """)

    conn.commit()
    conn.close()

    print("Database initialized successfully!")


# ---------------- DOCUMENT STATUS ----------------

def calculate_document_status(expiry_date):

    try:
        expiry = datetime.strptime(
            expiry_date, "%Y-%m-%d"
        ).date()

        remaining = (expiry - date.today()).days

        if remaining < 0:
            return "Expired", remaining, 0, "Renew immediately"

        elif remaining <= 30:
            return "Expiring Soon", remaining, 60, "Start renewal process"

        else:
            return "Safe", remaining, 100, "No action required"

    except (ValueError, TypeError):
        return "Invalid Date", None, 0, "Verify expiry date"


# ---------------- SEND EMAIL ----------------

def send_expiry_email(document_name, expiry_date, remaining_days):

    try:

        email_address = os.getenv("EMAIL_ADDRESS")
        email_password = os.getenv("EMAIL_PASSWORD")

        if not email_address or not email_password:
            print("Email credentials are missing.")
            return False

        msg = EmailMessage()

        msg["Subject"] = "DocuMate AI - Document Expiry Alert"
        msg["From"] = email_address
        msg["To"] = email_address

        if remaining_days < 0:
            message = "Your document has already expired."

        elif remaining_days == 0:
            message = "Your document expires TODAY."

        else:
            message = f"Your document expires in {remaining_days} days."

        msg.set_content(f"""
Hello!

IMPORTANT DOCUMENT EXPIRY REMINDER

{message}

Document Name: {document_name}
Expiry Date: {expiry_date}
Days Remaining: {remaining_days}

Please renew your document before the expiry date.

Thank you,
DocuMate AI
""")

        # Gmail secure connection

        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, timeout=30
        ) as server:

            server.login(email_address, email_password)
            server.send_message(msg)

        print("Email sent successfully:", document_name)

        return True

    except Exception as e:

        print("Email Error:", repr(e))
        return False


# ---------------- AUTOMATIC EXPIRY CHECK ----------------

def check_expiry_alerts():

    print("\nChecking document expiry dates...")

    conn = get_db()

    try:

        documents = conn.execute(
            "SELECT * FROM documents"
        ).fetchall()

        print("Documents found:", len(documents))

        for doc in documents:

            try:

                expiry = datetime.strptime(
                    doc["expiry_date"], "%Y-%m-%d"
                ).date()

                remaining = (expiry - date.today()).days

            except (ValueError, TypeError):
                continue

            if remaining < 0:
                reminder_type = "expired"

            elif remaining == 0:
                reminder_type = "expiry_day"

            elif remaining == 1:
                reminder_type = "1_day"

            elif remaining <= 7:
                reminder_type = "7_days"

            elif remaining <= 15:
                reminder_type = "15_days"

            elif remaining <= 30:
                reminder_type = "30_days"

            else:
                continue

            already_sent = conn.execute("""
                SELECT id FROM alert_log
                WHERE document_id = ?
                AND reminder_type = ?
            """, (
                doc["id"],
                reminder_type
            )).fetchone()

            if already_sent:
                print("Reminder already sent:", doc["document_name"])
                continue

            success = send_expiry_email(
                doc["document_name"],
                doc["expiry_date"],
                remaining
            )

            if success:

                conn.execute("""
                    INSERT OR IGNORE INTO alert_log
                    (document_id, reminder_type, sent_date)
                    VALUES (?, ?, ?)
                """, (
                    doc["id"],
                    reminder_type,
                    date.today().isoformat()
                ))

                conn.commit()

    finally:
        conn.close()

    print("Expiry checking completed!")


# ---------------- ALLOWED FILE TYPES ----------------

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


# ---------------- DASHBOARD ----------------

@app.route("/")
def home():

    check_expiry_alerts()

    conn = get_db()

    documents = conn.execute("""
        SELECT * FROM documents
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    analyzed_documents = []

    for doc in documents:

        doc = dict(doc)

        status, remaining, score, recommendation = (
            calculate_document_status(doc["expiry_date"])
        )

        doc["status"] = status
        doc["remaining_days"] = remaining
        doc["health_score"] = score
        doc["recommendation"] = recommendation

        analyzed_documents.append(doc)

    return render_template(
        "index.html",
        documents=analyzed_documents
    )


# ---------------- UPLOAD DOCUMENT ----------------

@app.route("/upload", methods=["POST"])
def upload_file():

    file = request.files.get("document")

    if not file or file.filename == "":
        return "Please select a document."

    if not allowed_file(file.filename):
        return "Only PDF, PNG, JPG and JPEG files are allowed."

    document_name = request.form.get(
        "document_name", ""
    ).strip()

    document_type = request.form.get(
        "document_type", ""
    )

    issue_date = request.form.get(
        "issue_date", ""
    )

    expiry_date = request.form.get(
        "expiry_date", ""
    )

    try:
        datetime.strptime(expiry_date, "%Y-%m-%d")
    except (ValueError, TypeError):
        return "Please enter a valid expiry date."

    original_name = secure_filename(file.filename)

    extension = original_name.rsplit(".", 1)[1].lower()

    saved_name = str(uuid.uuid4()) + "." + extension

    file_path = os.path.join(
        UPLOAD_FOLDER, saved_name
    )

    file.save(file_path)

    if not document_name:
        document_name = original_name

    conn = get_db()

    try:

        conn.execute("""
            INSERT INTO documents
            (document_name, document_type, file_path,
             issue_date, expiry_date)
            VALUES (?, ?, ?, ?, ?)
        """, (
            document_name,
            document_type,
            file_path,
            issue_date,
            expiry_date
        ))

        conn.commit()

    finally:
        conn.close()

    check_expiry_alerts()

    return redirect(url_for("home"))


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":

    initialize_database()

    app.run(debug=True)
