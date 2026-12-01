"""Постоянное хранение деплоев в SQLite.

Хранит:
- метаданные деплоя (статус, время создания, конфигурация формы, серверы, результат)
- лог-события деплоя (уровень, сообщение, источник, детали)
"""

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "sdp.db"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DeploymentDB:
    """Обёртка над SQLite для постоянного хранения деплоев."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS deployments (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    result_json TEXT,
                    servers_json TEXT,
                    form_data_json TEXT,
                    deleted_at TEXT
                );

                CREATE TABLE IF NOT EXISTS deployment_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    deployment_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    source TEXT NOT NULL,
                    details_json TEXT,
                    FOREIGN KEY (deployment_id) REFERENCES deployments(id)
                );

                CREATE INDEX IF NOT EXISTS idx_deployment_logs_deployment_id
                    ON deployment_logs(deployment_id, id);
                CREATE INDEX IF NOT EXISTS idx_deployments_status
                    ON deployments(status);
                CREATE INDEX IF NOT EXISTS idx_deployments_created_at
                    ON deployments(created_at DESC);
            """)

    def create_deployment(
        self,
        deployment_id: str,
        form_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = _now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO deployments (id, status, created_at, updated_at, form_data_json) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        deployment_id,
                        "pending",
                        now,
                        now,
                        json.dumps(form_data or {}, ensure_ascii=False),
                    ),
                )

    def get_deployment(self, deployment_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM deployments WHERE id = ? AND deleted_at IS NULL",
                (deployment_id,),
            ).fetchone()
            if not row:
                return None
            return dict(row)

    def list_deployments(
        self, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, status, created_at, updated_at, result_json, servers_json, form_data_json "
                "FROM deployments WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    def soft_delete(self, deployment_id: str) -> None:
        """Помечает запись как удалённую (soft delete)."""
        now = _now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE deployments SET deleted_at = ? WHERE id = ?",
                    (now, deployment_id),
                )

    def count_deployments(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM deployments WHERE deleted_at IS NULL"
            ).fetchone()
            return row[0] if row else 0

    def update_status(self, deployment_id: str, status: str) -> None:
        now = _now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE deployments SET status = ?, updated_at = ? WHERE id = ?",
                    (status, now, deployment_id),
                )

    def save_result(
        self,
        deployment_id: str,
        status: str,
        result: Optional[Dict[str, Any]] = None,
        servers: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        now = _now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE deployments SET status = ?, updated_at = ?, result_json = ?, servers_json = ? "
                    "WHERE id = ?",
                    (
                        status,
                        now,
                        json.dumps(result or {}, ensure_ascii=False),
                        json.dumps(servers or [], ensure_ascii=False),
                        deployment_id,
                    ),
                )

    def save_form_data(self, deployment_id: str, form_data: Dict[str, Any]) -> None:
        now = _now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE deployments SET form_data_json = ?, updated_at = ? WHERE id = ?",
                    (
                        json.dumps(form_data, ensure_ascii=False),
                        now,
                        deployment_id,
                    ),
                )

    def add_log(
        self,
        deployment_id: str,
        level: str,
        message: str,
        source: str = "deployment",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO deployment_logs "
                    "(deployment_id, timestamp, level, message, source, details_json) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        deployment_id,
                        _now_iso(),
                        level,
                        message,
                        source,
                        json.dumps(details or {}, ensure_ascii=False),
                    ),
                )

    def get_logs(
        self, deployment_id: str, limit: int = 1000
    ) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, deployment_id, timestamp, level, message, source, details_json "
                "FROM deployment_logs WHERE deployment_id = ? ORDER BY id ASC LIMIT ?",
                (deployment_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]


deployment_db = DeploymentDB()
