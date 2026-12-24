import pytest
from conftest import groq_error
from fastapi.testclient import TestClient
from groq import RateLimitError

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


def test_a_conversation_continues_only_with_its_own_id(client):
    first = client.post("/ask", json={"question": "NAV of Alpha Flexi Cap"}).json()
    follow_up = {"question": "and over 2 years?"}
    assert client.post("/ask", json=follow_up).json()["steps"] == []  # someone else's new conversation
    [step] = client.post("/ask", json={**follow_up, "conversation": first["conversation"]}).json()["steps"]
    assert step["inputs"] == {"code": 1, "years": 2}


def use(lens):
    app.dependency_overrides[get_lens] = lambda: lens


@pytest.mark.parametrize("approved, tools", [(True, ["search_funds", "latest_nav"]), (False, ["search_funds"])])
def test_approve(client, make_lens, approved, tools):
    use(make_lens(ask_before_tools=True))
    body = client.post("/ask", json={"question": "NAV of Alpha Flexi Cap"}).json()
    answer = {"approved": approved, "conversation": body["conversation"]}
    while body["waiting_for"]:
        body = client.post("/approve", json=answer).json()
    assert [s["tool"] for s in body["steps"]] == tools
    assert ("You said no" in body["text"]) is (not approved)
    assert client.post("/approve", json=answer).status_code == 409  # nothing is waiting any more


def test_approve_needs_a_conversation(client):
    assert client.post("/approve", json={"approved": True}).status_code == 422


def test_the_free_limit_gives_a_plain_message(client, make_lens):
    use(make_lens(groq_error(RateLimitError, 429, "limit for organization org_123")))
    reply = client.post("/ask", json={"question": "NAV of Alpha?"})
    assert reply.status_code == 429 and "org_123" not in reply.text and "limit" in reply.json()["detail"]
