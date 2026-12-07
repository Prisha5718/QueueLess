from uuid import UUID, uuid4

from .models import Branch, Counter, Organization, Service
from .service import QueueEngine
from .storage import MemoryStore


def build_salon(counters: int, service_minutes: int) -> tuple[QueueEngine, UUID]:
    if counters < 0:
        raise ValueError("Invalid counter count.")
    organization = Organization(uuid4(), "Studio North")
    branch = Branch(uuid4(), organization.id, "Studio North")
    service = Service(uuid4(), branch.id, "Walk-in service", "QLS", service_minutes)
    workstations = tuple(Counter(uuid4(), branch.id, f"Counter {i + 1}", (service.id,)) for i in range(counters))
    return QueueEngine(MemoryStore((organization,), (branch,), (service,), workstations)), service.id


def build_college() -> tuple[QueueEngine, Organization, Branch]:
    organization = Organization(uuid4(), "Northfield College", "Fictional college administration office")
    branch = Branch(uuid4(), organization.id, "Main Campus", "Student Services Building")
    admissions = Service(uuid4(), branch.id, "Admission enquiries", "ADM", 12, "Application and eligibility questions")
    fees = Service(uuid4(), branch.id, "Fee payments", "FEE", 6, "Simulated cashier enquiries")
    documents = Service(uuid4(), branch.id, "Document collection", "DOC", 5, "Certificates and transcripts")
    general = Service(uuid4(), branch.id, "General enquiries", "GEN", 8, "Student records and office information")
    counters = (
        Counter(uuid4(), branch.id, "Admissions desk", (admissions.id,)),
        Counter(uuid4(), branch.id, "Cashier desk", (fees.id,)),
        Counter(uuid4(), branch.id, "Student services desk", (documents.id, general.id)),
        Counter(uuid4(), branch.id, "Support desk", (admissions.id, documents.id, general.id)),
    )
    store = MemoryStore((organization,), (branch,), (admissions, fees, documents, general), counters)
    return QueueEngine(store), organization, branch
