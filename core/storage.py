"""Хранение команд и настроек персонажа в JSON-файлах."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil
import sys
from typing import List, Optional

from core.command_types import CommandType
from core.commands import BaseCommand, CommandFactory

MIN_SCALE = 0.6
MAX_SCALE = 1.6
DEFAULT_API_URL = "https://openai.api.proxyapi.ru/v1/chat/completions"
DEFAULT_API_MODEL = "openai/gpt-5.6-luna"


def clamp_scale(value: float) -> float:
    """Ограничивает масштаб персонажа допустимым диапазоном."""
    return round(min(MAX_SCALE, max(MIN_SCALE, float(value))), 2)


@dataclass
class AssistantSettings:
    """Настройки внешнего вида, размера, поведения и ИИ-чата персонажа."""

    name: str = "Шэдоу"
    image_path: str = ""
    jokes_enabled: bool = True
    pos_x: int = 1100
    pos_y: int = 460
    scale: float = 1.0
    roam_enabled: bool = True
    api_key: str = ""
    api_base_url: str = DEFAULT_API_URL
    api_model: str = DEFAULT_API_MODEL


class SettingsManager:
    """Сохраняет и загружает настройки персонажа в JSON."""

    def __init__(self, file_path: Path) -> None:
        self._path = file_path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self.settings = self.load()

    def load(self) -> AssistantSettings:
        """Загружает настройки из файла или возвращает дефолтные значения."""
        if not self._path.exists():
            return AssistantSettings()
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            return AssistantSettings(
                name=str(raw.get("name", "Шэдоу")),
                image_path=str(raw.get("image_path", "")),
                jokes_enabled=bool(raw.get("jokes_enabled", True)),
                pos_x=int(raw.get("pos_x", 1100)),
                pos_y=int(raw.get("pos_y", 460)),
                scale=clamp_scale(raw.get("scale", 1.0)),
                roam_enabled=bool(raw.get("roam_enabled", True)),
                api_key=str(raw.get("api_key", "")),
                api_base_url=str(
                    raw.get("api_base_url", DEFAULT_API_URL)
                ),
                api_model=str(raw.get("api_model", DEFAULT_API_MODEL)),
            )
        except (OSError, ValueError, TypeError):
            return AssistantSettings()

    def save(self) -> None:
        """Записывает текущие настройки на диск."""
        self.settings.scale = clamp_scale(self.settings.scale)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(asdict(self.settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def reset_defaults(self) -> None:
        """Сбрасывает внешний вид к Сонику по умолчанию, сохраняя API-ключ."""
        saved_key = self.settings.api_key
        saved_url = self.settings.api_base_url
        saved_model = self.settings.api_model
        self.settings = AssistantSettings(
            api_key=saved_key,
            api_base_url=saved_url,
            api_model=saved_model,
        )
        self.save()


class CommandManager:
    """Управляет списком пользовательских команд и сохранением в JSON."""

    def __init__(self, file_path: Path) -> None:
        self._path = file_path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._commands: List[BaseCommand] = []
        self.load()

    def get_commands(self) -> List[BaseCommand]:
        """Возвращает копию списка всех сохранённых команд."""
        return list(self._commands)

    def find_by_name(self, name: str) -> Optional[BaseCommand]:
        """Ищет команду по названию без учёта регистра."""
        target = name.strip().lower()
        for cmd in self._commands:
            if cmd.name.lower() == target:
                return cmd
        return None

    def add_command(self, command: BaseCommand) -> None:
        """Проверяет, добавляет команду и сразу сохраняет список в файл."""
        command.validate()
        if self.find_by_name(command.name) is not None:
            raise ValueError("Команда с таким названием уже существует.")
        self._commands.append(command)
        self.save()

    def remove_command(self, name: str) -> bool:
        """Удаляет команду по имени и обновляет файл."""
        before = len(self._commands)
        target = name.strip().lower()
        self._commands = [
            c for c in self._commands if c.name.lower() != target
        ]
        removed = len(self._commands) < before
        if removed:
            self.save()
        return removed

    def run_command(self, name: str) -> str:
        """Находит команду по названию и вызывает её метод execute()."""
        cmd = self.find_by_name(name)
        if cmd is None:
            raise KeyError(f"Команда «{name}» не найдена.")
        return cmd.execute()

    def seed_defaults_if_empty(self, project_dir: Path) -> None:
        """Добавляет стартовый набор команд при первом запуске."""
        if self._commands:
            return
        if sys.platform.startswith("win"):
            app_name, app_cmd = "Калькулятор Windows", "calc"
        else:
            app_name, app_cmd = "Калькулятор Linux", "xcalc"
            for candidate in (
                "gnome-calculator",
                "kcalc",
                "galculator",
                "xcalc",
                "firefox",
            ):
                if shutil.which(candidate):
                    app_cmd = candidate
                    break
        defaults = [
            CommandFactory.create(
                "Открыть папку проекта",
                CommandType.OPEN_FOLDER,
                str(project_dir),
            ),
            CommandFactory.create(
                "Открыть ЭИОС СФУ",
                CommandType.OPEN_URL,
                "https://e.sfu-kras.ru/",
            ),
            CommandFactory.create(
                app_name,
                CommandType.LAUNCH_APP,
                app_cmd,
            ),
            CommandFactory.create(
                "Напоминание (5 сек)",
                CommandType.REMINDER,
                "5: Время блеснуть на защите курсового!",
            ),
            CommandFactory.create(
                "Заблокировать экран",
                CommandType.LOCK_PC,
                "",
            ),
            CommandFactory.create(
                "Спать (выключить ПК)",
                CommandType.SHUTDOWN,
                "30",
            ),
        ]
        for cmd in defaults:
            try:
                self.add_command(cmd)
            except ValueError:
                continue

    def save(self) -> None:
        """Сохраняет список команд в JSON-файл."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = [cmd.to_dict() for cmd in self._commands]
        self._path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load(self) -> None:
        """Загружает команды из JSON-файла с помощью CommandFactory."""
        self._commands.clear()
        if not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            for item in raw:
                self._commands.append(CommandFactory.from_dict(item))
        except (OSError, ValueError, KeyError, TypeError):
            self._commands.clear()
