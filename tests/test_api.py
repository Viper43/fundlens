import pytest
from fastapi.testclient import TestClient

from fundlens.api import app, get_lens


@pytest.fixture
def client(make_lens):
    lens = make_lens()
    app.dependency_overrides[get_lens] = lambda: lens
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_the_answer_and_every_step(client):
    body = client.post("/ask", json={"question": "NAV of Alpha Flexi Cap"}).json()
    assert "Alpha Flexi Cap" in body["text"]
    assert [s["tool"] for s in body["steps"]] == ["search_funds", "latest_nav"]


@pytest.mark.parametrize("question", ["", "x" * 501])
def test_bad_questions_are_rejected(client, question):
    assert client.post("/ask", json={"question": question}).status_code == 422
