"""
Мок ansible_runner для тестов.

Позволяет запускать код приложения (libs/ansible.py, services/deployment.py)
без реальных серверов. Повторяет РЕАЛЬНЫЙ API пакета ansible-runner:

- ``run(**kwargs)`` — блокирующий запуск; возвращает объект Runner (результат)
  с полями ``.status``, ``.stats``, ``.stdout``, ``.stderr`` и методом ``.run()``;
- ``event_handler`` — колбэк, который вызывается на каждое событие по мере их
  поступления (в моке — сразу при вызове ``run``);
- в настоящем ansible-runner НЕТ публичного интерфейса ``Runner(...).start()``
  или ``Runner.events`` — мок это воспроизводит: класс ``Runner`` здесь —
  это результат запуска, а не исполнитель.

Управление поведением:
- ``set_run_result(result)`` — задать объект-результат, который вернет ``run()``;
- ``add_event(event_dict)`` — добавить событие, которое будет передано в
  ``event_handler`` (для проверки стриминга логов Ansible в SSE);
- ``reset()`` — сброс состояния между тестами;
- ``calls`` — список всех вызовов ``run()`` с их kwargs.
"""

from collections import namedtuple

RunCall = namedtuple("RunCall", ["kwargs"])

_state = {
    "result": None,
    "events": [],
}

calls = []


class _Readable:
    """Объект с методом read(), имитирующий поток вывода ansible-runner."""

    def __init__(self, content=""):
        self._content = content

    def read(self):
        return self._content


class Runner:
    """
    Заглушка ansible_runner.Runner — ОБЪЕКТ РЕЗУЛЬТАТА запуска
    (как в настоящей библиотеке), а не исполнителя.

    У настоящего Runner нет ни .start(), ни .events: логи в реальном времени
    передаются через event_handler, поэтому мок тоже их не предоставляет.
    """

    def __init__(self, result=None, **kwargs):
        result = result or _make_raw_result()
        self.status = result.status
        self.stats = result.stats
        self.stdout = result.stdout
        self.stderr = result.stderr
        self.rc = getattr(result, "rc", 0)


class MockRunnerResult:
    """Заглушка результата, задаваемая тестами через set_run_result()."""

    def __init__(self, status="successful", stats=None, stdout="", stderr=""):
        self.status = status
        self.stats = stats if stats is not None else {}
        self.stdout = _Readable(stdout)
        self.stderr = _Readable(stderr)

    def stdout_read(self):
        return self.stdout.read()

    def stderr_read(self):
        return self.stderr.read()


def _make_raw_result():
    """Результат «по умолчанию», если тест его не задал."""
    if _state["result"] is not None:
        return _state["result"]
    return MockRunnerResult(status="successful", stats={}, stdout="", stderr="")


def run(**kwargs):
    """Блокирующий запуск: прогоняет события через event_handler и возвращает Runner."""
    calls.append(RunCall(kwargs=kwargs))

    handler = kwargs.get("event_handler")
    if handler is not None:
        for event in _state["events"]:
            handler(event)

    return Runner(result=_make_raw_result())


# --- helpers for tests -------------------------------------------------------


def set_run_result(result):
    _state["result"] = result


def add_event(event_dict):
    _state["events"].append(event_dict)


def reset():
    _state["result"] = None
    _state["events"] = []
    calls.clear()
