import argparse
import os
from getpass import getpass

from email_validator import validate_email
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import SessionLocal, init_db
from .models import Department, User
from .security import hash_password


def ensure_account(
    db: Session, email: str, password: str, role: str, department: str | None = None
) -> bool:
    address = validate_email(email, check_deliverability=False).normalized.lower()
    allowed = (
        {role, "super_administrator"} if role == "government_administrator" else {role}
    )

    def matches(user: User) -> bool:
        if user.role not in allowed or user.department_id != department:
            raise ValueError("Address belongs to a different role or department")
        return False

    user = db.scalar(select(User).where(User.email == address))
    if user:
        return matches(user)
    if len(password) < 12 or len(password.encode()) > 72:
        raise ValueError("Use at least 12 characters and at most 72 UTF-8 bytes")
    db.add(
        User(
            name=address.split("@")[0],
            email=address,
            password_hash=hash_password(password),
            role=role,
            department_id=department,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(User).where(User.email == address))
        if existing:
            return matches(existing)
        raise
    return True


def create_admin(db: Session, email: str, password: str) -> bool:
    return ensure_account(db, email, password, "government_administrator")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "baseline-evidence", help="Inventory existing attachments without a checksum"
    )
    admin = sub.add_parser("create-admin")
    admin.add_argument("--email", default=os.getenv("BOOTSTRAP_ADMIN_EMAIL"))
    staff = sub.add_parser("create-staff")
    staff.add_argument("--email", required=True)
    staff.add_argument(
        "--role", choices=["department_manager", "department_officer"], required=True
    )
    staff.add_argument("--department", required=True)
    args = parser.parse_args()
    init_db()
    with SessionLocal() as db:
        if args.command == "baseline-evidence":
            from .services.evidence import baseline_legacy_evidence

            completed, missing = baseline_legacy_evidence(db)
            print(
                f"Checksums recorded: {completed}. Unavailable objects: {len(missing)}."
            )
            if missing:
                parser.exit(1, "\n".join(missing) + "\n")
            return
        try:
            if args.command == "create-admin":
                created = create_admin(
                    db,
                    args.email or input("Email: "),
                    os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or getpass("Password: "),
                )
            else:
                department = db.scalar(
                    select(Department).where(Department.name == args.department)
                )
                if not department:
                    parser.exit(2, "Unknown department. Check /api/departments.\n")
                created = ensure_account(
                    db, args.email, getpass("Password: "), args.role, department.id
                )
        except ValueError as exc:
            parser.exit(2, f"{exc}\n")
    print("Account created." if created else "Account already exists.")


if __name__ == "__main__":
    main()
