import os

import pytest
from fastapi.testclient import TestClient

from src.app import app


@pytest.mark.integration
@pytest.mark.skipif(
    not os.getenv("RUN_INTEGRATION_TESTS"),
    reason="Set RUN_INTEGRATION_TESTS=1 with valid AWS credentials to run E2E tests.",
)
def test_invocations_live_bedrock_summary() -> None:
    client = TestClient(app)
    feed_url = "https://aws.amazon.com/jp/blogs/news/feed/"
    payload = {"prompt": f"{feed_url} のAWS最新情報を3件取得して要約してください。"}

    response = client.post("/invocations", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body.get("output"), str)
    assert len(body["output"].strip()) > 0
