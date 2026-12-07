from uuid import uuid4

import pytest

from app.queue import DemoQueue, QueueConflict, Status


def test_fifo_and_updated_positions():
    queue = DemoQueue()
    first, second, third = [queue.join(uuid4()) for _ in range(3)]
    assert [queue.get(token.id).position for token in (first, second, third)] == [1, 2, 3]
    assert [token.number for token in (first, second, third)] == ["QLS-001", "QLS-002", "QLS-003"]
    assert len({first.id, second.id, third.id}) == 3
    queue.cancel(second.id)
    assert queue.get(first.id).position == 1
    assert queue.get(third.id).position == 2


def test_duplicate_active_token():
    queue = DemoQueue()
    participant = uuid4()
    queue.join(participant)
    with pytest.raises(QueueConflict):
        queue.join(participant)
    assert queue.waiting_count() == 1


def test_wait_estimate_uses_counter_batches():
    queue = DemoQueue(counters=2, service_minutes=8)
    estimates = [queue.join(uuid4()).estimated_wait_minutes for _ in range(5)]
    assert estimates == [0, 0, 8, 8, 16]


def test_zero_counters():
    queue = DemoQueue(counters=0)
    token = queue.join(uuid4())
    assert token.position == 1
    assert token.estimated_wait_minutes is None


def test_cancel_frees_participant_to_rejoin():
    queue = DemoQueue()
    participant = uuid4()
    token = queue.join(participant)
    cancelled = queue.cancel(token.id)
    assert queue.get(token.id) == cancelled
    assert cancelled.status is Status.CANCELLED
    assert cancelled.position is None and cancelled.estimated_wait_minutes is None
    assert queue.waiting_count() == 0
    assert queue.join(participant).id != token.id


def test_cancelled_is_terminal():
    queue = DemoQueue()
    token = queue.join(uuid4())
    queue.cancel(token.id)
    with pytest.raises(QueueConflict):
        queue.cancel(token.id)
