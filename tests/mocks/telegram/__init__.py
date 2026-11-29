"""
Мок python-telegram-bot (пакет ``telegram``).

Тесты не должны ходить в сеть; подменяем модуль целиком.
"""

import sys
import types


class Bot:
    def __init__(self, token, **kwargs):
        self.token = token

    async def send_message(self, chat_id, text, **kwargs):
        return {"chat_id": chat_id, "text": text}


class ParseMode:
    HTML = "HTML"


class TelegramError(Exception):
    pass


# Создаём подмодули, чтобы ``from telegram.constants import ParseMode`` и
# ``from telegram.error import TelegramError`` работали с моком.
_constants = types.ModuleType("telegram.constants")
_constants.ParseMode = ParseMode
sys.modules["telegram.constants"] = _constants

_error = types.ModuleType("telegram.error")
_error.TelegramError = TelegramError
sys.modules["telegram.error"] = _error
