import json
import os
import shutil
import threading
import time

from flask import Blueprint, Response, jsonify, request, session

from libs.rate_limit import limiter
from libs.temp_files import save_temp_file
from services.deployment_store import deployment_store
from sse.broadcaster import SSEBroadcaster

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _check_api_key():
    """
    Разрешает доступ, если SDP_API_KEY не задан (режим без авторизации),
    либо запрос пришёл с валидным заголовком X-API-Key (программный доступ),
    либо с авторизованной веб-сессией (cookie — браузер уже вошёл через /deploy/login).
    """
    configured_api_key = os.getenv("SDP_API_KEY")
    if not configured_api_key:
        return None

    request_api_key = request.headers.get("X-API-Key")
    if request_api_key == configured_api_key:
        return None

    if session.get("authenticated"):
        return None

    return jsonify({"error": "Unauthorized"}), 401


def _build_file_paths():
    image_source = (request.form.get("image_source") or "tar").strip()

    file_paths = {
        "ssh_key": save_temp_file(request.files.get("ssh_key"), "ssh_key_"),
        "docker_image": None,
    }

    # tar-архив требуется только в режиме загрузки файла
    if image_source == "tar":
        file_paths["docker_image"] = save_temp_file(
            request.files.get("docker_image"), "docker_image_"
        )

    if request.files.get("dockerfile") and request.files["dockerfile"].filename:
        file_paths["dockerfile"] = save_temp_file(
            request.files["dockerfile"], "dockerfile_"
        )

    return file_paths


def _get_form_data():
    """
    Данные формы с сохранением повторяющихся полей (несколько серверов
    передаются как ansible_host[], ansible_port[], ansible_user[]).
    Возвращает dict, совместимый с getlist() (значения — списки).
    """
    form = request.form
    data = {}
    for key in form:
        data[key] = form.getlist(key)
    return data


@api_bp.route("/health", methods=["GET"])
def health():
    """
    Проверка работоспособности API
    ---
    tags:
      - System
    responses:
      200:
        description: Сервис доступен и все зависимости на месте
      503:
        description: Сервис доступен, но некоторые зависимости отсутствуют
    """
    deps = {
        "ansible": shutil.which("ansible") is not None,
        "trivy": shutil.which("trivy") is not None,
        "hadolint": shutil.which("hadolint") is not None,
    }
    all_ok = all(deps.values())
    return (
        jsonify(
            {
                "status": "ok" if all_ok else "degraded",
                "dependencies": deps,
            }
        ),
        200 if all_ok else 503,
    )


