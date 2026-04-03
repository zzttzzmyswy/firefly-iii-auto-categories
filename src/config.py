from __future__ import annotations

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    firefly_base_url: str = Field(
        ...,
        validation_alias=AliasChoices("FIREFLY_BASE_URL"),
        description="例如 https://mn.zztweb.top（不要带 /api/v1）",
    )
    firefly_token: str = Field(..., validation_alias=AliasChoices("FIREFLY_TOKEN"))

    openai_api_key: str = Field(..., validation_alias=AliasChoices("OPENAI_API_KEY"))
    openai_model: str = Field(
        "gpt-4o-mini",
        validation_alias=AliasChoices("OPENAI_MODEL"),
    )
    openai_base_url: str | None = Field(
        None,
        validation_alias=AliasChoices("OPENAI_BASE_URL"),
        description="兼容 Azure OpenAI 等代理",
    )

    host: str = Field("0.0.0.0", validation_alias=AliasChoices("HOST"))
    port: int = Field(8765, validation_alias=AliasChoices("PORT"))

    webhook_path: str = Field(
        "/webhook/firefly",
        validation_alias=AliasChoices("WEBHOOK_PATH"),
    )
    webhook_secret: str = Field(
        ...,
        validation_alias=AliasChoices("WEBHOOK_SECRET"),
        description="与 Firefly Webhook 配置中的 secret 一致，用于验签",
    )

    sqlite_path: str = Field(
        "./data/processed.sqlite",
        validation_alias=AliasChoices("SQLITE_PATH"),
    )

    skip_if_category_set: bool = Field(
        True,
        validation_alias=AliasChoices("SKIP_IF_CATEGORY_SET"),
        description="若各分录已有分类则跳过（省钱）",
    )

    @property
    def api_root(self) -> str:
        base = self.firefly_base_url.rstrip("/")
        return f"{base}/api/v1"


def get_settings() -> Settings:
    return Settings()
