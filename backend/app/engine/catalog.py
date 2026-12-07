from uuid import UUID, uuid5

from .models import Branch, Counter, Organization, Service
from .service import QueueEngine
from .storage import MemoryStore


CATALOG_NAMESPACE = UUID("571dba52-30bb-4ae6-9a45-4354d46f7c0e")


def catalog_id(name: str) -> UUID:
    return uuid5(CATALOG_NAMESPACE, name)


def build_salon(counters: int, service_minutes: int) -> tuple[QueueEngine, UUID]:
    if counters < 0:
        raise ValueError("Invalid counter count.")
    organization = Organization(catalog_id("salon"), "Studio North")
    branch = Branch(catalog_id("salon/main"), organization.id, "Studio North")
    service = Service(catalog_id("salon/walk-in"), branch.id, "Walk-in service", "QLS", service_minutes)
    workstations = tuple(Counter(catalog_id(f"salon/counter/{i + 1}"), branch.id, f"Counter {i + 1}", (service.id,)) for i in range(counters))
    return QueueEngine(MemoryStore((organization,), (branch,), (service,), workstations)), service.id


def build_college() -> tuple[QueueEngine, Organization, Branch]:
    organization = Organization(catalog_id("college"), "Northfield College", "Fictional college administration office")
    branch = Branch(catalog_id("college/main"), organization.id, "Main Campus", "Student Services Building")
    admissions = Service(catalog_id("college/admissions"), branch.id, "Admission enquiries", "ADM", 12, "Application and eligibility questions")
    fees = Service(catalog_id("college/fees"), branch.id, "Fee payments", "FEE", 6, "Simulated cashier enquiries")
    documents = Service(catalog_id("college/documents"), branch.id, "Document collection", "DOC", 5, "Certificates and transcripts")
    general = Service(catalog_id("college/general"), branch.id, "General enquiries", "GEN", 8, "Student records and office information")
    counters = (
        Counter(catalog_id("college/admissions-desk"), branch.id, "Admissions desk", (admissions.id,)),
        Counter(catalog_id("college/cashier-desk"), branch.id, "Cashier desk", (fees.id,)),
        Counter(catalog_id("college/student-services-desk"), branch.id, "Student services desk", (documents.id, general.id)),
        Counter(catalog_id("college/support-desk"), branch.id, "Support desk", (admissions.id, documents.id, general.id)),
    )
    store = MemoryStore((organization,), (branch,), (admissions, fees, documents, general), counters)
    return QueueEngine(store), organization, branch
