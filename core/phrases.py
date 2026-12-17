"""Фирменные реплики и шутки десктопного помощника Соника."""

import random
from typing import Dict, List

from core.command_types import CommandType


GREETING_PHRASES: List[str] = [
    "Йо! Я Соник — твой сверхзвуковой помощник. Жми ПКМ!",
    "Погнали! Правый клик по мне — и я открою всё быстрее ветра!",
    "Готов к работе! Дважды кликни по мне, если хочешь прикол.",
]

JOKE_PHRASES: List[str] = [
    "Чили-дог сам себя не съест — давай закрывать задачи!",
    "Мой код соблюдает PEP 8 быстрее, чем Эггман строит роботов!",
    "Надеюсь, ты сделал git commit? А то я сбегу в трей!",
    "Говорят, если закрыть сессию вовремя, дают золотое кольцо!",
    "Сижу поверх всех окон — слежу, чтобы ты не отвлекался!",
    "Сверхзвуковой режим включён! Какие папки сегодня штурмуем?",
    "Даже у Windows есть предел скорости, но только не у меня!",
]

ACTION_PHRASES: Dict[CommandType, List[str]] = {
    CommandType.OPEN_FOLDER: [
        "Раз-два — и папка уже открыта!",
        "Долетел до папки за 0.01 секунды!",
    ],
    CommandType.OPEN_FILE: [
        "Файл открыт быстрее молнии!",
        "Готово! Лови свой файл!",
    ],
    CommandType.SHUTDOWN: [
        "Отключаем двигатели! Отдых тоже важен.",
        "Таймер пошёл! Если передумал — жми отмену!",
    ],
    CommandType.OPEN_URL: [
        "Залетаю в браузер на полной скорости!",
        "Сайт уже грузится — держи курс!",
    ],
}


def pick_greeting() -> str:
    """Возвращает случайную фразу приветствия."""
    return random.choice(GREETING_PHRASES)


def pick_joke() -> str:
    """Возвращает случайную шутливую реплику Соника."""
    return random.choice(JOKE_PHRASES)


def pick_action_phrase(command_type: CommandType) -> str:
    """Возвращает реплику Соника под выполненный тип команды."""
    pool = ACTION_PHRASES.get(command_type, JOKE_PHRASES)
    return random.choice(pool)
