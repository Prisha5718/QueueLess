from math import ceil
from uuid import UUID

from pydantic import BaseModel

from ..engine.models import Organization, Status, Token
from ..engine.service import TERMINAL, QueueEngine
from ..prediction.features import capture
from ..prediction.model import PredictionService
from ..simulator_schemas import ServiceResponse, TokenResponse

HISTORY_LIMIT = 25


class CustomerService(ServiceResponse):
    estimated_wait_minutes: int | None
    prediction_method: str = "baseline"


class CustomerBranch(BaseModel):
    id: UUID
    name: str
    location: str
    services: list[CustomerService]


class CustomerToken(TokenResponse):
    branch_name: str
    branch_location: str
    service_name: str
    counter_name: str | None
    initial_wait_minutes: int | None = None
    initial_prediction_method: str | None = None


class CustomerDashboard(BaseModel):
    organization_id: UUID
    organization_name: str
    branches: list[CustomerBranch]
    active_tokens: list[CustomerToken]
    history: list[CustomerToken]
    history_truncated: bool


def customer_dashboard(
    engine: QueueEngine, organization: Organization, participant: UUID,
    predictions: PredictionService = PredictionService(), observations: dict | None = None,
) -> CustomerDashboard:
    """Project the current organization while its repository transaction is locked."""
    store = engine.store
    active_branches = {
        branch.id: CustomerBranch(id=branch.id, name=branch.name, location=branch.location, services=[])
        for branch in store.branches.values() if branch.active
    }
    for service in store.services.values():
        branch = active_branches.get(service.branch_id)
        if branch is not None:
            summary = ServiceResponse.from_summary(engine.service(service.id))
            features = capture(engine, service.id)
            estimated, _ = predictions.estimate(organization.id, features)
            seconds = features.baseline_seconds if estimated is None else estimated
            branch.services.append(CustomerService(
                **summary.model_dump(), estimated_wait_minutes=None if seconds is None else ceil(seconds / 60),
                prediction_method="synthetic_demo" if estimated is not None else "baseline",
            ))

    def describe(token: Token) -> CustomerToken:
        branch = store.branches[token.branch_id]
        counter = store.counters.get(token.counter_id) if token.counter_id else None
        observation = (observations or {}).get(token.id, {})
        predicted = observation.get("predicted_seconds")
        initial = predicted if predicted is not None else observation.get("baseline_seconds")
        return CustomerToken(
            **TokenResponse.from_view(engine.token(token.id)).model_dump(),
            branch_name=branch.name, branch_location=branch.location,
            service_name=store.services[token.service_id].name,
            initial_wait_minutes=None if initial is None else ceil(initial / 60),
            initial_prediction_method=None if initial is None else ("synthetic_demo" if predicted is not None else "baseline"),
            counter_name=counter.name if counter and token.status in {Status.CALLED, Status.IN_SERVICE} else None,
        )

    own = sorted(
        (token for token in store.tokens.values() if token.participant_id == participant),
        key=lambda token: (token.created_at, token.id), reverse=True,
    )
    active = [describe(token) for token in own if token.status not in TERMINAL]
    history = [token for token in own if token.status in TERMINAL]
    return CustomerDashboard(
        organization_id=organization.id, organization_name=organization.name,
        branches=list(active_branches.values()), active_tokens=active,
        history=[describe(token) for token in history[:HISTORY_LIMIT]],
        history_truncated=len(history) > HISTORY_LIMIT,
    )
