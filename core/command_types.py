"""Перечисление поддерживаемых типов команд десктопного помощника."""

from enum import Enum


class CommandType(Enum):
    """Типы команд, доступных для создания пользователем."""

    OPEN_FOLDER = "open_folder"
    OPEN_FILE = "open_file"
    OPEN_URL = "open_url"
    LAUNCH_APP = "launch_app"
    REMINDER = "reminder"
    LOCK_PC = "lock_pc"
    RESTART = "restart"
    SHUTDOWN = "shutdown"

    @property
    def label(self) -> str:
        """Возвращает человекочитаемое название типа команды."""
        labels = {
            CommandType.OPEN_FOLDER: "Открыть папку",
            CommandType.OPEN_FILE: "Открыть файл",
            CommandType.OPEN_URL: "Открыть сайт (URL)",
            CommandType.LAUNCH_APP: "Запустить программу",
            CommandType.REMINDER: "Таймер-напоминание",
            CommandType.LOCK_PC: "Заблокировать экран",
            CommandType.RESTART: "Перезагрузить компьютер",
            CommandType.SHUTDOWN: "Выключить компьютер",
        }
        return labels[self]

    @classmethod
    def from_label(cls, label: str) -> "CommandType":
        """Возвращает элемент перечисления по его русскому названию."""
        for item in cls:
            if item.label == label:
                return item
        raise ValueError(f"Неизвестный тип команды: {label}")
