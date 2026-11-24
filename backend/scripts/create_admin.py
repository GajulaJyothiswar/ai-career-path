"""Secure CLI bootstrap for privileged accounts.

Examples (run from the backend folder):
    python -m scripts.create_admin --role admin
    python -m scripts.create_admin --role counsellor

Passwords are entered interactively and are never hard-coded or passed as arguments.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import CounsellorProfile, User  # noqa: E402
from app.utils.errors import ApiError  # noqa: E402
from app.utils.validators import is_valid_email, normalise_email, validate_password  # noqa: E402


def create_account(role: str, full_name: str, email: str, password: str) -> User:
    """Create a verified privileged account. Raises ApiError on invalid input."""
    if role not in {"admin", "counsellor"}:
        raise ApiError("Unsupported role.", 400, "validation_error")
    if not full_name or len(full_name.strip()) < 2:
        raise ApiError("Enter a valid full name.", 400, "validation_error")

    email = normalise_email(email)
    if not is_valid_email(email):
        raise ApiError("Enter a valid email address.", 400, "validation_error")
    valid, message = validate_password(password)
    if not valid:
        raise ApiError(message, 400, "weak_password")

    app = create_app()
    with app.app_context():
        if User.query.filter_by(email=email).first():
            raise ApiError("An account with this email already exists.", 409, "email_exists")

        user = User(
            full_name=full_name.strip(),
            email=email,
            role=role,
            is_email_verified=True,
            is_active=True,
            consent_data_collection=True,
        )
        user.set_password(password)
        if role == "counsellor":
            user.counsellor_profile = CounsellorProfile(user=user, is_active=True)
        db.session.add(user)
        db.session.commit()
        return user


def prompt(label: str) -> str:
    return input(f"{label}: ").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin or counsellor account.")
    parser.add_argument("--role", choices=["admin", "counsellor"], default="admin")
    parser.add_argument("--email", help="Optional; prompted if omitted.")
    parser.add_argument("--full-name", help="Optional; prompted if omitted.")
    args = parser.parse_args()

    full_name = args.full_name or prompt("Full name")
    email = args.email or prompt("Email")

    password = getpass.getpass("Password: ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Error: passwords do not match.", file=sys.stderr)
        raise SystemExit(1)

    try:
        create_account(args.role, full_name, email, password)
    except ApiError as error:
        print(f"Error: {error.message}", file=sys.stderr)
        raise SystemExit(1)

    print(f"Created {args.role} account for {full_name.strip()} <{normalise_email(email)}>.")


if __name__ == "__main__":
    main()
