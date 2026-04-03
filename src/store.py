from __future__ import annotations

import sqlite3
import time
from pathlib import Path


class ProcessedStore:
    """记录已处理的交易组 ID，用于 Webhook 与轮询去重。"""

    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS processed (id TEXT PRIMARY KEY, ts INTEGER NOT NULL)"
        )
        self._conn.commit()

    def is_processed(self, group_id: str) -> bool:
        cur = self._conn.execute("SELECT 1 FROM processed WHERE id = ?", (group_id,))
        return cur.fetchone() is not None

    def mark_processed(self, group_id: str) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO processed (id, ts) VALUES (?, ?)",
            (group_id, int(time.time())),
        )
        self._conn.commit()
