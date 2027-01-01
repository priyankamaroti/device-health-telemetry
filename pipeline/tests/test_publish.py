"""Publishing is tested against a small stand-in for the Firestore client."""
import pytest

from telemetry import pipeline
from telemetry.publish import publish


class FakeFirestore:
    def __init__(self):
        self.docs, self.fail = {}, False

    def collection(self, name):
        return FakeRef(self, name)

    def batch(self):
        return FakeBatch(self)


class FakeRef:
    def __init__(self, client, path):
        self.client, self.path = client, path

    def document(self, name):
        return FakeRef(self.client, f"{self.path}/{name}")

    collection = document


class FakeBatch:
    def __init__(self, client):
        self.client, self.writes = client, []

    def set(self, ref, doc):
        self.writes.append((ref.path, doc))

    def commit(self):
        if self.client.fail:
            raise ConnectionError("offline")
        self.client.docs.update(self.writes)


@pytest.fixture
def client():
    return FakeFirestore()


def test_writes_readings_latest_state_and_anomalies(db, make_row, client):
    pipeline.run(db, [make_row(i) for i in range(20)] + [make_row(20, cpu_pct=95)], "t")
    assert publish(db, client) == {"readings": 21, "anomalies": 1, "writes": 23}
    assert client.docs["devices/laptop-1"]["cpu"] == 95
    assert client.docs["devices/laptop-1/readings/2026-01-01T09:00:00Z"]["cpu"] == 20
    assert "anomalies/laptop-1_2026-01-01T09:20:00Z_cpu_pct" in client.docs


def test_rows_are_sent_once(db, make_row, client):
    pipeline.run(db, [make_row()], "t")
    publish(db, client)
    assert publish(db, client)["writes"] == 0


def test_rows_stay_queued_when_firestore_is_down(db, make_row, client):
    pipeline.run(db, [make_row()], "t")
    client.fail = True
    with pytest.raises(ConnectionError):
        publish(db, client)
    client.fail = False
    assert publish(db, client)["readings"] == 1


def test_late_reading_does_not_move_status_backwards(db, make_row, client):
    pipeline.run(db, [make_row(10, cpu_pct=33)], "t")
    publish(db, client)
    pipeline.run(db, [make_row(1, cpu_pct=11)], "t")
    publish(db, client)
    assert client.docs["devices/laptop-1"]["cpu"] == 33
