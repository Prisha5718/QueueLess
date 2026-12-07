"""Fictional private catalog for disposable customer tests and browser fixtures."""
from dataclasses import dataclass
from uuid import UUID, uuid4

from app.persistence.database import Database


@dataclass(frozen=True)
class QueueFixture:
    branch: UUID
    service: UUID
    counter: UUID


@dataclass(frozen=True)
class CustomerCatalog:
    organization: UUID
    second_organization: UUID
    main: QueueFixture
    annex: QueueFixture
    second: QueueFixture
    archived: QueueFixture


def fixture_catalog(database: Database) -> CustomerCatalog:
    if not database.schema.startswith("queueless_test_"):
        raise ValueError("Use a disposable test schema for the private customer catalog.")
    first, second = uuid4(), uuid4()
    main, annex, remote, archived = [QueueFixture(uuid4(), uuid4(), uuid4()) for _ in range(4)]
    with database.transaction() as conn:
        for identifier, name in ((first, "Willow Community Centre"), (second, "Juniper Learning Hub")):
            conn.execute(
                "INSERT INTO organizations (id, name, description, active) VALUES (%s, %s, '', true)",
                (identifier, name),
            )
        for scope, queue, branch, service, prefix, active, accepting in (
            (first, main, "Central branch", "Visitor assistance", "VA", True, True),
            (first, annex, "East annex", "Document collection", "DC", True, False),
            (first, archived, "Archived branch", "Archived service", "AR", False, True),
            (second, remote, "Learning branch", "Study enquiries", "SE", True, True),
        ):
            conn.execute(
                "INSERT INTO branches VALUES (%s, %s, %s, 'Fictional location', %s)",
                (queue.branch, scope, branch, active),
            )
            conn.execute(
                "INSERT INTO services VALUES (%s, %s, %s, %s, 8, 'Fictional service', true, %s, 0)",
                (queue.service, queue.branch, service, prefix, accepting),
            )
            conn.execute("INSERT INTO counters VALUES (%s, %s, 'Help desk', 'available', 0)",
                         (queue.counter, queue.branch))
            conn.execute("INSERT INTO counter_services VALUES (%s, %s, %s)",
                         (queue.counter, queue.service, queue.branch))
    return CustomerCatalog(first, second, main, annex, remote, archived)
