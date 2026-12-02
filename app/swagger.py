"""
OpenAPI-спецификация и Swagger UI для SDP API.
Реализовано без сторонних библиотек (flasgger несовместим с Flask 3.x),
через встроенные возможности Flask + Swagger UI из CDN.
"""

import json
from flask import Blueprint, jsonify, render_template_string

swagger_bp = Blueprint("swagger", __name__, url_prefix="")

# ---------------------------------------------------------------------------
# OpenAPI 3.0 спецификация
# ---------------------------------------------------------------------------

OPENAPI_SPEC = {
    "openapi": "3.0.1",
    "info": {
        "title": "SDP API",
        "description": "Secure Deployment Platform API",
        "version": "1.0.0",
        "contact": {"name": "SDP Team"},
    },
    "servers": [
        {"url": "/", "description": "Текущий сервер"}
    ],
    "paths": {
        "/health": {
            "get": {
                "tags": ["System"],
                "summary": "Проверка работоспособности API",
                "responses": {
                    "200": {
                        "description": "Сервис доступен",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "status": {"type": "string", "example": "ok"}
                                    },
                                },
                            }
                        },
                    }
                },
            }
        },
        "/deployments": {
            "post": {
                "tags": ["Deployments"],
                "summary": "Запуск нового деплоя",
                "security": [{"ApiKey": []}],
                "requestBody": {
                    "required": True,
                    "content": {
                        "multipart/form-data": {
                            "schema": {
                                "type": "object",
                                "required": ["image_source", "ssh_key", "ansible_host", "ansible_user", "app_deploy_image_name", "app_deploy_container_name", "app_host_port", "app_container_port"],
                                "properties": {
                                    "image_source": {"type": "string", "enum": ["tar", "registry"], "description": "Способ подачи образа: tar или registry"},
                                    "ssh_key": {"type": "string", "format": "binary", "description": "Приватный SSH-ключ для подключения к целевым серверам"},
                                    "docker_image": {"type": "string", "format": "binary", "description": "TAR-архив с образом Docker (обязателен, если image_source=tar)"},
                                    "dockerfile": {"type": "string", "format": "binary", "description": "Dockerfile для Hadolint-анализа (опционально)"},
                                    "ansible_host": {"type": "array", "items": {"type": "string"}, "description": "IP-адреса целевых серверов (можно несколько)"},
                                    "ansible_port": {"type": "array", "items": {"type": "string"}, "description": "SSH-порты целевых серверов (по умолчанию 22)"},
                                    "ansible_user": {"type": "array", "items": {"type": "string"}, "description": "Имена пользователей для SSH-подключения"},
                                    "app_deploy_image_name": {"type": "string", "description": "Имя образа Docker (например, myapp:latest)"},
                                    "app_deploy_container_name": {"type": "string", "description": "Имя контейнера"},
                                    "app_host_port": {"type": "string", "description": "Порт хоста"},
                                    "app_container_port": {"type": "string", "description": "Порт контейнера"},
                                    "enable_trivy": {"type": "string", "description": "Включить сканирование уязвимостей Trivy (on/true/1)"},
                                    "trivy_fail_on": {"type": "string", "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW", "NONE"], "description": "Порог блокировки деплоя при уязвимостях"},
                                    "enable_fail2ban_for_ssh": {"type": "string", "description": "Включить fail2ban для SSH"},
                                    "ssh_hardening_disable_pass": {"type": "string", "description": "Запретить парольную аутентификацию SSH"},
                                    "ssh_hardening_port": {"type": "string", "description": "Порт SSH после hardening"},
                                    "enable_selinux": {"type": "string", "description": "Включить SELinux (enforcing) на целевых серверах"},
                                    "app_deploy_ro_fs": {"type": "string", "description": "Запуск контейнера с read-only filesystem"},
                                    "app_deploy_envs": {"type": "string", "description": "Переменные окружения для контейнера (KEY=value, по одной на строку)"},
                                    "app_deploy_volumes": {"type": "string", "description": "Монтируемые volumes (host:container, по одной на строку)"},
                                    "telegram_chat_id": {"type": "string", "description": "ID чата Telegram для уведомлений"},
                                },
                            }
                        },
                    },
                },
                "responses": {
                    "202": {
                        "description": "Деплой принят в обработку",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "deployment_id": {"type": "string", "example": "a1b2c3d4e5f6"},
                                        "status": {"type": "string", "example": "pending"},
                                        "created_at": {"type": "string", "example": "2024-01-01T00:00:00+00:00"},
                                        "status_url": {"type": "string", "example": "/api/v1/deployments/a1b2c3d4e5f6"},
                                        "events_url": {"type": "string", "example": "/api/v1/deployments/a1b2c3d4e5f6/events"},
                                        "web_url": {"type": "string", "example": "/deploy/status/a1b2c3d4e5f6"},
                                    },
                                },
                            }
                        },
                    },
                    "400": {"description": "Ошибка валидации входных данных"},
                    "401": {"description": "Неверный или отсутствующий API-ключ"},
                },
            }
        },
        "/deployments/{deployment_id}": {
            "get": {
                "tags": ["Deployments"],
                "summary": "Получить статус деплоя по ID",
                "security": [{"ApiKey": []}],
                "parameters": [
                    {
                        "in": "path",
                        "name": "deployment_id",
                        "required": True,
                        "schema": {"type": "string"},
                        "description": "ID деплоя",
                    },
                    {
                        "in": "header",
                        "name": "X-API-Key",
                        "required": False,
                        "schema": {"type": "string"},
                        "description": "API-токен",
                    },
                ],
                "responses": {
                    "200": {
                        "description": "Информация о деплое",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "deployment_id": {"type": "string"},
                                        "created_at": {"type": "string"},
                                        "status": {"type": "string", "example": "success"},
                                        "servers": {"type": "array", "items": {"type": "object"}},
                                        "result": {"type": "object"},
                                    },
                                },
                            }
                        },
                    },
                    "404": {"description": "Деплой не найден"},
                    "401": {"description": "Неверный или отсутствующий API-ключ"},
                },
            }
        },
        "/deployments/{deployment_id}/events": {
            "get": {
                "tags": ["Deployments"],
                "summary": "SSE-поток событий деплоя в реальном времени",
                "security": [{"ApiKey": []}],
                "parameters": [
                    {
                        "in": "path",
                        "name": "deployment_id",
                        "required": True,
                        "schema": {"type": "string"},
                        "description": "ID деплоя",
                    },
                    {
                        "in": "header",
                        "name": "X-API-Key",
                        "required": False,
                        "schema": {"type": "string"},
                        "description": "API-токен",
                    },
                ],
                "responses": {
                    "200": {
                        "description": "Поток событий (text/event-stream)",
                        "content": {
                            "text/event-stream": {}
                        },
                    },
                    "404": {"description": "Деплой не найден"},
                    "401": {"description": "Неверный или отсутствующий API-ключ"},
                },
            }
        },
    },
    "components": {
        "securitySchemes": {
            "ApiKey": {
                "type": "apiKey",
                "name": "X-API-Key",
                "in": "header",
                "description": "API-токен для доступа к эндпоинтам /api/v1/*",
            }
        }
    },
    "security": [{"ApiKey": []}],
}


