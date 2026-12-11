
from app import initialize_database, check_expiry_alerts

print("DocuMate AI Automatic Checker Started")

initialize_database()

check_expiry_alerts()

print("Automatic checking completed!")
