"""Модульные тесты фабрики команд, валидации, JSON-хранилища и фраз."""

from pathlib import Path
import tempfile
import unittest

from core.command_types import CommandType
from core.commands import (
    CommandFactory,
    OpenFileCommand,
    OpenFolderCommand,
    OpenUrlCommand,
    ShutdownCommand,
)
from core.phrases import pick_action_phrase, pick_greeting, pick_joke
from core.storage import CommandManager, SettingsManager


class SonicAssistantTestCase(unittest.TestCase):
    """Проверка бизнес-логики и хранения данных помощника."""

    def test_factory_creates_expected_command_classes(self) -> None:
        self.assertIsInstance(
            CommandFactory.create("A", CommandType.OPEN_FOLDER, "."),
            OpenFolderCommand,
        )
        self.assertIsInstance(
            CommandFactory.create("B", CommandType.OPEN_FILE, "f.txt"),
            OpenFileCommand,
        )
        self.assertIsInstance(
            CommandFactory.create("C", CommandType.SHUTDOWN, "30"),
            ShutdownCommand,
        )
        self.assertIsInstance(
            CommandFactory.create("D", CommandType.OPEN_URL, "https://ya.ru"),
            OpenUrlCommand,
        )

    def test_command_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            CommandFactory.create("", CommandType.SHUTDOWN, "30").validate()
        with self.assertRaises(ValueError):
            CommandFactory.create(
                "Нет папки", CommandType.OPEN_FOLDER, "Z:/no_such_dir_999"
            ).validate()
        with self.assertRaises(ValueError):
            CommandFactory.create(
                "Нет файла", CommandType.OPEN_FILE, "Z:/no_such_file_999.txt"
            ).validate()
        with self.assertRaises(ValueError):
            CommandFactory.create(
                "Плохой URL", CommandType.OPEN_URL, "ftp://bad"
            ).validate()
        with self.assertRaises(ValueError):
            CommandFactory.create(
                "Быстрый стоп", CommandType.SHUTDOWN, "1"
            ).validate()

    def test_command_manager_persistence_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sample_file = tmp_dir / "note.txt"
            sample_file.write_text("ok", encoding="utf-8")

            store_path = tmp_dir / "commands.json"
            mgr = CommandManager(store_path)

            cmd_folder = CommandFactory.create(
                "Папка", CommandType.OPEN_FOLDER, str(tmp_dir)
            )
            cmd_file = CommandFactory.create(
                "Файл", CommandType.OPEN_FILE, str(sample_file)
            )
            mgr.add_command(cmd_folder)
            mgr.add_command(cmd_file)

            with self.assertRaises(ValueError):
                mgr.add_command(cmd_folder)

            # Перезагрузка с диска должна сохранить обе команды
            reloaded = CommandManager(store_path)
            self.assertEqual(len(reloaded.get_commands()), 2)
            self.assertTrue(reloaded.remove_command("Файл"))
            self.assertEqual(len(reloaded.get_commands()), 1)

    def test_settings_manager_save_reload_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "settings.json"
            sm = SettingsManager(cfg_path)
            self.assertEqual(sm.settings.name, "Соник")

            sm.settings.name = "Супер Соник"
            sm.settings.jokes_enabled = False
            sm.settings.pos_x = 320
            sm.save()

            sm2 = SettingsManager(cfg_path)
            self.assertEqual(sm2.settings.name, "Супер Соник")
            self.assertFalse(sm2.settings.jokes_enabled)
            self.assertEqual(sm2.settings.pos_x, 320)

            sm2.reset_defaults()
            self.assertEqual(sm2.settings.name, "Соник")
            self.assertTrue(sm2.settings.jokes_enabled)

    def test_phrases_non_empty(self) -> None:
        self.assertTrue(bool(pick_greeting()))
        self.assertTrue(bool(pick_joke()))
        for cmd_type in CommandType:
            self.assertTrue(bool(pick_action_phrase(cmd_type)))


if __name__ == "__main__":
    unittest.main()
