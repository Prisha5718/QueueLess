from fastapi import APIRouter
from pydantic import UUID4

from .engine.catalog import build_college
from .engine.models import CounterAction, CounterStatus, QueueEvent, ServiceAction
from .simulator_schemas import (
    ActionRequest, CallRequest, CounterResponse, Dashboard, JoinRequest, ServiceResponse, Statistics, TokenResponse,
)


def simulator_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/demo/simulator", tags=["Development simulator"])
    engine, organization, branch = build_college()

    @router.get("/dashboard")
    def dashboard() -> Dashboard:
        services, counters, counts, events = engine.dashboard()
        return Dashboard(
            organization=organization, branch=branch,
            services=[ServiceResponse.from_summary(service) for service in services],
            counters=[CounterResponse.from_counter(*counter) for counter in counters],
            statistics=Statistics(
                tokens=counts,
                available_counters=sum(counter.status == CounterStatus.AVAILABLE for counter, _ in counters),
            ),
            events=events,
        )

    @router.get("/services")
    def services() -> list[ServiceResponse]:
        return dashboard().services

    @router.get("/services/{service_id}/queue")
    def service_queue(service_id: UUID4) -> ServiceResponse:
        return ServiceResponse.from_summary(engine.service(service_id))

    @router.post("/services/{service_id}/join", status_code=201)
    def join(service_id: UUID4, request: JoinRequest) -> TokenResponse:
        return TokenResponse.from_view(engine.join(service_id, request.participant_id))

    @router.get("/tokens/{token_id}")
    def token(token_id: UUID4) -> TokenResponse:
        return TokenResponse.from_view(engine.token(token_id))

    @router.post("/tokens/{token_id}/cancel")
    def cancel(token_id: UUID4) -> TokenResponse:
        return TokenResponse.from_view(engine.cancel(token_id))

    @router.get("/counters")
    def counters() -> list[CounterResponse]:
        return dashboard().counters

    @router.get("/counters/{counter_id}")
    def counter(counter_id: UUID4) -> CounterResponse:
        return CounterResponse.from_counter(*engine.counter(counter_id))

    @router.post("/counters/{counter_id}/call-next")
    def call_next(counter_id: UUID4, request: CallRequest) -> TokenResponse | None:
        view = engine.call_next(counter_id, request.service_id)
        return TokenResponse.from_view(view) if view else None

    @router.post("/counters/{counter_id}/service/{action}")
    def serve(counter_id: UUID4, action: ServiceAction, request: ActionRequest) -> TokenResponse:
        return TokenResponse.from_view(engine.serve(counter_id, request.token_id, action))

    @router.post("/counters/{counter_id}/availability/{action}")
    def availability(counter_id: UUID4, action: CounterAction) -> CounterResponse:
        return CounterResponse.from_counter(engine.change_counter(counter_id, action))

    @router.get("/statistics")
    def statistics() -> Statistics:
        return dashboard().statistics

    @router.get("/events")
    def events() -> list[QueueEvent]:
        return dashboard().events

    return router
