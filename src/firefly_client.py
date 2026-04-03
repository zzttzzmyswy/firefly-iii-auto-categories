from __future__ import annotations

from typing import Any

import httpx

JSON_HEADERS = {
    "Accept": "application/vnd.api+json",
    "Content-Type": "application/json",
}


class FireflyClient:
    def __init__(self, api_root: str, token: str) -> None:
        self._api_root = api_root.rstrip("/")
        self._headers = {
            **JSON_HEADERS,
            "Authorization": f"Bearer {token}",
        }

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self._api_root, headers=self._headers, timeout=60.0)

    async def list_all_categories(self) -> list[dict[str, Any]]:
        """返回 [{id, name}, ...]（分页拉取）。"""
        out: list[dict[str, Any]] = []
        page = 1
        async with self._client() as c:
            while True:
                r = await c.get("/categories", params={"page": page, "limit": 100})
                r.raise_for_status()
                body = r.json()
                for row in body.get("data") or []:
                    cid = row.get("id")
                    attrs = row.get("attributes") or {}
                    name = attrs.get("name") or ""
                    if cid is not None:
                        out.append({"id": str(cid), "name": name})
                meta = body.get("meta") or {}
                pagination = meta.get("pagination") or {}
                total_pages = int(pagination.get("total_pages") or 1)
                if page >= total_pages:
                    break
                page += 1
        return out

    async def get_transaction_group(self, group_id: str) -> dict[str, Any]:
        async with self._client() as c:
            r = await c.get(f"/transactions/{group_id}")
            r.raise_for_status()
            return r.json()

    async def update_transaction_category(
        self,
        group_id: str,
        category_id: int,
        *,
        apply_rules: bool = False,
        fire_webhooks: bool = False,
    ) -> None:
        """
        读取当前交易组，为每条 journal 设置 category_id 后 PUT。
        若最小负载失败，则回退为携带 GET 返回的整行 journal 字段。
        """
        body = await self.get_transaction_group(group_id)
        data = body.get("data") or {}
        attrs = data.get("attributes") or {}
        journals = list(attrs.get("transactions") or [])
        if not journals:
            return

        minimal: list[dict[str, Any]] = []
        for j in journals:
            jid = j.get("transaction_journal_id")
            if jid is None:
                continue
            minimal.append({"transaction_journal_id": int(jid), "category_id": int(category_id)})

        payload_min: dict[str, Any] = {
            "apply_rules": apply_rules,
            "fire_webhooks": fire_webhooks,
            "transactions": minimal,
        }
        if attrs.get("group_title") is not None:
            payload_min["group_title"] = attrs["group_title"]

        async with self._client() as c:
            r = await c.put(f"/transactions/{group_id}", json=payload_min)
            if r.status_code < 400:
                return
            if r.status_code == 422 or r.status_code == 400:
                full_lines: list[dict[str, Any]] = []
                for j in journals:
                    if j.get("transaction_journal_id") is None:
                        continue
                    line = dict(j)
                    line["category_id"] = int(category_id)
                    full_lines.append(line)
                payload_full: dict[str, Any] = {
                    "apply_rules": apply_rules,
                    "fire_webhooks": fire_webhooks,
                    "transactions": full_lines,
                }
                if attrs.get("group_title") is not None:
                    payload_full["group_title"] = attrs["group_title"]
                r2 = await c.put(f"/transactions/{group_id}", json=payload_full)
                r2.raise_for_status()
                return
            r.raise_for_status()


def extract_group_attributes(tx_json: dict[str, Any]) -> dict[str, Any]:
    data = tx_json.get("data") or {}
    return dict(data.get("attributes") or {})


def journals_have_category(attrs: dict[str, Any]) -> bool:
    for j in attrs.get("transactions") or []:
        if j.get("category_id") not in (None, "", 0, "0"):
            return True
    return False


def build_summary_for_llm(attrs: dict[str, Any]) -> str:
    lines: list[str] = []
    title = attrs.get("group_title")
    if title:
        lines.append(f"group_title: {title}")
    for i, j in enumerate(attrs.get("transactions") or [], start=1):
        lines.append(
            f"split[{i}] type={j.get('type')} amount={j.get('amount')} "
            f"desc={j.get('description')} notes={j.get('notes')}"
        )
    return "\n".join(lines)
