import logging
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException

from src.agent import AgentRunner, create_rss_agent
from src.schemas import AgentInvocationRequest, AgentInvocationResponse, HealthResponse

logger = logging.getLogger(__name__)

app = FastAPI(title="FastAPI RSS Agent", version="0.2.0")


def get_agent() -> AgentRunner:
    return create_rss_agent()


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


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
