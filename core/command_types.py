"""Перечисление поддерживаемых типов команд десктопного помощника."""

from enum import Enum


class CommandType(Enum):
    """Типы команд, доступных для создания пользователем."""

    OPEN_FOLDER = "open_folder"
    OPEN_FILE = "open_file"
    SHUTDOWN = "shutdown"
    OPEN_URL = "open_url"

    @property
    def label(self) -> str:
        """Возвращает человекочитаемое название типа команды."""
        labels = {
            CommandType.OPEN_FOLDER: "Открыть папку",
            CommandType.OPEN_FILE: "Открыть файл",
            CommandType.SHUTDOWN: "Выключить компьютер",
            CommandType.OPEN_URL: "Открыть сайт (URL)",
        }
        return labels[self]

    @classmethod
    def from_label(cls, label: str) -> "CommandType":
        """Возвращает элемент перечисления по его русскому названию."""
        for item in cls:
            if item.label == label:
                return item
        raise ValueError(f"Неизвестный тип команды: {label}")
