import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine

from app import database, main


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(
        URL.create("sqlite", database=str(tmp_path / "test.sqlite3"))
    )
    monkeypatch.setattr(database, "engine", engine)
    with TestClient(main.app) as c:
        yield c
    engine.dispose()


def test_browser_entry(client):
    response = client.get("/", follow_redirects=True)
    assert response.url.path == "/docs"
    assert response.status_code == 200
    assert client.get("/favicon.ico").status_code == 204


def test_crud(client):
    pair = {"question": "What's next?", "answer": "Test persistence."}
    res = client.post("/history", json=pair)
    assert res.status_code == 201
    path = f"/history/{res.json()['id']}"
    assert client.get(path).json() == res.json()
    pair["answer"] = "Edited"
    assert client.put(path, json=pair).json()["answer"] == "Edited"
    assert client.get("/history").json()[0]["answer"] == "Edited"
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.put(path, json=pair).status_code == 404
    assert client.delete(path).status_code == 404
    assert client.post("/ai/ask", json={"question": " "}).status_code == 422
    assert client.post("/history", json={}).status_code == 422


def test_ai(client, monkeypatch):
    def generate(url, **kwargs):
        assert kwargs["json"]["prompt"] == "2+2?"
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"done": True, "response": "4"},
        )

    monkeypatch.setattr(httpx, "post", generate)
    result = client.post("/ai/ask", json={"question": "2+2?"}).json()
    assert result["answer"] == "4"
    with TestClient(main.app) as reopened:
        assert reopened.get("/history").json() == [result]
        assert reopened.get("/ai/history").json() == [result]


@pytest.mark.parametrize(
    "failure,status",
    [
        (httpx.ConnectError("offline"), 503),
        (httpx.ReadTimeout("slow"), 504),
        (404, 503),
        (200, 502),
        (500, 502),
    ],
)
def test_failure(client, monkeypatch, failure, status):
    def generate(url, **kwargs):
        if isinstance(failure, Exception):
            raise failure
        return httpx.Response(failure, request=httpx.Request("POST", url), json={})

    monkeypatch.setattr(httpx, "post", generate)
    assert client.post("/ai/ask", json={"question": "Hello"}).status_code == status
    assert client.get("/history").json() == []
    assert (
        client.post("/history", json={"question": "Q", "answer": "A"}).status_code
        == 201
    )


def test_storage_error(client, tmp_path, monkeypatch):
    database.Base.metadata.drop_all(database.engine)
    assert (
        client.post("/history", json={"question": "Q", "answer": "A"}).status_code
        == 500
    )


def test_boundaries(client):
    assert client.get("/history/9223372036854775808").status_code == 422
    assert client.get("/history?limit=101").status_code == 422
    for question in ("First", "Second"):
        client.post("/history", json={"question": question, "answer": "A"})
    assert client.get("/history?limit=1").json()[0]["question"] == "Second"
    assert client.get("/history?offset=1").json()[0]["question"] == "First"


@pytest.mark.parametrize("retry_reason", ["stop", "length"])
def test_generation_limit(client, monkeypatch, retry_reason):
    budgets = []

    def generate(url, **kwargs):
        budgets.append(kwargs["json"]["options"]["num_predict"])
        reason = "length" if len(budgets) == 1 else retry_reason
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "done": True,
                "done_reason": reason,
                "response": "partial" if reason == "length" else "complete",
            },
        )

    monkeypatch.setattr(httpx, "post", generate)
    response = client.post("/ai/ask", json={"question": "Explain AI."})
    assert budgets == [1024, 2048]
    history = client.get("/history").json()
    if retry_reason == "length":
        assert response.status_code == 502
        assert history == []
    else:
        assert response.status_code == 200
        assert response.json()["answer"] == "complete"
        assert history == [response.json()]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_existing_database(tmp_path, monkeypatch):
    import sqlite3

    path = tmp_path / "old.sqlite3"
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE history(id INTEGER PRIMARY KEY AUTOINCREMENT,question TEXT NOT NULL,answer TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)"
    )
    db.execute(
        "INSERT INTO history VALUES(7,'Original','Saved','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z')"
    )
    db.commit()
    db.close()
    engine = create_engine(URL.create("sqlite", database=str(path)))
    monkeypatch.setattr(database, "engine", engine)
    with TestClient(main.app) as api:
        assert api.get("/ai/history").json()[0]["answer"] == "Saved"
        assert (
            api.post("/history", json={"question": "Next", "answer": "OK"}).json()["id"]
            == 8
        )
    engine.dispose()
