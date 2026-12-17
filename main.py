"""Точка входа десктопного помощника Соника (связка паттерна Observer)."""

from pathlib import Path
import sys
from typing import List

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

from core.command_types import CommandType
from core.commands import BaseCommand, ReminderCommand
from core.phrases import pick_action_phrase, pick_greeting
from core.storage import CommandManager, SettingsManager
from ui.character_widget import CharacterWidget
from ui.command_dialogs import CreateCommandDialog, RunCommandDialog
from ui.tray_manager import TrayIconManager


class DesktopAssistantApp:
    """Координатор, связывающий персонажа, окна команд и системный трей."""

    def __init__(self, qt_app: QApplication, base_dir: Path) -> None:
        self._qt_app = qt_app
        self._base_dir = base_dir
        self._qt_app.setQuitOnLastWindowClosed(False)
        self._active_timers: List[QTimer] = []

        data_dir = base_dir / "data"
        assets_dir = base_dir / "assets"

        self.settings_manager = SettingsManager(data_dir / "settings.json")
        self.command_manager = CommandManager(data_dir / "commands.json")
        self.command_manager.seed_defaults_if_empty(base_dir)

        self.character = CharacterWidget(
            settings_manager=self.settings_manager,
            default_image=assets_dir / "sonic.png",
            commands_provider=self.command_manager.get_commands,
        )
        self.tray = TrayIconManager(
            icon_path=assets_dir / "sonic_icon.png",
            parent=self._qt_app,
        )

        self._connect_signals()

    def _connect_signals(self) -> None:
        """Подписывает обработчики на сигналы персонажа и трея (Observer)."""
        self.character.create_requested.connect(self.open_create_dialog)
        self.character.run_requested.connect(self.open_run_dialog)
        self.character.quick_run_requested.connect(self.run_command_by_name)
        self.character.hide_requested.connect(self.hide_character)
        self.character.quit_requested.connect(self.quit_app)

        self.tray.toggle_requested.connect(self.toggle_character)
        self.tray.show_requested.connect(self.show_character)
        self.tray.hide_requested.connect(self.hide_character)
        self.tray.create_requested.connect(self.open_create_dialog)
        self.tray.run_requested.connect(self.open_run_dialog)
        self.tray.quit_requested.connect(self.quit_app)

    def start(self) -> int:
        """Показывает Соника, иконку в трее и запускает цикл событий."""
        self.tray.show()
        self.character.show()
        self.character.say(pick_greeting(), duration_ms=5000, bounce=True)
        return self._qt_app.exec()

    def show_character(self) -> None:
        """Возвращает персонажа из трея на рабочий стол."""
        self.character.show()
        self.character.raise_()
        self.character.say("Я вернулся! Что запускаем?", duration_ms=3500)

    def hide_character(self) -> None:
        """Сворачивает персонажа в системный трей."""
        self.character.hide()
        self.tray.showMessage(
            "Соник в трее",
            "Помощник свернут в системный трей. Кликните по значку, "
            "чтобы вернуть его.",
        )

    def toggle_character(self) -> None:
        """Переключает видимость персонажа по левому клику в трее."""
        if self.character.isVisible():
            self.hide_character()
        else:
            self.show_character()

    def open_create_dialog(self) -> None:
        """Открывает модальное окно создания новой команды."""
        icon_path = self._base_dir / "assets" / "sonic_icon.png"
        dlg = CreateCommandDialog(
            self.command_manager, parent=None, icon_path=icon_path
        )
        if dlg.exec():
            self.character.say(
                "Новая команда сохранена! Можем запускать!",
                duration_ms=3500,
            )

    def open_run_dialog(self) -> None:
        """Открывает модальное окно выбора и выполнения команд."""
        icon_path = self._base_dir / "assets" / "sonic_icon.png"
        dlg = RunCommandDialog(
            self.command_manager, parent=None, icon_path=icon_path
        )
        dlg.command_executed.connect(self._on_command_executed)
        dlg.exec()

    def run_command_by_name(self, name: str) -> None:
        """Быстрый запуск команды по имени прямо из контекстного меню."""
        cmd = self.command_manager.find_by_name(name)
        if cmd is None:
            return
        if cmd.command_type in (CommandType.SHUTDOWN, CommandType.RESTART):
            reply = QMessageBox.question(
                None,
                "Подтверждение питания",
                f"Вы действительно хотите выполнить «{cmd.name}»?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        try:
            message = self.command_manager.run_command(name)
        except (ValueError, KeyError, OSError) as err:
            QMessageBox.warning(None, "Ошибка выполнения", str(err))
            return
        self._on_command_executed(cmd)
        if cmd.command_type in (CommandType.SHUTDOWN, CommandType.RESTART):
            QMessageBox.information(None, "Таймер запущен", message)

    def _schedule_reminder(self, cmd: ReminderCommand) -> None:
        """Запускает Qt-таймер для срабатывания напоминания Соника."""
        seconds, message = cmd.parse_reminder()
        timer = QTimer(self._qt_app)
        timer.setSingleShot(True)

        def on_fire() -> None:
            if not self.character.isVisible():
                self.character.show()
            self.character.raise_()
            self.character.say(
                f"⏰ Напоминание: {message}",
                duration_ms=7000,
                bounce=True,
                force=True,
            )
            if timer in self._active_timers:
                self._active_timers.remove(timer)

        timer.timeout.connect(on_fire)
        self._active_timers.append(timer)
        timer.start(seconds * 1000)

    def _on_command_executed(self, cmd: BaseCommand) -> None:
        """Реакция Соника на успешное выполнение пользовательской команды."""
        if isinstance(cmd, ReminderCommand):
            self._schedule_reminder(cmd)
        self.character.say(
            pick_action_phrase(cmd.command_type),
            duration_ms=4000,
            bounce=True,
        )

    def quit_app(self) -> None:
        """Корректно завершает работу приложения и убирает значок трея."""
        self.tray.hide()
        self._qt_app.quit()


def main() -> None:
    """Запускает графическое приложение PyQt6."""
    app = QApplication(sys.argv)
    base_dir = Path(__file__).resolve().parent
    assistant = DesktopAssistantApp(app, base_dir)
    sys.exit(assistant.start())


if __name__ == "__main__":
    main()
