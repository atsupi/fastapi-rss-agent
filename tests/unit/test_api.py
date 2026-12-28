from fastapi.testclient import TestClient

from src.app import app, get_agent


class StubAgent:
    def __init__(self, reply: str = "要約結果です", *, should_fail: bool = False) -> None:
        self.reply = reply
        self.should_fail = should_fail
        self.received_prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.received_prompts.append(prompt)
        if self.should_fail:
            msg = "Bedrock invocation error"
            raise RuntimeError(msg)
        return self.reply


def test_invocations_with_prompt() -> None:
    stub = StubAgent(reply="AWS最新情報の要約です。")
    app.dependency_overrides[get_agent] = lambda: stub
    try:
        client = TestClient(app)
        response = client.post(
            "/invocations",
            json={"prompt": "最新ニュースを3件要約してください。"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"output": "AWS最新情報の要約です。"}
    assert stub.received_prompts == ["最新ニュースを3件要約してください。"]


def test_invocations_with_message_alias() -> None:
    stub = StubAgent(reply="代替フィールドの応答です。")
    app.dependency_overrides[get_agent] = lambda: stub
    try:
        client = TestClient(app)
        response = client.post("/invocations", json={"message": "最新記事を教えて"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"output": "代替フィールドの応答です。"}
    assert stub.received_prompts == ["最新記事を教えて"]


def test_invocations_rejects_empty_payload() -> None:
    client = TestClient(app)
    response = client.post("/invocations", json={"prompt": "   "})

    assert response.status_code == 422


def test_invocations_returns_502_when_agent_fails() -> None:
    stub = StubAgent(should_fail=True)
    app.dependency_overrides[get_agent] = lambda: stub
    try:
        client = TestClient(app)
        response = client.post("/invocations", json={"prompt": "テスト"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert "detail" in response.json()


def test_health_check() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
