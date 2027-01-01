"""Provision a trusted staff role from the server command line.

Run from the backend directory:
    python -m scripts.set_user_role --email teacher@example.org --role teacher --yes

This command intentionally has no HTTP equivalent. Public registration always
creates students; role assignment requires trusted operating-system access to
the backend environment and database.
"""

import argparse
import sys

from app.core.database import SessionLocal
from app.models.user import User


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Assign a trusted school staff role to an existing account."
    )
    parser.add_argument("--email", required=True, help="Email of the existing account.")
    parser.add_argument(
        "--role",
        required=True,
        choices=("student", "teacher", "educator", "admin"),
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm the role change.",
    )
    parser.add_argument(
        "--confirm-admin-grant",
        action="store_true",
        help="Additional acknowledgement required when granting administrator access.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    email = args.email.strip().lower()

    if not args.yes:
        print("Refus : ajoutez --yes pour confirmer explicitement.")
        return 2
    if args.role == "admin" and not args.confirm_admin_grant:
        print("Refus : un rôle administrateur exige aussi --confirm-admin-grant.")
        return 2

    session = SessionLocal()
    try:
        user = session.query(User).filter(User.email == email).one_or_none()
        if user is None:
            print("Compte introuvable. Aucun compte n'a été créé.")
            return 1
        if not user.is_active:
            print("Compte désactivé. Réactivez et vérifiez le compte séparément.")
            return 1

        old_role = (user.role or "student").strip().lower()
        if old_role == args.role:
            print(f"Aucun changement : le compte possède déjà le rôle {args.role}.")
            return 0

        user.role = args.role
        session.commit()
        print(f"Rôle modifié : {email} ({old_role} -> {args.role}).")
        print("La personne doit se reconnecter pour obtenir un jeton avec le nouveau rôle.")
        return 0
    except Exception:
        session.rollback()
        print("Échec de la modification du rôle. Aucune confirmation n'a été émise.")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
