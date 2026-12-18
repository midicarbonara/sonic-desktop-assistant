"""Модульные тесты ядра десктопного помощника Соника."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.command_types import CommandType
from core.commands import (
    CommandFactory,
    LaunchAppCommand,
    LockPcCommand,
    OpenFileCommand,
    OpenFolderCommand,
    OpenUrlCommand,
    ReminderCommand,
    RestartCommand,
    ShutdownCommand,
)
from core.phrases import (
    JOKE_PHRASES,
    pick_action_phrase,
    pick_greeting,
    pick_joke,
)
from core.storage import CommandManager, SettingsManager, clamp_scale


class SonicAssistantTestCase(unittest.TestCase):
    """Проверка фабрики команд, валидации, масштаба и JSON-хранилища."""

    def test_factory_creates_expected_command_classes(self) -> None:
        mapping = {
            CommandType.OPEN_FOLDER: (OpenFolderCommand, "."),
            CommandType.OPEN_FILE: (OpenFileCommand, "main.py"),
            CommandType.OPEN_URL: (OpenUrlCommand, "https://sfu-kras.ru"),
            CommandType.LAUNCH_APP: (LaunchAppCommand, "calc"),
            CommandType.REMINDER: (ReminderCommand, "5: Тест"),
            CommandType.LOCK_PC: (LockPcCommand, ""),
            CommandType.RESTART: (RestartCommand, "60"),
            CommandType.SHUTDOWN: (ShutdownCommand, "45"),
        }
        for cmd_type, (expected_cls, opt) in mapping.items():
            cmd = CommandFactory.create("Тест", cmd_type, opt)
            self.assertIsInstance(cmd, expected_cls)

    def test_command_validation_errors(self) -> None:
        bad_folder = CommandFactory.create(
            "Нет папки", CommandType.OPEN_FOLDER, "Z:/not/exists/dir_999"
        )
        with self.assertRaises(ValueError):
            bad_folder.validate()

        bad_delay = CommandFactory.create(
            "Слишком быстро", CommandType.SHUTDOWN, "1"
        )
        with self.assertRaises(ValueError):
            bad_delay.validate()

        bad_url = CommandFactory.create(
            "Плохой адрес", CommandType.OPEN_URL, "ftp://example.com"
        )
        with self.assertRaises(ValueError):
            bad_url.validate()

        bad_reminder = CommandFactory.create(
            "Плохой таймер", CommandType.REMINDER, "abc: тест"
        )
        with self.assertRaises(ValueError):
            bad_reminder.validate()

        ok_reminder = CommandFactory.create(
            "Перерыв", CommandType.REMINDER, "10: Пора отдохнуть!"
        )
        self.assertEqual(ok_reminder.parse_reminder(), (10, "Пора отдохнуть!"))

    def test_command_manager_persistence_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mgr = CommandManager(tmp_path / "commands.json")

            folder_cmd = CommandFactory.create(
                "Рабочая папка", CommandType.OPEN_FOLDER, str(tmp_path)
            )
            app_cmd = CommandFactory.create(
                "Калькулятор", CommandType.LAUNCH_APP, "calc"
            )
            mgr.add_command(folder_cmd)
            mgr.add_command(app_cmd)

            with self.assertRaises(ValueError):
                mgr.add_command(
                    CommandFactory.create(
                        "рабочая папка",
                        CommandType.OPEN_FOLDER,
                        str(tmp_path),
                    )
                )

            reloaded = CommandManager(tmp_path / "commands.json")
            self.assertEqual(len(reloaded.get_commands()), 2)
            self.assertIsNotNone(reloaded.find_by_name("Калькулятор"))
            self.assertTrue(reloaded.remove_command("Рабочая папка"))
            self.assertEqual(len(reloaded.get_commands()), 1)

    def test_settings_manager_save_reload_and_scale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "settings.json"
            mgr = SettingsManager(cfg)
            mgr.settings.name = "Супер Соник"
            mgr.settings.jokes_enabled = False
            mgr.settings.pos_x = 320
            mgr.settings.scale = 2.5
            mgr.save()

            loaded = SettingsManager(cfg)
            self.assertEqual(loaded.settings.name, "Супер Соник")
            self.assertFalse(loaded.settings.jokes_enabled)
            self.assertEqual(loaded.settings.pos_x, 320)
            self.assertEqual(loaded.settings.scale, clamp_scale(2.5))

            loaded.reset_defaults()
            self.assertEqual(loaded.settings.name, "Шэдоу")
            self.assertEqual(loaded.settings.scale, 1.0)
            self.assertTrue(loaded.settings.jokes_enabled)

    def test_phrases_non_empty(self) -> None:
        self.assertTrue(pick_greeting())
        self.assertGreaterEqual(len(JOKE_PHRASES), 50)
        drawn = {pick_joke() for _ in range(len(JOKE_PHRASES))}
        self.assertEqual(len(drawn), len(JOKE_PHRASES))
        for cmd_type in CommandType:
            self.assertTrue(pick_action_phrase(cmd_type))

    def test_linux_command_execution_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder_cmd = CommandFactory.create(
                "Папка", CommandType.OPEN_FOLDER, tmp
            )
            sd_cmd = CommandFactory.create(
                "Выкл", CommandType.SHUTDOWN, "30"
            )
            rs_cmd = CommandFactory.create(
                "Рестарт", CommandType.RESTART, "90"
            )
            lock_cmd = CommandFactory.create(
                "Блок", CommandType.LOCK_PC, ""
            )

            with patch("core.commands.sys.platform", "linux"), patch(
                "core.commands.subprocess.Popen"
            ) as mock_popen, patch(
                "core.commands.subprocess.run"
            ) as mock_run, patch(
                "core.commands.shutil.which",
                side_effect=lambda name: "/usr/bin/loginctl"
                if name == "loginctl"
                else None,
            ):
                folder_cmd.execute()
                mock_popen.assert_any_call(["xdg-open", tmp])

                lock_cmd.execute()
                mock_popen.assert_any_call(["loginctl", "lock-session"])

                sd_cmd.execute()
                mock_run.assert_any_call(["shutdown", "-h", "+1"], check=True)

                rs_cmd.execute()
                mock_run.assert_any_call(["shutdown", "-r", "+2"], check=True)

                ShutdownCommand.cancel_shutdown()
                mock_run.assert_any_call(["shutdown", "-c"], check=False)


if __name__ == "__main__":
    unittest.main()
