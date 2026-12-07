"""Explicit database setup commands. Importing the application performs no DDL."""
import argparse

from .main import Settings
from .persistence.database import Database, StorageUnavailable
from .persistence.migrations import migrate, seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "migrate", "seed"))
    args = parser.parse_args()
    settings = Settings()
    database = Database(settings.database_url.get_secret_value(), root_cert=settings.database_root_cert)
    try:
        if args.action == "check":
            with database.transaction() as conn:
                conn.execute("SELECT 1")
            print("PostgreSQL connection verified.")
        elif args.action == "migrate":
            print(f"Applied migrations: {migrate(database)}.")
        else:
            seed(database)
            print("Fictional demo catalogs are ready.")
    except StorageUnavailable as error:
        print(error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
