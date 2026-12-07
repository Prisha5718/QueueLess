"""Explicit database setup commands. Importing the application performs no DDL."""
import argparse
from uuid import UUID

from .auth.access import provision_admin
from .engine.models import MissingRecord, QueueConflict
from .main import Settings
from .persistence.database import Database, StorageUnavailable
from .persistence.migrations import migrate, seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "migrate", "seed", "provision-admin"))
    parser.add_argument("--organization", type=UUID)
    parser.add_argument("--user", type=UUID)
    parser.add_argument("--create-organization-name")
    args = parser.parse_args()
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
        else:
            provision_admin(database, args.organization, args.user, args.create_organization_name)
            print("Organization administrator provisioned.")
    except (StorageUnavailable, MissingRecord, QueueConflict) as error:
        print(error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
