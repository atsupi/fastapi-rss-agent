from pydantic import BaseModel, Field, model_validator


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


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="ヘルスチェック状態")
