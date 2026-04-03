from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .classifier import CategoryClassifier
from .config import get_settings
from .firefly_client import FireflyClient
from .processor import TransactionProcessor
from .store import ProcessedStore
from .webhook import create_webhook_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    store = ProcessedStore(settings.sqlite_path)
    firefly = FireflyClient(settings.api_root, settings.firefly_token)
    categories: list[dict[str, str]] = []
    classifier = CategoryClassifier(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        base_url=settings.openai_base_url,
    )
    processor = TransactionProcessor(
        settings,
        firefly,
        store,
        classifier,
        categories,
    )
    await processor.refresh_categories()
    log.info("loaded %d categories", len(categories))

    async def handle_group(gid: str, source: str) -> None:
        await processor.process_group(gid, source=source)

    app.state.processor = processor
    app.state.handle_group = handle_group
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Firefly III Auto Categories", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/admin/refresh-categories")
    async def refresh_categories() -> dict[str, int]:
        proc: TransactionProcessor = app.state.processor
        await proc.refresh_categories()
        return {"count": proc.categories_count}

    async def on_webhook_group(gid: str, source: str) -> None:
        handle = app.state.handle_group
        await handle(gid, source)

    app.include_router(create_webhook_router(settings, on_webhook_group))
    return app


app = create_app()
