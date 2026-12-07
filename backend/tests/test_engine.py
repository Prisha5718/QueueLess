from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest

from app.engine.models import (
    Branch, Counter, CounterAction, CounterStatus, Organization, QueueConflict, Service, ServiceAction, Status,
)
from app.engine.service import QueueEngine
from app.engine.storage import MemoryStore


class Clock:
    def __init__(self):
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self):
        return self.now

    def advance(self, minutes):
        self.now += timedelta(minutes=minutes)


@pytest.fixture
def setup():
    org, other_org = Organization(uuid4(), "Office"), Organization(uuid4(), "Other office")
    branch, other_branch = Branch(uuid4(), org.id, "Main"), Branch(uuid4(), other_org.id, "Other")
    first = Service(uuid4(), branch.id, "Admissions", "ADM", 10)
    second = Service(uuid4(), other_branch.id, "Fees", "FEE", 7)
    one = Counter(uuid4(), branch.id, "Desk 1", (first.id,))
    two = Counter(uuid4(), branch.id, "Desk 2", (first.id,))
    three = Counter(uuid4(), other_branch.id, "Cashier", (second.id,))
    clock = Clock()
    store = MemoryStore((org, other_org), (branch, other_branch), (first, second), (one, two, three))
    return QueueEngine(store, clock), clock, first.id, second.id, one.id, two.id


def test_fifo_empty_and_independent_services(setup):
    engine, _, service, other, one, two = setup
    participant = uuid4()
    assert engine.call_next(one, service) is None
    first, second, third = [engine.join(service, customer) for customer in (participant, uuid4(), uuid4())]
    separate = engine.join(other, participant)
    assert separate.position == 1
    assert separate.token.organization_id != first.token.organization_id
    assert separate.token.branch_id != first.token.branch_id
    assert [item.token.number for item in (first, second, third, separate)] == ["ADM-001", "ADM-002", "ADM-003", "FEE-001"]
    assert len({item.token.id for item in (first, second, third, separate)}) == 4
    engine.cancel(second.token.id)
    assert engine.token(third.token.id).position == 2
    with pytest.raises(QueueConflict):
        engine.call_next(one, other)
    assert engine.call_next(one, service).token.id == first.token.id
    assert engine.call_next(two, service).token.id == third.token.id
    assert engine.service(other).waiting == 1


def test_lifecycle_and_session_timestamps(setup):
    engine, clock, service, _, one, two = setup
    participant = uuid4()
    token = engine.join(service, participant).token
    with pytest.raises(QueueConflict):
        engine.serve(one, token.id, ServiceAction.COMPLETE)
    called = engine.call_next(one, service).token
    assert called.status == Status.CALLED and called.called_at == clock.now and called.counter_id == one
    assert engine.counter(one)[0].status == CounterStatus.RESERVED
    assert engine.token(token.id).position is None
    for action in (CounterAction.PAUSE, CounterAction.CLOSE):
        with pytest.raises(QueueConflict):
            engine.change_counter(one, action)
    with pytest.raises(QueueConflict):
        engine.serve(two, token.id, ServiceAction.START)
    with pytest.raises(QueueConflict):
        engine.call_next(one, service)
    with pytest.raises(QueueConflict):
        engine.join(service, participant)
    with pytest.raises(QueueConflict):
        engine.serve(one, token.id, ServiceAction.COMPLETE)
    started = engine.serve(one, token.id, ServiceAction.START).token
    assert started.status == Status.IN_SERVICE and started.started_at == clock.now
    assert engine.counter(one)[0].status == CounterStatus.BUSY
    with pytest.raises(QueueConflict):
        engine.cancel(token.id)
    clock.advance(4)
    completed = engine.serve(one, token.id, ServiceAction.COMPLETE).token
    assert completed.status == Status.COMPLETED and completed.completed_at == clock.now
    assert engine.store.sessions[token.id].duration_seconds == 240
    assert engine.counter(one)[0].status == CounterStatus.AVAILABLE
    with pytest.raises(QueueConflict):
        engine.cancel(token.id)
    with pytest.raises(QueueConflict):
        engine.serve(one, token.id, ServiceAction.COMPLETE)
    assert [event.kind for event in engine.dashboard()[3]] == ["completed", "in_service", "called", "joined"]
    assert engine.join(service, participant).token.id != token.id


@pytest.mark.parametrize("outcome", [Status.CANCELLED, Status.NO_SHOW])
def test_release_called_token_and_allow_rejoin(setup, outcome):
    engine, clock, service, _, one, _ = setup
    participant = uuid4()
    token = engine.join(service, participant).token
    engine.call_next(one, service)
    result = (engine.cancel(token.id) if outcome == Status.CANCELLED
              else engine.serve(one, token.id, ServiceAction.NO_SHOW)).token
    assert result.status == outcome
    assert (result.cancelled_at if outcome == Status.CANCELLED else result.no_show_at) == clock.now
    assert engine.counter(one)[0].status == CounterStatus.AVAILABLE
    assert engine.join(service, participant).position == 1
    engine.call_next(one, service)
    with pytest.raises(QueueConflict):
        engine.serve(one, token.id, ServiceAction.START)