@api_bp.route("/deployments", methods=["POST"])
@limiter.limit("10 per minute")
def create_deployment():
    """
    Запуск нового деплоя
    ---
    tags:
      - Deployments
    security:
      - ApiKey: []
    consumes:
      - multipart/form-data
    parameters:
      - in: formData
        name: image_source
        type: string
        required: true
        enum: [tar, registry]
        description: Способ подачи образа: tar (загрузить архив) или registry (из реестра)
      - in: formData
        name: ssh_key
        type: file
        required: true
        description: Приватный SSH-ключ для подключения к целевым серверам
      - in: formData
        name: docker_image
        type: file
        required: false
        description: TAR-архив с образом Docker (обязателен, если image_source=tar)
      - in: formData
        name: dockerfile
        type: file
        required: false
        description: Dockerfile для Hadolint-анализа (опционально)
      - in: formData
        name: ansible_host[]
        type: string
        required: true
        description: IP-адрес целевого сервера (можно несколько полей для нескольких серверов)
      - in: formData
        name: ansible_port[]
        type: string
        required: false
        description: SSH-порт целевого сервера (по умолчанию 22)
      - in: formData
        name: ansible_user[]
        type: string
        required: true
        description: Имя пользователя для SSH-подключения
      - in: formData
        name: app_deploy_image_name
        type: string
        required: true
        description: Имя образа Docker (например, myapp:latest)
      - in: formData
        name: app_deploy_container_name
        type: string
        required: true
        description: Имя контейнера
      - in: formData
        name: app_host_port
        type: string
        required: true
        description: Порт хоста
      - in: formData
        name: app_container_port
        type: string
        required: true
        description: Порт контейнера
      - in: formData
        name: enable_trivy
        type: string
        required: false
        description: Включить сканирование уязвимостей Trivy (on/true/1)
      - in: formData
        name: trivy_fail_on
        type: string
        required: false
        enum: [CRITICAL, HIGH, MEDIUM, LOW, NONE]
        description: Порог блокировки деплоя при уязвимостях
      - in: formData
        name: enable_fail2ban_for_ssh
        type: string
        required: false
        description: Включить fail2ban для SSH
      - in: formData
        name: ssh_hardening_disable_pass
        type: string
        required: false
        description: Запретить парольную аутентификацию SSH
      - in: formData
        name: ssh_hardening_port
        type: string
        required: false
        description: Порт SSH после hardening
      - in: formData
        name: enable_selinux
        type: string
        required: false
        description: Включить SELinux (enforcing) на целевых серверах
      - in: formData
        name: app_deploy_ro_fs
        type: string
        required: false
        description: Запуск контейнера с read-only filesystem
      - in: formData
        name: app_deploy_envs
        type: string
        required: false
        description: Переменные окружения для контейнера (формат KEY=value, по одной на строку)
      - in: formData
        name: app_deploy_volumes
        type: string
        required: false
        description: Монтируемые volumes (формат host:container, по одной на строку)
      - in: formData
        name: telegram_chat_id
        type: string
        required: false
        description: ID чата Telegram для уведомлений
      - in: header
        name: X-API-Key
        type: string
        required: false
        description: API-токен (если задан SDP_API_KEY в окружении)
    responses:
      202:
        description: Деплой принят в обработку
        schema:
          type: object
          properties:
            deployment_id:
              type: string
              example: a1b2c3d4e5f6
            status:
              type: string
              example: pending
            created_at:
              type: string
              example: "2024-01-01T00:00:00+00:00"
            status_url:
              type: string
              example: /api/v1/deployments/a1b2c3d4e5f6
            events_url:
              type: string
              example: /api/v1/deployments/a1b2c3d4e5f6/events
            web_url:
              type: string
              example: /deploy/status/a1b2c3d4e5f6
      400:
        description: Ошибка валидации входных данных
      401:
        description: Неверный или отсутствующий API-ключ
    """
    auth_error = _check_api_key()
    if auth_error:
        return auth_error

    image_source = (request.form.get("image_source") or "tar").strip()

    if not request.files.get("ssh_key"):
        return (
            jsonify(
                {
                    "error": "SSH key is required",
                    "required_files": ["ssh_key"],
                }
            ),
            400,
        )

    if image_source == "tar" and not request.files.get("docker_image"):
        return (
            jsonify(
                {
                    "error": "Docker image tar archive is required",
                    "required_files": ["ssh_key", "docker_image"],
                }
            ),
            400,
        )

    form_data = _get_form_data()
    file_paths = _build_file_paths()
    job = deployment_store.create()

    # Определяем IP инициатора Deployment.
    # За обратным прокси (nginx) берём первый IP из X-Forwarded-For,
    # иначе — remote_addr.
    ip_address = request.headers.get("X-Forwarded-For", request.remote_addr)
    if ip_address:
        ip_address = ip_address.split(",")[0].strip()
    user_agent = request.headers.get("User-Agent")

    def run_in_background():
        try:
            job.service.execute(
                form_data,
                file_paths,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except Exception as exc:
            job.service.status = "error"
            job.service.result = {"error": f"Critical error: {str(exc)}"}
            job.service.logger.error(f"Critical error: {str(exc)}")

    thread = threading.Thread(target=run_in_background, daemon=True)
    thread.start()

    return (
        jsonify(
            {
                "deployment_id": job.deployment_id,
                "status": job.service.status,
                "created_at": job.created_at,
                "status_url": f"/api/v1/deployments/{job.deployment_id}",
                "events_url": f"/api/v1/deployments/{job.deployment_id}/events",
                "web_url": f"/deploy/status/{job.deployment_id}",
            }
        ),
        202,
    )


@api_bp.route("/deployments/<deployment_id>", methods=["GET"])
def get_deployment(deployment_id: str):
    """
    Получить статус деплоя по ID
    ---
    tags:
      - Deployments
    security:
      - ApiKey: []
    parameters:
      - in: path
        name: deployment_id
        type: string
        required: true
        description: ID деплоя
      - in: header
        name: X-API-Key
        type: string
        required: false
        description: API-токен
    responses:
      200:
        description: Информация о деплое
        schema:
          type: object
          properties:
            deployment_id:
              type: string
            created_at:
              type: string
            status:
              type: string
              example: success
            servers:
              type: array
              items:
                type: object
            result:
              type: object
      404:
        description: Деплой не найден
      401:
        description: Неверный или отсутствующий API-ключ
    """
    auth_error = _check_api_key()
    if auth_error:
        return auth_error

    job = deployment_store.get(deployment_id)
    if not job:
        return jsonify({"error": "Deployment not found"}), 404

    return jsonify(
        {
            "deployment_id": deployment_id,
            "created_at": job.created_at,
            "status": job.service.status,
            "servers": job.service.servers,
            "result": job.service.result,
        }
    )


@api_bp.route("/deployments/<deployment_id>/events", methods=["GET"])
def stream_deployment(deployment_id: str):
    """
    SSE-поток событий деплоя в реальном времени
    ---
    tags:
      - Deployments
    security:
      - ApiKey: []
    parameters:
      - in: path
        name: deployment_id
        type: string
        required: true
        description: ID деплоя
      - in: header
        name: X-API-Key
        type: string
        required: false
        description: API-токен
    responses:
      200:
        description: Поток событий (text/event-stream)
      404:
        description: Деплой не найден
      401:
        description: Неверный или отсутствующий API-ключ
    """
    auth_error = _check_api_key()
    if auth_error:
        return auth_error

    job = deployment_store.get(deployment_id)
    if not job:
        return jsonify({"error": "Deployment not found"}), 404

    # SSE-соединение живёт всё время деплоя. У sync-воркера gunicorn есть
    # жёсткий worker timeout: если воркер не возвращается из handle_request
    # дольше этого времени, master убивает его (WORKER TIMEOUT), обрывая поток.
    # Поэтому держим поток строго короче таймаута и переподключаемся на фронте.
    # В Docker-образе gunicorn запускается с --timeout 120, поэтому и здесь
    # дефолт 120с: при таком раскладе поток вообще не рвётся посреди деплоя.
    try:
        stream_timeout = float(os.getenv("SDP_SSE_STREAM_TIMEOUT", "120"))
    except ValueError:
        stream_timeout = 120.0
    heartbeat_interval = 10.0
    deadline = time.monotonic() + max(stream_timeout - 5.0, 5.0)

    # Поддержка Last-Event-ID: браузерный EventSource автоматически шлёт этот
    # заголовок при переподключении. Продолжаем отдавать события с того же
    # индекса — так логи не дублируются после reconnect.
    try:
        last_event_id = int(request.headers.get("Last-Event-ID", "0"))
    except (TypeError, ValueError):
        last_event_id = 0
    if last_event_id < 0:
        last_event_id = 0

    def generate():
        last_index = last_event_id
        last_heartbeat = time.monotonic()
        while True:
            events = SSEBroadcaster.get_events(deployment_id, last_index)

            for event in events:
                # id: позволяет браузеру продолжить стрим без повторов
                yield f"id: {last_index}\ndata: {json.dumps(event)}\n\n"
                last_index += 1

            current_job = deployment_store.get(deployment_id)
            if not current_job:
                break

            if current_job.service.status in ["success", "error"]:
                yield (
                    f"data: {json.dumps({'type': 'finished', 'status': current_job.service.status})}\n\n"
                )
                # Короткая пауза вместо time.sleep(5): даём клиенту получить
                # финальное событие, но не удерживаем воркер без необходимости.
                pause_deadline = time.monotonic() + 2.0
                while time.monotonic() < pause_deadline:
                    yield ": keep-alive\n\n"
                    time.sleep(0.5)
                SSEBroadcaster.cleanup_session(deployment_id)
                deployment_store.remove(deployment_id)
                break

            now = time.monotonic()
            if now - last_heartbeat >= heartbeat_interval:
                # Комментная SSE-строка: сбрасывает буферизацию прокси и
                # подтверждает живое соединение.
                yield ": keep-alive\n\n"
                last_heartbeat = now

            if now >= deadline:
                # Добровольно закрываем поток до срабатывания worker timeout;
                # EventSource клиента автоматически переподключится.
                break

            time.sleep(0.5)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
