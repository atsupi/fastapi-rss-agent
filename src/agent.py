from typing import Any, Protocol

from strands import Agent

from src.config import Settings, get_settings
from src.tools.rss import fetch_rss_feed

SYSTEM_PROMPT = "あなたはRSSフィードを取得してまとめるニュースアシスタントです。"


class AgentRunner(Protocol):
    def __call__(self, prompt: str) -> Any: ...


def create_rss_agent(settings: Settings | None = None) -> AgentRunner:
    resolved_settings = settings or get_settings()
    agent: AgentRunner = Agent(
        model=resolved_settings.model_id,
        tools=[fetch_rss_feed],
        system_prompt=SYSTEM_PROMPT,
    )
    return agent
