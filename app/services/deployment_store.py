import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

from services.deployment import DeploymentService
from services.deployment_db import deployment_db


@dataclass
class DeploymentJob:
    deployment_id: str
    service: DeploymentService
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class DeploymentStore:
    """Гибридное хранилище: активные деплои в памяти, всё остальное в SQLite.

    Активные (выполняющиеся) деплои хранятся в словаре в памяти для быстрого
    доступа из SSE-потока. Завершённые деплои сохраняются в SQLite и могут
    быть восстановлены через get() даже после перезапуска сервера.
    """

    def __init__(self):
        self._jobs: Dict[str, DeploymentJob] = {}
        self._lock = threading.Lock()

    def create(self) -> DeploymentJob:
        deployment_id = uuid.uuid4().hex[:12]
        job = DeploymentJob(
            deployment_id=deployment_id,
            service=DeploymentService(deployment_id),
        )
        with self._lock:
            self._jobs[deployment_id] = job

        # Персистируем в SQLite (чтобы после перезапуска был виден в истории)
        deployment_db.create_deployment(deployment_id)

        return job

    def get(self, deployment_id: str) -> Optional[DeploymentJob]:
        """Вначала ищем в памяти, затем в SQLite."""
        with self._lock:
            job = self._jobs.get(deployment_id)
            if job is not None:
                return job

        # Не в памяти — пробуем восстановить из SQLite
        row = deployment_db.get_deployment(deployment_id)
        if row is None:
            return None

        service = DeploymentService(deployment_id)
        service.status = row["status"]
        if row["result_json"]:
            import json
            service.result = json.loads(row["result_json"])
        if row["servers_json"]:
            import json
            service.servers = json.loads(row["servers_json"])

        job = DeploymentJob(
            deployment_id=deployment_id,
            service=service,
            created_at=row["created_at"],
        )
        with self._lock:
            self._jobs[deployment_id] = job
        return job

    def remove(self, deployment_id: str) -> None:
        """Удаляем только из памяти. Запись в SQLite остаётся для истории."""
        with self._lock:
            self._jobs.pop(deployment_id, None)

    def save_active_result(
        self,
        deployment_id: str,
        status: str,
        result: Optional[Dict[str, Any]] = None,
        servers: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Сохранить результат активного деплоя в SQLite."""
        deployment_db.save_result(deployment_id, status, result, servers)

    def save_active_form_data(
        self, deployment_id: str, form_data: Dict[str, Any]
    ) -> None:
        deployment_db.save_form_data(deployment_id, form_data)

    def add_log(
        self,
        deployment_id: str,
        level: str,
        message: str,
        source: str = "deployment",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        deployment_db.add_log(deployment_id, level, message, source, details)

    def get_logs(self, deployment_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        return deployment_db.get_logs(deployment_id, limit)

    def list_deployments(
        self, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return deployment_db.list_deployments(limit, offset)

    def count_deployments(self) -> int:
        return deployment_db.count_deployments()


deployment_store = DeploymentStore()
