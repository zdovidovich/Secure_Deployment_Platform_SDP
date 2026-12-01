"""
Мок ansible_runner для тестов.

Позволяет запускать код приложения (libs/ansible.py, services/deployment.py)
без установленного ansible-runner и без реальных серверов.

Управление поведением:
- ``set_run_result(result)`` — задать объект-результат, который вернет ``run()``;
- ``add_event(event_dict)`` — добавить событие, которое будет передано в
  ``event_handler`` (для проверки стриминга логов Ansible в SSE);
- ``reset()`` — сброс состояния между тестами;
- ``calls`` — список всех вызовов ``run()`` с их kwargs.
"""

from collections import namedtuple
import time
import threading

RunCall = namedtuple("RunCall", ["kwargs"])

_state = {
    "result": None,
    "events": [],
    "simulate_streaming": False,
}

calls = []


class MockRunnerResult:
    """Заглушка ansible_runner.Runner."""

    def __init__(
        self,
        status="successful",
        stats=None,
        stdout="",
        stderr="",
    ):
        self.status = status
        self.stats = stats if stats is not None else {}
        self.stdout = _Readable(stdout)
        self.stderr = _Readable(stderr)

    def stdout_read(self):
        return self.stdout.read()

    def stderr_read(self):
        return self.stderr.read()


class _Readable:
    """Объект с методом read(), имитирующий поток вывода ansible-runner."""

    def __init__(self, content=""):
        self._content = content

    def read(self):
        return self._content


class Runner:
    """
    Имитация ansible_runner.Runner с неблокирующим .start() и итератором .events.

    Поддерживает тот же интерфейс, что и настоящий Runner:
    - .start() — начинает выполнение в фоне
    - .events — итератор событий в реальном времени
    - .status, .stats, .stdout, .stderr — результат после завершения
    """

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        calls.append(RunCall(kwargs=kwargs))
        self._started = False
        self._event_index = 0
        self.status = "successful"
        self.stats = {}
        self.stdout = _Readable("")
        self.stderr = _Readable("")

    def start(self):
        """Неблокирующий запуск."""
        self._started = True
        # Применяем результат, заданный через set_run_result
        result = _make_result()
        self.status = result.status
        self.stats = result.stats
        self.stdout = result.stdout
        self.stderr = result.stderr

    @property
    def events(self):
        """Итератор событий в реальном времени."""
        while self._event_index < len(_state["events"]):
            event = _state["events"][self._event_index]
            self._event_index += 1
            yield event
            if _state["simulate_streaming"]:
                time.sleep(0.05)

    def __iter__(self):
        return self.events


def _make_result():
    if _state["result"] is not None:
        return _state["result"]

    class _DefaultResult:
        status = "successful"
        stats = {}

        @staticmethod
        def stdout_read():
            return ""

        @staticmethod
        def stderr_read():
            return ""

    return _DefaultResult()


def run(**kwargs):
    calls.append(RunCall(kwargs=kwargs))

    handler = kwargs.get("event_handler")
    if handler is not None:
        for event in _state["events"]:
            handler(event)

    return _make_result()


# --- helpers for tests -------------------------------------------------------


def set_run_result(result):
    _state["result"] = result


def add_event(event_dict):
    _state["events"].append(event_dict)


def set_simulate_streaming(enabled: bool = True):
    """Включает моделирование потокового stdout во время run()."""
    _state["simulate_streaming"] = enabled


def reset():
    _state["result"] = None
    _state["events"] = []
    _state["simulate_streaming"] = False
    calls.clear()
