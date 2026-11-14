"""Provision account roles through a private, database-audited operator command."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
VALID_ROLES = ("candidate", "recruiter", "admin")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-user-id", type=int, required=True)
    parser.add_argument("--role", choices=VALID_ROLES, required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--actor-user-id", type=int)
    parser.add_argument(
        "--bootstrap-operator",
        help="Database operator identity for provisioning the first admin only.",
    )
    args = parser.parse_args()
    if not args.reason.strip():
        parser.error("--reason must not be blank.")
    if bool(args.actor_user_id) == bool(args.bootstrap_operator):
        parser.error("Provide exactly one of --actor-user-id or --bootstrap-operator.")
    if args.target_user_id < 1 or (
        args.actor_user_id is not None and args.actor_user_id < 1
    ):
        parser.error("User IDs must be positive integers.")
    if args.bootstrap_operator is not None and not args.bootstrap_operator.strip():
        parser.error("--bootstrap-operator must not be blank.")
    return args


def main() -> None:
    load_dotenv(ROOT / ".env")
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        raise RuntimeError("DATABASE_URL is not configured in the project root .env.")
    url = make_url(raw_url)
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Role provisioning requires a PostgreSQL DATABASE_URL.")
    connection_url = url.set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    args = parse_args()

    success_message = None
    with psycopg.connect(connection_url) as connection:
        with connection.transaction():
            target = connection.execute(
                "SELECT role FROM users WHERE id = %s FOR UPDATE",
                (args.target_user_id,),
            ).fetchone()
            if target is None:
                raise ValueError("Target user does not exist.")
            if target[0] == args.role:
                success_message = "No role change needed."
            else:
                if args.actor_user_id:
                    actor = connection.execute(
                        "SELECT role FROM users WHERE id = %s",
                        (args.actor_user_id,),
                    ).fetchone()
                    if actor is None or actor[0] != "admin":
                        raise PermissionError("The actor must be an administrator.")
                    connection.execute(
                        "SELECT set_config('careermatch.role_actor_id', %s, true)",
                        (str(args.actor_user_id),),
                    )
                    actor_label = f"admin user {args.actor_user_id}"
                else:
                    admin_exists = connection.execute(
                        "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
                    ).fetchone()
                    if admin_exists or args.role != "admin":
                        raise PermissionError(
                            "Bootstrap is allowed only to create the first administrator."
                        )
                    actor_label = args.bootstrap_operator.strip()

                connection.execute(
                    "SELECT set_config('careermatch.role_actor_label', %s, true)",
                    (actor_label,),
                )
                connection.execute(
                    "SELECT set_config('careermatch.role_change_reason', %s, true)",
                    (args.reason.strip(),),
                )
                connection.execute(
                    "UPDATE users SET role = %s WHERE id = %s",
                    (args.role, args.target_user_id),
                )
                success_message = (
                    f"Changed user {args.target_user_id} role from {target[0]} "
                    f"to {args.role}; the database trigger recorded the audit event."
                )

    print(success_message)


if __name__ == "__main__":
    main()
