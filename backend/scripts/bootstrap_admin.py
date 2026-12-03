"""Create a configured admin account interactively; never grant public signups admin access."""
import getpass
import os
from database.connection import SessionLocal
from database.init_db import init_db
from database.models import User
from app.services.accounts.auth_service import passwords


def main():
    emails = [email.strip().casefold() for email in os.getenv("ADMIN_EMAILS", "").split(",") if email.strip()]
    if not emails:
        raise SystemExit("Configure ADMIN_EMAILS first.")
    email = input(f"Admin email [{emails[0]}]: ").strip().casefold() or emails[0]
    if email not in emails:
        raise SystemExit("Email must be listed in ADMIN_EMAILS.")
    init_db()
    with SessionLocal() as db:
        if db.query(User).filter_by(email=email).first():
            print("Existing account can sign in as admin; password was not changed.")
            return
        password = getpass.getpass("New password (10–128 characters): ")
        if not 10 <= len(password) <= 128 or password != getpass.getpass("Confirm password: "):
            raise SystemExit("Password length/confirmation is invalid.")
        db.add(User(email=email, full_name="Quản trị viên", password_hash=passwords.hash(password)))
        db.commit()
        print("Admin account created.")


if __name__ == "__main__":
    main()
