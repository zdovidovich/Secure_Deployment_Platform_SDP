import ansible_runner
import os
import threading
from types import SimpleNamespace
from typing import Callable, Optional

from libs.utils import get_project_root

HOST_EVENT_TYPES = {
    "runner_on_start",
    "runner_on_ok",
    "runner_on_failed",
    "runner_on_unreachable",
    "runner_on_skipped",
    "runner_on_error",
    "runner_on_async_failed",
    "runner_item_on_ok",
    "runner_item_on_failed",
    "runner_item_on_skipped",
}


def get_base_dir_ansible():
    return os.path.join(get_project_root(), "..", "ansible")


def _get_event_host(event_data: dict) -> Optional[str]:
    """Достаёт имя хоста из события ansible-runner (для любых типов событий).

    Реальный формат события от callback plugin ansible-runner:
    ``{"event": "runner_on_ok", "event_data": {"host": "server_1", ...}}`` —
    поле ``host`` лежит непосредственно в ``event_data``. Вложенный вариант
    (``event_data.runner.host``) поддерживается как резервный для моков/старых форматов.
    """
    data = event_data.get("event_data") or {}
    host = data.get("host")
    if not host:
        runner = data.get("runner") or {}
        host = runner.get("host")
    return host or None


def make_host_event_callback(
    on_host_event: Callable[[str, str, dict], None],
    on_other_event: Optional[Callable[[str, dict], None]] = None,
) -> Callable[[dict], bool]:
    """
    Оборачивает колбэки в формат event_handler ansible-runner.

    Args:
        on_host_event: функция (event_type, host, event_data), вызывается
                       для событий, привязанных к конкретному хосту.
        on_other_event: необязательная функция (event_type, event_data) для
                       событий без хоста: баннеры PLAY/TASK, предупреждения,
                       PLAY RECAP и служебное событие EOF.

    Возвращает callback, который можно передать в run_playbook/run_full_configuring,
    чтобы стримить настоящий вывод Ansible в реальном времени: в каждом событии
    есть поле stdout — та самая строка, которую печатает ansible.
    """

    def callback(event_data: dict) -> bool:
        try:
            event_type = event_data.get("event", "")
            host = _get_event_host(event_data)
            if host:
                on_host_event(event_type, host, event_data)
            elif on_other_event is not None:
                on_other_event(event_type, event_data)
        except Exception:
            pass
        return True

    return callback


def run_check(file_path_inventory, event_callback: Optional[Callable] = None):
    """
    Пингует все хосты inventory (поддерживает несколько серверов сразу).
    Возвращает ansible_runner.Runner; у результата доступны .stats и .stdout.
    """
    kwargs = {}
    if event_callback is not None:
        kwargs["event_handler"] = event_callback
    result = ansible_runner.run(
        private_data_dir=get_base_dir_ansible(),
        inventory=file_path_inventory,
        module="ping",
        host_pattern="all",
        envvars={"ANSIBLE_NOCOLOR": "true"},
        **kwargs,
    )
    return result


def run_full_configuring(
    extravars: dict,
    file_path_inventory,
    event_callback: Optional[Callable] = None,
    forks: int = 10,
):
    """
    Запускает configure.yml сразу на всех хостах inventory.
    Ansible сам распараллеливает настройку серверов (forks — поток на хост).
    """
    return run_playbook(
        "configure.yml",
        extravars,
        file_path_inventory,
        event_callback=event_callback,
        forks=forks,
    )


def run_full_configuring_streaming(
    extravars: dict,
    file_path_inventory,
    event_callback: Optional[Callable] = None,
    forks: int = 10,
):
    """
    Потоковый вариант run_full_configuring с выводом логов в реальном времени.
    """
    return run_playbook_streaming(
        "configure.yml",
        extravars,
        file_path_inventory,
        event_callback=event_callback,
        forks=forks,
    )


def run_playbook(
    playbook,
    extravars: dict,
    file_path_inventory,
    event_callback: Optional[Callable] = None,
    forks: int = 10,
):
    extravars.update({"ansible_become": "True"})
    kwargs = {}
    if event_callback is not None:
        kwargs["event_handler"] = event_callback
    result = ansible_runner.run(
        private_data_dir=get_base_dir_ansible(),
        inventory=file_path_inventory,
        playbook=os.path.join(get_base_dir_ansible(), playbook),
        host_pattern="all",
        extravars=extravars,
        envvars={"ANSIBLE_NOCOLOR": "true"},
        forks=forks,
        **kwargs,
    )
    return result


def run_playbook_streaming(
    playbook,
    extravars: dict,
    file_path_inventory,
    event_callback: Optional[Callable] = None,
    forks: int = 10,
):
    """
    Запускает плейбук с передачей событий Ansible в реальном времени.

    Реального API вида ``ansible_runner.Runner(...).start()`` / ``.events`` не
    существует (``Runner`` — это класс результата, а не исполнителя), поэтому
    здесь используется корректный механизм стриминга ansible-runner: параметр
    ``event_handler``. Колбэк вызывается отдельным потоком-читателем сразу по
    мере поступления каждого события из артефактов запуска, а не одной пачкой
    после завершения.

    Возвращает объект с полями .status, .stats, .stdout, .stderr (как и
    ansible_runner.run), дождавшись окончания выполнения плейбука.
    """
    extravars.update({"ansible_become": "True"})

    kwargs = dict(
        private_data_dir=get_base_dir_ansible(),
        inventory=file_path_inventory,
        playbook=os.path.join(get_base_dir_ansible(), playbook),
        host_pattern="all",
        extravars=extravars,
        envvars={"ANSIBLE_NOCOLOR": "true"},
        forks=forks,
    )
    if event_callback is not None:
        kwargs["event_handler"] = event_callback

    # ansible_runner.run блокирует до конца плейбука, но event_handler
    # вызывается внутри в реальном времени; поток здесь нужен лишь для того,
    # чтобы интерфейс функции оставался тем же, что у прежней реализации.
    holder = {}
    error = {}

    def _worker():
        try:
            holder["runner"] = ansible_runner.run(**kwargs)
        except Exception as exc:  # noqa: BLE001
            error["exc"] = exc

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    thread.join()

    if "exc" in error:
        raise error["exc"]

    runner = holder["runner"]
    # Нормализуем доступ к stdout/stderr: в ansible-runner это либо строка,
    # либо файловый объект (в зависимости от версии/режима).
    return SimpleNamespace(
        status=getattr(runner, "status", "failed"),
        stats=getattr(runner, "stats", {}) or {},
        stdout=_as_readable(getattr(runner, "stdout", "")),
        stderr=_as_readable(getattr(runner, "stderr", "")),
        rc=getattr(runner, "rc", None),
        raw=runner,
    )


def _as_readable(value):
    """Приводит stdout/stderr ansible-runner к объекту с методом read()."""
    if hasattr(value, "read"):
        return value
    return SimpleNamespace(read=lambda: value or "")


def run_role(
    role,
    extravars: dict,
    file_path_inventory,
    event_callback: Optional[Callable] = None,
):
    extravars.update({"ansible_become": "True"})
    kwargs = {}
    if event_callback is not None:
        kwargs["event_handler"] = event_callback
    result = ansible_runner.run(
        private_data_dir=get_base_dir_ansible(),
        inventory=file_path_inventory,
        role=role,
        host_pattern="all",
        extravars=extravars,
        envvars={"ANSIBLE_NOCOLOR": "true"},
        **kwargs,
    )
    return result.stdout.read()