def test_estimates_reflect_counter_availability(setup):
    engine, clock, service, _, one, two = setup
    assert engine.service(service).waiting == 0
    engine.change_counter(two, CounterAction.PAUSE)
    first, second = [engine.join(service, uuid4()) for _ in range(2)]
    assert [first.estimated_wait_minutes, second.estimated_wait_minutes] == [0, 10]
    engine.call_next(one, service)
    assert engine.token(second.token.id).estimated_wait_minutes == 10
    engine.serve(one, first.token.id, ServiceAction.START)
    clock.advance(4)
    assert engine.token(second.token.id).estimated_wait_minutes == 6
    engine.change_counter(two, CounterAction.RESUME)
    assert engine.token(second.token.id).estimated_wait_minutes == 0
    engine.call_next(two, service)
    engine.serve(two, second.token.id, ServiceAction.START)
    clock.advance(2)
    third, fourth = [engine.join(service, uuid4()) for _ in range(2)]
    assert [third.estimated_wait_minutes, fourth.estimated_wait_minutes] == [4, 8]


def test_no_operating_counters_and_recent_samples(setup):
    engine, clock, service, _, one, two = setup
    engine.change_counter(two, CounterAction.CLOSE)
    engine.change_counter(one, CounterAction.PAUSE)
    token = engine.join(service, uuid4())
    assert token.estimated_wait_minutes is None
    engine.change_counter(one, CounterAction.RESUME)
    for minutes in (2, 3, 4):
        if minutes != 2:
            token = engine.join(service, uuid4())
        engine.call_next(one, service)
        engine.serve(one, token.token.id, ServiceAction.START)
        clock.advance(minutes)
        engine.serve(one, token.token.id, ServiceAction.COMPLETE)
    assert engine.join(service, uuid4()).estimated_wait_minutes == 0
    assert engine.join(service, uuid4()).estimated_wait_minutes == 3
    engine.change_counter(two, CounterAction.REOPEN)
    assert engine.join(service, uuid4()).estimated_wait_minutes == 3


def race(*operations):
    barrier = Barrier(len(operations))

    def run(operation):
        barrier.wait(timeout=5)
        try:
            return operation()
        except QueueConflict:
            return "conflict"

    with ThreadPoolExecutor(max_workers=len(operations)) as executor:
        return list(executor.map(run, operations))


def test_simultaneous_joins_and_calls(setup):
    engine, _, service, _, one, two = setup
    participant = uuid4()
    results = race(lambda: engine.join(service, participant), lambda: engine.join(service, participant))
    assert results.count("conflict") == 1
    assert engine.service(service).waiting == 1
    results = race(lambda: engine.call_next(one, service), lambda: engine.call_next(two, service))
    assert results.count(None) == 1
    assert engine.dashboard()[2][Status.CALLED] == 1
    customers = [uuid4(), uuid4()]
    joined = race(*(lambda customer=customer: engine.join(service, customer) for customer in customers))
    assert sorted(item.position for item in joined) == [1, 2]
    assert {item.token.number for item in joined} == {"ADM-002", "ADM-003"}


def test_cancel_call_race_and_repeated_completion(setup):
    engine, _, service, _, one, _ = setup
    token = engine.join(service, uuid4()).token
    race(lambda: engine.cancel(token.id), lambda: engine.call_next(one, service))
    assert engine.token(token.id).token.status == Status.CANCELLED
    assert engine.counter(one)[0].token_id is None
    assert engine.service(service).waiting == 0
    next_token = engine.join(service, uuid4()).token
    engine.call_next(one, service)
    engine.serve(one, next_token.id, ServiceAction.START)
    results = race(
        lambda: engine.serve(one, next_token.id, ServiceAction.COMPLETE),
        lambda: engine.serve(one, next_token.id, ServiceAction.COMPLETE),
    )
    assert results.count("conflict") == 1
    assert engine.dashboard()[2][Status.COMPLETED] == 1
    assert sum(event.kind == "completed" for event in engine.dashboard()[3]) == 1


def test_catalog_rejects_cross_branch_counter(setup):
    engine, _, service, other, _, _ = setup
    store = engine.store
    wrong_counter = Counter(uuid4(), store.services[service].branch_id, "Invalid", (other,))
    with pytest.raises(ValueError, match="own branch"):
        MemoryStore(
            tuple(store.organizations.values()), tuple(store.branches.values()),
            tuple(store.services.values()), (wrong_counter,),
        )
