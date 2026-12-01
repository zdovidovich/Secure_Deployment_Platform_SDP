"""Тесты постоянного хранения деплоев в SQLite (services/deployment_db.py)."""

import json
import os
import tempfile

import pytest

from services.deployment_db import DeploymentDB


@pytest.fixture
def db(tmp_path):
    """Создаёт временную базу SQLite для каждого теста."""
    db_path = tmp_path / "test_sdp.db"
    return DeploymentDB(db_path)


class TestDeploymentDBCreateAndGet:
    def test_create_and_get_deployment(self, db):
        db.create_deployment("dep1", {"image_source": "tar", "ansible_host": ["1.2.3.4"]})
        row = db.get_deployment("dep1")
        assert row is not None
        assert row["id"] == "dep1"
        assert row["status"] == "pending"
        assert row["created_at"] == row["updated_at"]
        form_data = json.loads(row["form_data_json"])
        assert form_data["image_source"] == "tar"

    def test_get_missing_returns_none(self, db):
        assert db.get_deployment("nonexistent") is None

    def test_list_deployments_ordered_by_created_at(self, db):
        db.create_deployment("dep1")
        db.create_deployment("dep2")
        db.create_deployment("dep3")
        rows = db.list_deployments()
        assert len(rows) == 3
        assert rows[0]["id"] == "dep3"  # самый последний первым
        assert rows[1]["id"] == "dep2"
        assert rows[2]["id"] == "dep1"

    def test_count_deployments(self, db):
        assert db.count_deployments() == 0
        db.create_deployment("dep1")
        assert db.count_deployments() == 1
        db.create_deployment("dep2")
        assert db.count_deployments() == 2


class TestDeploymentDBUpdateStatusAndResult:
    def test_update_status(self, db):
        db.create_deployment("dep1")
        db.update_status("dep1", "running")
        row = db.get_deployment("dep1")
        assert row["status"] == "running"
        assert row["updated_at"] > row["created_at"]

    def test_save_result(self, db):
        db.create_deployment("dep1")
        db.save_result(
            "dep1",
            "success",
            result={"success": True, "message": "OK"},
            servers=[{"host": "1.2.3.4", "status": "success"}],
        )
        row = db.get_deployment("dep1")
        assert row["status"] == "success"
        result = json.loads(row["result_json"])
        assert result["success"] is True
        servers = json.loads(row["servers_json"])
        assert len(servers) == 1
        assert servers[0]["host"] == "1.2.3.4"


class TestDeploymentDBLogs:
    def test_add_and_get_logs(self, db):
        db.create_deployment("dep1")
        db.add_log("dep1", "info", "Начало деплоя", source="deployment")
        db.add_log("dep1", "error", "Ошибка подключения", source="ansible", details={"host": "1.2.3.4"})
        logs = db.get_logs("dep1")
        assert len(logs) == 2
        assert logs[0]["level"] == "info"
        assert logs[0]["message"] == "Начало деплоя"
        assert logs[1]["level"] == "error"
        assert logs[1]["source"] == "ansible"
        details = json.loads(logs[1]["details_json"])
        assert details["host"] == "1.2.3.4"

    def test_get_logs_missing_deployment(self, db):
        assert db.get_logs("nonexistent") == []


class TestDeploymentDBSoftDelete:
    def test_soft_delete_makes_deployment_invisible(self, db):
        db.create_deployment("dep1")
        assert db.get_deployment("dep1") is not None
        assert db.count_deployments() == 1

        db.soft_delete("dep1")
        assert db.get_deployment("dep1") is None
        assert db.count_deployments() == 0

    def test_soft_delete_missing_is_noop(self, db):
        # Не должно вызывать исключение
        db.soft_delete("nonexistent")
        assert db.count_deployments() == 0