import logging
import os
from typing import Annotated, Any, Protocol

import feedparser
import uvicorn
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator
from strands import Agent, tool

load_dotenv()

logger = logging.getLogger(__name__)

DEFAULT_MODEL_ID = "jp.anthropic.claude-sonnet-4-6"
SYSTEM_PROMPT = "あなたはRSSフィードを取得してまとめるニュースアシスタントです。"


class AgentRunner(Protocol):
    def __call__(self, prompt: str) -> Any: ...


# 1. RSS取得ツール
@tool
def fetch_rss_feed(url: str, limit: int = 5) -> str:
    """指定されたURLのRSS/Atomフィードを取得し、最新のエントリ一覧を返します。"""
    feed = feedparser.parse(url)
    if feed.bozo and not feed.entries:
        return f"エラー: RSSフィードの取得に失敗しました (URL: {url})"

    entries = feed.entries[:limit]
    if not entries:
        return "フィード内に記事が見つかりませんでした。"

    feed_title = str(feed.feed.get("title", "RSS Feed"))
    results = [f"【{feed_title}】最新{len(entries)}件:\n"]
    for i, entry in enumerate(entries, 1):
        title = str(entry.get("title", "タイトルなし"))
        link = str(entry.get("link", "#"))
        published = str(entry.get("published", entry.get("updated", "日時不明")))
        summary = str(entry.get("summary", ""))[:100]
        results.append(
            f"{i}. {title}\n"
            f"   - リンク: {link}\n"
            f"   - 公開日: {published}\n"
            f"   - 概要: {summary}...\n"
        )
    return "\n".join(results)


# 2. Strands Agent ファクトリ（リクエスト単位で生成し、import時のAWS依存と状態混線を回避）
def create_rss_agent() -> AgentRunner:
    model_id = os.getenv("MODEL_ID") or DEFAULT_MODEL_ID
    agent: AgentRunner = Agent(
        model=model_id,
        tools=[fetch_rss_feed],
        system_prompt=SYSTEM_PROMPT,
    )
    return agent


def get_agent() -> AgentRunner:
    return create_rss_agent()


# 3. FastAPIサーバーと入出力スキーマ定義
app = FastAPI(title="FastAPI RSS Agent", version="0.2.0")


class AgentInvocationRequest(BaseModel):
    prompt: str | None = Field(default=None, description="エージェントへの指示")
    message: str | None = Field(default=None, description="プロンプトの代替フィールド")

    @model_validator(mode="after")
    def validate_prompt_presence(self) -> "AgentInvocationRequest":
        if not self.resolved_prompt:
            msg = "Either 'prompt' or 'message' must be a non-empty string."
            raise ValueError(msg)
        return self

    @property
    def resolved_prompt(self) -> str:
        raw = self.prompt if self.prompt is not None else (self.message or "")
        return raw.strip()


class AgentInvocationResponse(BaseModel):
    output: str = Field(..., description="エージェントからの応答テキスト")


@app.post("/invocations", response_model=AgentInvocationResponse)
def handle_agent_invocation(
    request_data: AgentInvocationRequest,
    agent: Annotated[AgentRunner, Depends(get_agent)],
) -> AgentInvocationResponse:
    try:
        response = agent(request_data.resolved_prompt)
    except Exception as exc:
        logger.exception("Agent invocation failed")
        raise HTTPException(
            status_code=502,
            detail="エージェントの実行中にエラーが発生しました。",
        ) from exc
    return AgentInvocationResponse(output=str(response))


if __name__ == "__main__":
    uvicorn.run("src.app:app", host="127.0.0.1", port=8000, reload=True)
