import os

from flask import Blueprint, redirect, render_template, request, session, url_for

from libs.rate_limit import limiter
from services.deployment_store import deployment_store

web_bp = Blueprint("deploy", __name__, url_prefix="/deploy")


def _auth_required(view_func):
    """Декоратор: если задан SDP_API_KEY, требует авторизованную сессию."""

    def wrapper(*args, **kwargs):
        if os.getenv("SDP_API_KEY") and not session.get("authenticated"):
            return redirect(url_for("deploy.login", next=request.path))
        return view_func(*args, **kwargs)

    wrapper.__name__ = view_func.__name__
    return wrapper


@web_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    if request.method == "POST":
        token = request.form.get("api_token", "").strip()
        if os.getenv("SDP_API_KEY") and token == os.getenv("SDP_API_KEY"):
            session["authenticated"] = True
            next_url = request.form.get("next") or request.args.get("next")
            return redirect(next_url or url_for("deploy.index"))
        return render_template("login.html", error="Неверный токен"), 401

    if not os.getenv("SDP_API_KEY"):
        return redirect(url_for("deploy.index"))
    if session.get("authenticated"):
        return redirect(url_for("deploy.index"))
    return render_template("login.html", next=request.args.get("next"))


@web_bp.route("/logout")
def logout():
    session.pop("authenticated", None)
    return redirect(url_for("deploy.login"))


@web_bp.route("/", methods=["GET"])
@_auth_required
def index():
    return render_template("index.html")


@web_bp.route("/status/<deployment_id>", methods=["GET"])
@_auth_required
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
