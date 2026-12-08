"""Explicit database setup commands. Importing the application performs no DDL."""
import argparse
from uuid import UUID

from .auth.access import provision_admin
from .business.service import issue
from .engine.models import MissingRecord, QueueConflict
from .main import Settings
from .persistence.database import Database, StorageUnavailable
from .persistence.migrations import migrate, seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "migrate", "seed", "provision-admin", "issue-activation", "revoke-activation", "activation-status"))
    parser.add_argument("--organization", type=UUID)
    parser.add_argument("--user", type=UUID)
    parser.add_argument("--create-organization-name")
    parser.add_argument("--code-id", type=UUID)
    parser.add_argument("--email")
    parser.add_argument("--hours", type=int, default=24, choices=range(1, 169), metavar="1-168")
    args = parser.parse_args()
    if args.action in {"revoke-activation", "activation-status"} and not args.code_id:
        parser.error("This action requires --code-id.")
    if args.action == "provision-admin" and not (args.organization and args.user):
        parser.error("provision-admin requires --organization and --user")
    settings = Settings()
    database = Database(settings.database_url.get_secret_value(), root_cert=settings.database_root_cert)
    try:
        if args.action == "check":
            with database.transaction() as conn:
                conn.execute("SELECT 1")
            print("PostgreSQL connection verified.")
        elif args.action == "migrate":
            print(f"Applied migrations: {migrate(database)}.")
        elif args.action == "seed":
            seed(database)
            print("Fictional demo catalogs are ready.")
        elif args.action == "issue-activation":
            print(issue(database, args.hours, args.email.strip() if args.email else None))
        elif args.action in {"revoke-activation", "activation-status"}:
            with database.transaction() as conn:
                if args.action == "revoke-activation":
                    conn.execute("""UPDATE business_activation_codes SET revoked_at=clock_timestamp()
                                    WHERE id=%s AND redeemed_at IS NULL AND revoked_at IS NULL""", (args.code_id,))
                row = conn.execute("""SELECT CASE WHEN redeemed_at IS NOT NULL THEN 'redeemed'
                    WHEN revoked_at IS NOT NULL THEN 'revoked' WHEN expires_at <= clock_timestamp() THEN 'expired'
                    ELSE 'available' END AS status FROM business_activation_codes WHERE id=%s""",
                    (args.code_id,)).fetchone()
            print(row["status"] if row else "Unknown code.")
        else:
            provision_admin(database, args.organization, args.user, args.create_organization_name)
            print("Organization administrator provisioned.")
    except (StorageUnavailable, MissingRecord, QueueConflict) as error:
        print(error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
