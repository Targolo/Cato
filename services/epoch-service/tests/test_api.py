import pytest
from fastapi.testclient import TestClient

from epoch_service.app import create_app
from epoch_service.config import Config

CONFIG = Config(host="127.0.0.1", port=0, epoch_path="/epoch", health_path="/health")


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(CONFIG))


@pytest.mark.parametrize(
    ("date", "epoch"),
    [
        ("2026-06-15T10:00:00Z", 1781517600),  # example from the assignment
        ("2026-06-15T12:00:00+02:00", 1781517600),  # same instant, other offset
        ("2026-06-15T10:00:00.999999999Z", 1781517600),  # fraction dropped
        ("1970-01-01T00:00:00Z", 0),
        ("1969-12-31T23:59:59.5Z", -1),  # before 1970: rounds down, not toward zero
    ],
)
def test_epoch(client: TestClient, date: str, epoch: int) -> None:
    response = client.post("/epoch", json={"date": date})
    assert response.status_code == 200
    assert response.json() == {"epoch": epoch}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("not json", "not valid JSON"),
        ('["2026-06-15T10:00:00Z"]', "'date' field"),
        ("{}", "'date' field"),
        ('{"date": 1781517600}', "must be a string"),
        ('{"date": "yesterday"}', "not a valid ISO-8601 date"),
        ('{"date": "2026-02-30T10:00:00Z"}', "not a valid ISO-8601 date"),
        ('{"date": "2026-06-15T10:00:00"}', "must include a timezone"),
    ],
)
def test_bad_request(client: TestClient, body: str, message: str) -> None:
    response = client.post("/epoch", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert message in response.json()["error"]


def test_wrong_content_type(client: TestClient) -> None:
    response = client.post(
        "/epoch", content='{"date": "2026-06-15T10:00:00Z"}', headers={"Content-Type": "text/plain"}
    )
    assert response.status_code == 415
    assert response.json() == {"error": "Content-Type must be application/json"}


def test_content_type_with_charset(client: TestClient) -> None:
    response = client.post(
        "/epoch",
        content='{"date": "2026-06-15T10:00:00Z"}',
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    assert response.status_code == 200


def test_wrong_method(client: TestClient) -> None:
    response = client.get("/epoch")
    assert response.status_code == 405
    assert "error" in response.json()


def test_unknown_path(client: TestClient) -> None:
    response = client.post("/nope", json={"date": "2026-06-15T10:00:00Z"})
    assert response.status_code == 404
    assert "error" in response.json()


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_paths_come_from_config() -> None:
    config = Config(host="127.0.0.1", port=0, epoch_path="/v2/epoch", health_path="/healthz")
    client = TestClient(create_app(config))
    assert client.post("/v2/epoch", json={"date": "2026-06-15T10:00:00Z"}).status_code == 200
    assert client.get("/healthz").status_code == 200
    assert client.post("/epoch", json={"date": "2026-06-15T10:00:00Z"}).status_code == 404
