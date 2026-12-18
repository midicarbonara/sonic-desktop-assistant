"""Точка входа десктопного помощника Соника (связка Observer + ИИ-чат)."""

import os
from pathlib import Path
import sys
from typing import List, Optional

from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication, QInputDialog, QLineEdit, QMessageBox

from core.ai_client import SonicAIClient
from core.command_types import CommandType
from core.commands import BaseCommand, ReminderCommand
from core.phrases import pick_action_phrase, pick_greeting
from core.storage import CommandManager, SettingsManager
from ui.character_widget import CharacterWidget
from ui.command_dialogs import CreateCommandDialog, RunCommandDialog
from ui.tray_manager import TrayIconManager


class _AIWorker(QThread):
    """Фоновый поток запроса к ProxyAPI, чтобы интерфейс не зависал."""

    reply_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, client: SonicAIClient, prompt: str) -> None:
        super().__init__()
        self._client = client
        self._prompt = prompt

    def run(self) -> None:
        try:
            answer = self._client.ask(self._prompt)
            self.reply_ready.emit(answer)
        except Exception as err:
            self.error_occurred.emit(str(err))


class DesktopAssistantApp:
    """Координатор, связывающий персонажа, ИИ-чат, команды и системный трей."""

    def __init__(self, qt_app: QApplication, base_dir: Path) -> None:
        self._qt_app = qt_app
        self._base_dir = base_dir
        self._qt_app.setQuitOnLastWindowClosed(False)
        self._active_timers: List[QTimer] = []
        self._ai_worker: Optional[_AIWorker] = None

        data_dir = base_dir / "data"
        assets_dir = base_dir / "assets"

        self.settings_manager = SettingsManager(data_dir / "settings.json")
        self.command_manager = CommandManager(data_dir / "commands.json")
        self.command_manager.seed_defaults_if_empty(base_dir)

        cfg = self.settings_manager.settings
        self.ai_client = SonicAIClient(
            api_key=cfg.api_key,
            base_url=cfg.api_base_url,
            model=cfg.api_model,
        )

        self.character = CharacterWidget(
            settings_manager=self.settings_manager,
            default_image=assets_dir / "shadow.png",
            commands_provider=self.command_manager.get_commands,
        )
        self.tray = TrayIconManager(
            icon_path=assets_dir / "shadow_icon.png",
            parent=self._qt_app,
        )

        self._connect_signals()

    def _connect_signals(self) -> None:
        """Подписывает обработчики на сигналы персонажа и трея (Observer)."""
        self.character.create_requested.connect(self.open_create_dialog)
        self.character.run_requested.connect(self.open_run_dialog)
        self.character.quick_run_requested.connect(self.run_command_by_name)
        self.character.ai_prompt_submitted.connect(self.ask_sonic_ai)
        self.character.ai_clear_requested.connect(self.clear_ai_history)
        self.character.ai_config_requested.connect(self.configure_ai_key)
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

    def ask_sonic_ai(self, prompt: str) -> None:
        """Запускает асинхронный запрос к ИИ от имени Соника."""
        if self._ai_worker is not None and self._ai_worker.isRunning():
            return
        self.character.set_chat_busy(True)
        self.character.say(
            "⚡ ХАОС-АНАЛИЗ ЗАПРОСА...",
            duration_ms=0,
            bounce=False,
            force=True,
        )
        worker = _AIWorker(self.ai_client, prompt)
        worker.reply_ready.connect(self._on_ai_reply)
        worker.error_occurred.connect(self._on_ai_error)
        self._ai_worker = worker
        worker.start()

    def _on_ai_reply(self, reply: str) -> None:
        self.character.set_chat_busy(False)
        self.character.say(
            reply, duration_ms=20000, bounce=True, force=True
        )

    def _on_ai_error(self, err_msg: str) -> None:
        self.character.set_chat_busy(False)
        self.character.say(
            f"Ой, сбой связи: {err_msg}",
            duration_ms=8000,
            bounce=False,
            force=True,
        )

    def clear_ai_history(self) -> None:
        """Сбрасывает контекст диалога с ИИ."""
        self.ai_client.clear_history()
        self.character.say(
            "Память чата очищена! О чём поболтаем?",
            duration_ms=3500,
            force=True,
        )

    def configure_ai_key(self) -> None:
        """Позволяет изменить API-ключ ProxyAPI и сохранить в settings.json."""
        new_key, ok = QInputDialog.getText(
            None,
            "Настройка ProxyAPI",
            "Введите API-ключ ProxyAPI (sk-...):",
            echo=QLineEdit.EchoMode.Password,
            text=self.settings_manager.settings.api_key,
        )
        if not ok:
            return
        self.settings_manager.settings.api_key = new_key.strip()
        self.settings_manager.save()
        cfg = self.settings_manager.settings
        self.ai_client.update_config(
            cfg.api_key, cfg.api_base_url, cfg.api_model
        )
        self.character.say(
            "API-ключ обновлён! Спрашивай что угодно!",
            duration_ms=3500,
            force=True,
        )

    def show_character(self) -> None:
        """Возвращает персонажа из трея на рабочий стол."""
        self.character.show()
        self.character.raise_()
        self.character.say("Я вернулся! Что запускаем?", duration_ms=3500)

    def hide_character(self) -> None:
        """Сворачивает персонажа в системный трей."""
        self.character.hide()
        self.tray.showMessage(
            "Шэдоу в трее",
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
        icon_path = self._base_dir / "assets" / "shadow_icon.png"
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
        icon_path = self._base_dir / "assets" / "shadow_icon.png"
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


def _configure_linux_qt_platform() -> None:
    """На Linux Wayland включает xcb (XWayland) для перемещения окна."""
    if (
        sys.platform.startswith("linux")
        and "QT_QPA_PLATFORM" not in os.environ
        and os.environ.get("WAYLAND_DISPLAY")
        and os.environ.get("DISPLAY")
    ):
        os.environ["QT_QPA_PLATFORM"] = "xcb"


def main() -> None:
    """Запускает графическое приложение PyQt6."""
    _configure_linux_qt_platform()
    app = QApplication(sys.argv)
    base_dir = Path(__file__).resolve().parent
    assistant = DesktopAssistantApp(app, base_dir)
    sys.exit(assistant.start())


if __name__ == "__main__":
    main()
