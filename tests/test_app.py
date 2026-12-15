import time

import pytest

from app.main import MAX_WORK_MS, create_app


@pytest.fixture
def client():
    return create_app(ready_delay_seconds=0).test_client()


def test_home_says_which_pod_answered(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_json()
    assert body["message"] == "Hi Kubernetes, from Abhi!"
    assert body["pod"]
    assert "version" in body


def test_health_is_alive(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "alive"}


def test_ready_when_no_warm_up(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ready"}


def test_not_ready_during_warm_up_then_ready():
    client = create_app(ready_delay_seconds=0.3).test_client()
    assert client.get("/ready").status_code == 503
    time.sleep(0.35)
    assert client.get("/ready").status_code == 200


def test_metrics_count_requests(client):
    client.get("/")
    text = client.get("/metrics").get_data(as_text=True)
    assert "app_requests_total" in text
    assert 'endpoint="home"' in text
    assert "app_request_seconds" in text


def test_unknown_url_is_404_and_counted(client):
    assert client.get("/no-such-page").status_code == 404
    text = client.get("/metrics").get_data(as_text=True)
    assert 'endpoint="not_found"' in text


def test_work_burns_cpu_for_requested_time(client):
    start = time.perf_counter()
    response = client.get("/work?ms=50")
    elapsed = time.perf_counter() - start
    assert response.status_code == 200
    assert response.get_json()["worked_ms"] == 50
    assert elapsed >= 0.05


def test_work_is_capped(client):
    response = client.get("/work?ms=999999")
    assert response.get_json()["worked_ms"] == MAX_WORK_MS


@pytest.mark.parametrize("bad", ["abc", "-5", "1.5"])
def test_work_rejects_bad_input(client, bad):
    response = client.get(f"/work?ms={bad}")
    assert response.status_code == 400
    assert "error" in response.get_json()
