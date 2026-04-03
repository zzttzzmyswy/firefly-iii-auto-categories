from __future__ import annotations

import json
import re
from typing import Any

from openai import AsyncOpenAI


def _parse_category_id(raw: str) -> int | None:
    raw = raw.strip()
    try:
        m = re.search(r"\"category_id\"\s*:\s*\"?(\d+)\"?", raw)
        if m:
            return int(m.group(1))
        obj = json.loads(raw)
        if isinstance(obj, dict) and "category_id" in obj:
            return int(str(obj["category_id"]))
    except (json.JSONDecodeError, ValueError, TypeError):
        pass
    return None


class CategoryClassifier:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str | None,
    ) -> None:
        self._model = model
        kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = AsyncOpenAI(**kwargs)

    async def classify(
        self,
        *,
        categories: list[dict[str, str]],
        transaction_summary: str,
    ) -> tuple[int, str]:
        """
        仅根据交易文字摘要分类。返回 (category_id, 简短理由)。
        """
        cat_lines = "\n".join(f"- id={c['id']} name={c['name']}" for c in categories)
        system = (
            "你是个人记账分类助手。根据交易文字摘要，"
            "从给定分类列表中选出唯一最合适的一项。"
            "你必须只输出一行 JSON 对象，不要 Markdown，不要其它文字。"
            '格式严格为: {"category_id": <整数>, "reason": "<一句中文理由>"}'
        )
        user_text = (
            f"可选分类（只能从中选择 category_id）：\n{cat_lines}\n\n"
            f"交易信息：\n{transaction_summary}\n"
        )

        resp = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_text},
            ],
            response_format={"type": "json_object"},
        )
        text = (resp.choices[0].message.content or "").strip()
        cid = _parse_category_id(text)
        if cid is None:
            raise ValueError(f"无法解析模型输出: {text!r}")
        valid = {int(c["id"]) for c in categories}
        if cid not in valid:
            raise ValueError(f"模型给出的 category_id={cid} 不在候选列表中")
        reason = ""
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                reason = str(obj.get("reason") or "")
        except json.JSONDecodeError:
            pass
        return cid, reason
