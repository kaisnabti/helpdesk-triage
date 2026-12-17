import pytest

import app as webapp


@pytest.fixture
def client(tmp_path):
    webapp.app.config["DB_PATH"] = str(tmp_path / "test.db")
    webapp.app.config["TESTING"] = True
    return webapp.app.test_client()


def test_log_ticket_and_see_it_in_the_queue(client):
    r = client.post("/new", data={"requester": "Sam Taylor", "text": "The printer is jammed"}, follow_redirects=True)
    assert r.status_code == 200 and b"printer" in r.data
    assert b"The printer is jammed" in client.get("/").data


def test_second_report_is_flagged_as_duplicate(client):
    client.post("/api/tickets", json={"requester": "A", "text": "The first floor printer is jammed"})
    r = client.post("/api/tickets", json={"requester": "B", "text": "Printer on the first floor is jammed"})
    assert r.status_code == 201 and r.get_json()["duplicate_of"] == 1


def test_api_needs_text(client):
    assert client.post("/api/triage", json={}).status_code == 400


def test_changing_priority_moves_the_deadline(client):
    client.post("/api/tickets", json={"requester": "A", "text": "Please install Zoom"})
    before = client.get("/ticket/1").data
    client.post("/ticket/1/update", data={"category": "software", "priority": "P1"})
    after = client.get("/ticket/1").data
    assert b"P1" in after and before != after


def test_close_removes_from_queue(client):
    client.post("/api/tickets", json={"requester": "A", "text": "Please install Zoom"})
    client.post("/ticket/1/update", data={"close": "1"})
    assert b"No open tickets" in client.get("/").data
