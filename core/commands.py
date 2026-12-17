"""Паттерны Command и Factory Method для выполнения действий помощника."""

from abc import ABC, abstractmethod
import os
import subprocess
from typing import Dict
import webbrowser

from core.command_types import CommandType


class BaseCommand(ABC):
    """Абстрактная команда помощника (паттерн Command)."""

    command_type: CommandType

    def __init__(self, name: str, option: str = "") -> None:
        self.name = name.strip()
        self.option = option.strip()

    @abstractmethod
    def validate(self) -> None:
        """Проверяет корректность параметров команды перед сохранением."""

    @abstractmethod
    def execute(self) -> str:
        """Выполняет команду и возвращает текстовый статус выполнения."""

    def to_dict(self) -> Dict[str, str]:
        """Сериализует команду в словарь для сохранения в JSON."""
        return {
            "name": self.name,
            "type": self.command_type.value,
            "option": self.option,
        }


class OpenFolderCommand(BaseCommand):
    """Команда открытия выбранной папки в проводнике ОС."""

    command_type = CommandType.OPEN_FOLDER

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        if not self.option or not os.path.isdir(self.option):
            raise ValueError("Укажите существующую папку.")

    def execute(self) -> str:
        self.validate()
        os.startfile(self.option)  # type: ignore[attr-defined]
        return f"Папка открыта со скоростью света: {self.option}"


class OpenFileCommand(BaseCommand):
    """Команда открытия файла в приложении по умолчанию."""

    command_type = CommandType.OPEN_FILE

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        if not self.option or not os.path.isfile(self.option):
            raise ValueError("Укажите существующий файл.")

    def execute(self) -> str:
        self.validate()
        os.startfile(self.option)  # type: ignore[attr-defined]
        return f"Файл запущен: {os.path.basename(self.option)}"


class ShutdownCommand(BaseCommand):
    """Команда отложенного выключения компьютера в Windows."""

    command_type = CommandType.SHUTDOWN

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        delay = self.get_delay_seconds()
        if delay < 5 or delay > 3600:
            raise ValueError(
                "Задержка выключения должна быть от 5 до 3600 секунд."
            )

    def get_delay_seconds(self) -> int:
        """Возвращает задержку выключения в секундах (по умолчанию 30)."""
        if not self.option:
            return 30
        try:
            return int(self.option)
        except ValueError as err:
            raise ValueError(
                "Задержка выключения должна быть целым числом."
            ) from err

    def execute(self) -> str:
        self.validate()
        delay = self.get_delay_seconds()
        subprocess.run(
            ["shutdown", "/s", "/t", str(delay)],
            check=True,
        )
        return (
            f"Компьютер выключится через {delay} сек. "
            "Для отмены нажмите «Отменить выключение»."
        )

    @staticmethod
    def cancel_shutdown() -> str:
        """Отменяет запланированное выключение Windows (shutdown /a)."""
        subprocess.run(["shutdown", "/a"], check=False)
        return "Выключение отменено! Продолжаем на сверхзвуке."


class OpenUrlCommand(BaseCommand):
    """Команда открытия веб-страницы в браузере по умолчанию."""

    command_type = CommandType.OPEN_URL

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        if not (
            self.option.startswith("http://")
            or self.option.startswith("https://")
        ):
            raise ValueError(
                "Адрес сайта должен начинаться с http:// или https://."
            )

    def execute(self) -> str:
        self.validate()
        webbrowser.open(self.option)
        return f"Открываю сайт: {self.option}"


class CommandFactory:
    """Фабрика создания объектов команд (паттерн Factory Method)."""

    _REGISTRY = {
        CommandType.OPEN_FOLDER: OpenFolderCommand,
        CommandType.OPEN_FILE: OpenFileCommand,
        CommandType.SHUTDOWN: ShutdownCommand,
        CommandType.OPEN_URL: OpenUrlCommand,
    }

    @classmethod
    def create(
        cls,
        name: str,
        command_type: CommandType,
        option: str = "",
    ) -> BaseCommand:
        """Создаёт экземпляр нужного подкласса BaseCommand по типу."""
        command_cls = cls._REGISTRY.get(command_type)
        if command_cls is None:
            raise ValueError(f"Неподдерживаемый тип команды: {command_type}")
        return command_cls(name=name, option=option)

    @classmethod
    def from_dict(cls, payload: Dict[str, str]) -> BaseCommand:
        """Восстанавливает объект команды из словаря JSON."""
        cmd_type = CommandType(payload["type"])
        return cls.create(
            name=payload["name"],
            command_type=cmd_type,
            option=payload.get("option", ""),
        )
