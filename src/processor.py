from __future__ import annotations

import asyncio
import logging

from .classifier import CategoryClassifier
from .config import Settings
from .firefly_client import (
    FireflyClient,
    build_summary_for_llm,
    extract_group_attributes,
    journals_have_category,
)
from .store import ProcessedStore

log = logging.getLogger(__name__)

_locks: dict[str, asyncio.Lock] = {}


def _lock_for(group_id: str) -> asyncio.Lock:
    if group_id not in _locks:
        _locks[group_id] = asyncio.Lock()
    return _locks[group_id]


class TransactionProcessor:
    def __init__(
        self,
        settings: Settings,
        firefly: FireflyClient,
        store: ProcessedStore,
        classifier: CategoryClassifier,
        categories_cache: list[dict[str, str]],
    ) -> None:
        self._settings = settings
        self._firefly = firefly
        self._store = store
        self._classifier = classifier
        self._categories = categories_cache

    @property
    def categories_count(self) -> int:
        return len(self._categories)

    async def refresh_categories(self) -> None:
        self._categories.clear()
        self._categories.extend(await self._firefly.list_all_categories())

    async def process_group(self, group_id: str, *, source: str) -> None:
        async with _lock_for(group_id):
            if self._store.is_processed(group_id):
                log.debug("skip %s: already processed (%s)", group_id, source)
                return

            tx = await self._firefly.get_transaction_group(group_id)
            attrs = extract_group_attributes(tx)

            if self._settings.skip_if_category_set and journals_have_category(attrs):
                log.info("skip %s: already has category (%s)", group_id, source)
                self._store.mark_processed(group_id)
                return

            summary = build_summary_for_llm(attrs)

            if not self._categories:
                await self.refresh_categories()

            cat_id, reason = await self._classifier.classify(
                categories=list(self._categories),
                transaction_summary=summary,
            )
            log.info(
                "classified group=%s source=%s -> category_id=%s (%s)",
                group_id,
                source,
                cat_id,
                reason,
            )

            await self._firefly.update_transaction_category(
                group_id,
                cat_id,
                apply_rules=False,
                fire_webhooks=False,
            )
            self._store.mark_processed(group_id)
