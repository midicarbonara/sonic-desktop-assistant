"""Паттерны Command и Factory Method (кроссплатформенно: Windows и Linux)."""

from abc import ABC, abstractmethod
import ctypes
import os
import shlex
import shutil
import subprocess
import sys
from typing import Dict, List, Tuple
import webbrowser

from core.command_types import CommandType


def _is_windows() -> bool:
    return sys.platform.startswith("win")


def _is_linux() -> bool:
    return sys.platform.startswith("linux")


def _open_path_in_os(path: str) -> None:
    """Открывает папку или файл системным средством ОС."""
    if _is_windows():
        os.startfile(path)  # type: ignore[attr-defined]
    elif _is_linux():
        subprocess.Popen(["xdg-open", path])
    else:
        subprocess.Popen(["open", path])


def _delay_to_linux_minutes(delay_seconds: int) -> int:
    """Переводит секунды в целые минуты (минимум 1) для Linux shutdown."""
    return max(1, (delay_seconds + 59) // 60)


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
    """Команда открытия выбранной папки в файловом менеджере ОС."""

    command_type = CommandType.OPEN_FOLDER

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        if not self.option or not os.path.isdir(self.option):
            raise ValueError("Укажите существующую папку.")

    def execute(self) -> str:
        self.validate()
        _open_path_in_os(self.option)
        return f"Папка открыта: {self.option}"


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
        _open_path_in_os(self.option)
        return f"Файл запущен: {os.path.basename(self.option)}"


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


class LaunchAppCommand(BaseCommand):
    """Команда запуска программы (имя утилиты или путь к исполняемому)."""

    command_type = CommandType.LAUNCH_APP

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        if not self.option:
            raise ValueError(
                "Укажите программу (например, calc, firefox или путь)."
            )

    def execute(self) -> str:
        self.validate()
        if _is_windows():
            if os.path.isfile(self.option):
                os.startfile(self.option)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(self.option, shell=True)
        else:
            if os.path.isfile(self.option):
                subprocess.Popen([self.option])
            else:
                parts = shlex.split(self.option)
                subprocess.Popen(parts)
        return f"Программа запущена: {self.option}"


class ReminderCommand(BaseCommand):
    """Команда таймера-напоминания вида «секунды: текст напоминания»."""

    command_type = CommandType.REMINDER

    def parse_reminder(self) -> Tuple[int, str]:
        """Разбирает параметр вида '10: Сделать перерыв' -> (10, текст)."""
        raw = self.option
        if not raw:
            raise ValueError(
                "Укажите время и текст, например: 10: Пора на перерыв!"
            )
        if ":" in raw:
            sec_part, text_part = raw.split(":", 1)
        else:
            sec_part, text_part = raw, self.name or "Время вышло!"
        try:
            seconds = int(sec_part.strip())
        except ValueError as err:
            raise ValueError(
                "Время напоминания должно быть целым числом секунд."
            ) from err
        if seconds < 1 or seconds > 86400:
            raise ValueError(
                "Время напоминания должно быть от 1 до 86400 секунд."
            )
        message = text_part.strip() or self.name or "Время вышло!"
        return seconds, message

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        self.parse_reminder()

    def execute(self) -> str:
        self.validate()
        seconds, message = self.parse_reminder()
        return f"Таймер на {seconds} сек. запущен: «{message}»"


class LockPcCommand(BaseCommand):
    """Команда мгновенной блокировки экрана (Windows и Linux)."""

    command_type = CommandType.LOCK_PC

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")

    def execute(self) -> str:
        self.validate()
        if _is_windows():
            ctypes.windll.user32.LockWorkStation()
            return "Экран заблокирован — данные под защитой Шэдоу."
        if _is_linux():
            lockers: List[List[str]] = [
                ["loginctl", "lock-session"],
                ["xdg-screensaver", "lock"],
                ["gnome-screensaver-command", "-l"],
                ["dm-tool", "lock"],
                ["i3lock"],
            ]
            for cmd in lockers:
                if shutil.which(cmd[0]):
                    subprocess.Popen(cmd)
                    return "Экран Linux заблокирован."
            raise OSError(
                "Не найдена утилита блокировки (loginctl/xdg-screensaver)."
            )
        raise OSError("Блокировка экрана не поддерживается на этой ОС.")


class RestartCommand(BaseCommand):
    """Команда отложенной перезагрузки компьютера (Windows и Linux)."""

    command_type = CommandType.RESTART

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Введите название команды.")
        delay = self.get_delay_seconds()
        if delay < 5 or delay > 3600:
            raise ValueError(
                "Задержка перезагрузки должна быть от 5 до 3600 секунд."
            )

    def get_delay_seconds(self) -> int:
        """Возвращает задержку перезагрузки в секундах (по умолчанию 30)."""
        if not self.option:
            return 30
        try:
            return int(self.option)
        except ValueError as err:
            raise ValueError(
                "Задержка перезагрузки должна быть целым числом."
            ) from err

    def execute(self) -> str:
        self.validate()
        delay = self.get_delay_seconds()
        if _is_windows():
            subprocess.run(["shutdown", "/r", "/t", str(delay)], check=True)
            return (
                f"Компьютер перезагрузится через {delay} сек. "
                "Для отмены нажмите «Отменить выкл.»."
            )
        mins = _delay_to_linux_minutes(delay)
        subprocess.run(["shutdown", "-r", f"+{mins}"], check=True)
        return (
            f"Перезагрузка Linux запланирована через {mins} мин. "
            "Для отмены нажмите «Отменить выкл.»."
        )


class ShutdownCommand(BaseCommand):
    """Команда отложенного выключения компьютера (Windows и Linux)."""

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
        if _is_windows():
            subprocess.run(["shutdown", "/s", "/t", str(delay)], check=True)
            return (
                f"Компьютер выключится через {delay} сек. "
                "Для отмены нажмите «Отменить выкл.»."
            )
        mins = _delay_to_linux_minutes(delay)
        subprocess.run(["shutdown", "-h", f"+{mins}"], check=True)
        return (
            f"Выключение Linux запланировано через {mins} мин. "
            "Для отмены нажмите «Отменить выкл.»."
        )

    @staticmethod
    def cancel_shutdown() -> str:
        """Отменяет запланированное выключение/перезагрузку ОС."""
        if _is_windows():
            subprocess.run(["shutdown", "/a"], check=False)
        else:
            subprocess.run(["shutdown", "-c"], check=False)
        return "Таймер питания отменён. Продолжаем работу."


class CommandFactory:
    """Фабрика создания объектов команд (паттерн Factory Method)."""

    _REGISTRY = {
        CommandType.OPEN_FOLDER: OpenFolderCommand,
        CommandType.OPEN_FILE: OpenFileCommand,
        CommandType.OPEN_URL: OpenUrlCommand,
        CommandType.LAUNCH_APP: LaunchAppCommand,
        CommandType.REMINDER: ReminderCommand,
        CommandType.LOCK_PC: LockPcCommand,
        CommandType.RESTART: RestartCommand,
        CommandType.SHUTDOWN: ShutdownCommand,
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
