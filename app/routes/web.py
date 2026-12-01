from flask import Blueprint, redirect, render_template, jsonify

from services.deployment_db import deployment_db
from services.deployment_store import deployment_store

web_bp = Blueprint("deploy", __name__, url_prefix="/deploy")


@web_bp.route("/", methods=["GET"])
def index():
    recent = deployment_store.list_deployments(limit=10)
    return render_template("index.html", recent_deployments=recent)


@web_bp.route("/history", methods=["GET"])
def history():
    """Список всех деплоев."""
    deployments = deployment_store.list_deployments(limit=200)
    return render_template("history.html", deployments=deployments)


@web_bp.route("/deployment/<deployment_id>", methods=["GET"])
def deployment_detail(deployment_id: str):
    """Детальная страница одного деплоя с логами и результатом."""
    job = deployment_store.get(deployment_id)
    if not job:
        return render_template("deploy_not_found.html", session_id=deployment_id), 404

    logs = deployment_store.get_logs(deployment_id)

    import json

    form_data = {}
    result = {}
    servers = []
    if job.service.result:
        result = job.service.result if isinstance(job.service.result, dict) else {}
    servers = job.service.servers if job.service.servers else []

    row = deployment_db.get_deployment(deployment_id)
    if row and row.get("form_data_json"):
        try:
            form_data = json.loads(row["form_data_json"])
        except (json.JSONDecodeError, TypeError):
            form_data = {}

    return render_template(
        "deployment_detail.html",
        deployment_id=deployment_id,
        status=job.service.status,
        created_at=job.created_at,
        form_data=form_data,
        result=result,
        servers=servers,
        logs=logs,
    )


@web_bp.route("/api/deployment/<deployment_id>", methods=["GET"])
def deployment_api(deployment_id: str):
    """JSON-данные деплоя для заполнения формы на главной странице (без API-ключа)."""
    row = deployment_db.get_deployment(deployment_id)
    if not row:
        return jsonify({"error": "Deployment not found"}), 404

    import json

    form_data = {}
    if row.get("form_data_json"):
        try:
            form_data = json.loads(row["form_data_json"])
        except (json.JSONDecodeError, TypeError):
            form_data = {}

    servers = []
    if row.get("servers_json"):
        try:
            servers = json.loads(row["servers_json"])
        except (json.JSONDecodeError, TypeError):
            servers = []

    return jsonify({
        "deployment_id": deployment_id,
        "status": row["status"],
        "created_at": row["created_at"],
        "form_data": form_data,
        "servers": servers,
    })


@web_bp.route("/status/<deployment_id>", methods=["GET"])
def status(deployment_id: str):
    job = deployment_store.get(deployment_id)
    if not job:
        return render_template("deploy_not_found.html", session_id=deployment_id), 404

    return render_template(
        "deploy_status.html",
        session_id=deployment_id,
        status=job.service.status,
    )


@web_bp.route("/api/status/<deployment_id>", methods=["GET"])
def legacy_status(deployment_id: str):
    return redirect(f"/api/v1/deployments/{deployment_id}", code=307)


@web_bp.route("/stream/<deployment_id>", methods=["GET"])
def legacy_stream(deployment_id: str):
    """Старый адрес SSE-потока — редирект на каноничный API-эндпоинт."""
    return redirect(f"/api/v1/deployments/{deployment_id}/events", code=307)
