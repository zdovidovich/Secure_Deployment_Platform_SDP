"""
Аудит-логирование деплоев SDP.

Пишет логи в /var/log/sdp (или путь из переменной SDP_AUDIT_LOG_DIR).
По умолчанию создаёт отдельный файл на каждый деплой:
    /var/log/sdp/deployments/<deployment_id>.log
Также ведёт общий лог приложения с ротацией по полночи:
    /var/log/sdp/sdp.log
"""

import logging
import os
from logging.handlers import TimedRotatingFileHandler
from typing import Optional

AUDIT_LOG_DIR = os.getenv("SDP_AUDIT_LOG_DIR", "/var/log/sdp")
DEPLOY_LOG_DIR = os.path.join(AUDIT_LOG_DIR, "deployments")
APP_LOG_FILE = os.path.join(AUDIT_LOG_DIR, "sdp.log")

# Поля, которые НЕ нужно записывать в аудит-лог (секреты и бинарные файлы)
SENSITIVE_FIELDS = {
    "ssh_key",
    "docker_image",
    "dockerfile",
    "app_deploy_registry_credential",
    "app_deploy_registry_username",
}


def ensure_dirs() -> None:
    """Создаёт директории для логов, если их нет."""
    os.makedirs(DEPLOY_LOG_DIR, exist_ok=True)
    os.makedirs(AUDIT_LOG_DIR, exist_ok=True)


def _safe_params(form_data: dict) -> dict:
    """Возвращает копию параметров формы без чувствительных полей."""
    safe: dict = {}
    for key, value in form_data.items():
        if key in SENSITIVE_FIELDS:
            safe[key] = "***REDACTED***"
        elif isinstance(value, list):
            safe[key] = [
                "***REDACTED***" if any(
                    s in str(v).lower() for s in ("credential", "password", "token", "key")
                )
                else v
                for v in value
            ]
        else:
            safe[key] = value
    return safe


def get_deploy_logger(deployment_id: str) -> logging.Logger:
    """Возвращает логгер для конкретного деплоя (отдельный файл на деплой)."""
    ensure_dirs()
    logger = logging.getLogger(f"sdp.deploy.{deployment_id}")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        log_file = os.path.join(DEPLOY_LOG_DIR, f"{deployment_id}.log")
        handler = logging.FileHandler(log_file, encoding="utf-8")
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def get_app_logger() -> logging.Logger:
    """Возвращает общий логгер приложения с ротацией по полночи."""
    ensure_dirs()
    logger = logging.getLogger("sdp.app")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = TimedRotatingFileHandler(
            APP_LOG_FILE,
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8",
        )
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def log_deploy_started(
    deployment_id: str,
    ip_address: Optional[str],
    user_agent: Optional[str],
    params: dict,
) -> None:
    """Записывает начало деплоя в аудит-лог."""
    logger = get_deploy_logger(deployment_id)
    app_logger = get_app_logger()
    safe = _safe_params(params)

    logger.info("DEPLOY_STARTED ip=%s user_agent=%s params=%s", ip_address, user_agent, safe)
    app_logger.info(
        "DEPLOY_STARTED id=%s ip=%s user_agent=%s", deployment_id, ip_address, user_agent
    )


def log_deploy_finished(
    deployment_id: str,
    status: str,
    error: Optional[str] = None,
) -> None:
    """Записывает завершение деплоя в аудит-лог."""
    logger = get_deploy_logger(deployment_id)
    app_logger = get_app_logger()

    if error:
        logger.info("DEPLOY_FINISHED status=%s error=%s", status, error)
        app_logger.info(
            "DEPLOY_FINISHED id=%s status=%s error=%s",
            deployment_id, status, error,
        )
    else:
        logger.info("DEPLOY_FINISHED status=%s", status)
        app_logger.info("DEPLOY_FINISHED id=%s status=%s", deployment_id, status)