# ---------------------------------------------------------------------------
# Эндпоинты
# ---------------------------------------------------------------------------

@swagger_bp.route("/openapi.json", methods=["GET"])
def openapi_spec():
    """Отдаёт OpenAPI 3.0 спецификацию в формате JSON."""
    return jsonify(OPENAPI_SPEC)


# HTML-шаблон для Swagger UI через CDN (не требует локальных статических файлов)
SWAGGER_UI_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8"/>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>SDP API — Swagger UI</title>
    <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5.9.0/swagger-ui.css" />
</head>
<body>
<div id="swagger-ui"></div>
<script src="https://unpkg.com/swagger-ui-dist@5.9.0/swagger-ui-bundle.js" crossorigin></script>
<script src="https://unpkg.com/swagger-ui-dist@5.9.0/swagger-ui-standalone-preset.js" crossorigin></script>
<script>
window.onload = function() {
    const ui = SwaggerUIBundle({
        url: "/openapi.json",
        dom_id: "#swagger-ui",
        presets: [
            SwaggerUIBundle.presets.apis,
            SwaggerUIStandalonePreset,
        ],
        layout: "StandaloneLayout",
        docExpansion: "list",
        defaultModelsExpandDepth: 2,
        defaultModelExpandDepth: 2,
        tryItOutEnabled: true,
        requestInterceptor: (req) => {
            const token = localStorage.getItem('sdp_api_key');
            if (token) {
                req.headers['X-API-Key'] = token;
            }
            return req;
        },
    });
    window.ui = ui;
};
</script>
</body>
</html>
"""


@swagger_bp.route("/docs/", methods=["GET"])
def swagger_ui():
    """Swagger UI страница через CDN."""
    return render_template_string(SWAGGER_UI_HTML)