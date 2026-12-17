"""Диалоговые окна создания и выполнения пользовательских команд."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from core.command_types import CommandType
from core.commands import CommandFactory, ShutdownCommand
from core.storage import CommandManager


class CreateCommandDialog(QDialog):
    """Окно создания новой пользовательской команды помощника."""

    def __init__(self, manager: CommandManager, parent=None) -> None:
        super().__init__(parent)
        self._manager = manager
        self.setWindowTitle("Создание команды — Соник")
        self.setMinimumWidth(460)
        self._build_ui()
        self._on_type_changed()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Например: Открыть курсовую")
        form.addRow("Название:", self.name_edit)

        self.type_combo = QComboBox()
        for cmd_type in CommandType:
            self.type_combo.addItem(cmd_type.label, cmd_type)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        form.addRow("Тип команды:", self.type_combo)

        option_row = QHBoxLayout()
        self.option_edit = QLineEdit()
        self.browse_btn = QPushButton("Обзор...")
        self.browse_btn.clicked.connect(self._on_browse)
        option_row.addWidget(self.option_edit)
        option_row.addWidget(self.browse_btn)

        self.option_label = QLabel("Путь:")
        form.addRow(self.option_label, option_row)
        root.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch()
        save_btn = QPushButton("Сохранить")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        root.addLayout(buttons)

    def _selected_type(self) -> CommandType:
        return self.type_combo.currentData()

    def _on_type_changed(self) -> None:
        cmd_type = self._selected_type()
        if cmd_type == CommandType.OPEN_FOLDER:
            self.option_label.setText("Папка:")
            self.option_edit.setPlaceholderText("Выберите путь к папке")
            self.option_edit.setText("")
            self.browse_btn.show()
        elif cmd_type == CommandType.OPEN_FILE:
            self.option_label.setText("Файл:")
            self.option_edit.setPlaceholderText("Выберите путь к файлу")
            self.option_edit.setText("")
            self.browse_btn.show()
        elif cmd_type == CommandType.SHUTDOWN:
            self.option_label.setText("Задержка (сек):")
            self.option_edit.setPlaceholderText("От 5 до 3600 секунд")
            self.option_edit.setText("30")
            self.browse_btn.hide()
        else:
            self.option_label.setText("URL сайта:")
            self.option_edit.setPlaceholderText("https://example.com")
            self.option_edit.setText("")
            self.browse_btn.hide()

    def _on_browse(self) -> None:
        cmd_type = self._selected_type()
        if cmd_type == CommandType.OPEN_FOLDER:
            path = QFileDialog.getExistingDirectory(self, "Выберите папку")
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Выберите файл")
        if path:
            self.option_edit.setText(path)

    def _on_save(self) -> None:
        cmd = CommandFactory.create(
            name=self.name_edit.text(),
            command_type=self._selected_type(),
            option=self.option_edit.text(),
        )
        try:
            self._manager.add_command(cmd)
        except ValueError as err:
            QMessageBox.warning(self, "Ошибка", str(err))
            return
        self.accept()


class RunCommandDialog(QDialog):
    """Окно просмотра, запуска и удаления сохранённых команд."""

    command_executed = pyqtSignal(object)

    def __init__(self, manager: CommandManager, parent=None) -> None:
        super().__init__(parent)
        self._manager = manager
        self.setWindowTitle("Выполнение команды — Соник")
        self.setMinimumSize(480, 340)
        self._build_ui()
        self.reload_list()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(
            lambda _item: self._on_run()
        )
        root.addWidget(self.list_widget)

        buttons = QHBoxLayout()
        run_btn = QPushButton("Выполнить")
        run_btn.setDefault(True)
        run_btn.clicked.connect(self._on_run)

        del_btn = QPushButton("Удалить")
        del_btn.clicked.connect(self._on_delete)

        cancel_sd_btn = QPushButton("Отменить выключение")
        cancel_sd_btn.clicked.connect(self._on_cancel_shutdown)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)

        buttons.addWidget(run_btn)
        buttons.addWidget(del_btn)
        buttons.addWidget(cancel_sd_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        root.addLayout(buttons)

    def reload_list(self) -> None:
        """Перечитывает список команд из CommandManager."""
        self.list_widget.clear()
        for cmd in self._manager.get_commands():
            label = f"{cmd.name}  ({cmd.command_type.label})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, cmd.name)
            self.list_widget.addItem(item)

    def _selected_name(self) -> str:
        item = self.list_widget.currentItem()
        if item is None:
            return ""
        return str(item.data(Qt.ItemDataRole.UserRole))

    def _on_run(self) -> None:
        name = self._selected_name()
        if not name:
            QMessageBox.information(
                self, "Выбор команды", "Выберите команду из списка."
            )
            return
        cmd = self._manager.find_by_name(name)
        if cmd is None:
            return
        if cmd.command_type == CommandType.SHUTDOWN:
            reply = QMessageBox.question(
                self,
                "Подтверждение выключения",
                f"Вы действительно хотите выполнить «{cmd.name}»?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        try:
            message = self._manager.run_command(name)
        except (ValueError, KeyError, OSError) as err:
            QMessageBox.warning(self, "Ошибка выполнения", str(err))
            return
        self.command_executed.emit(cmd.command_type)
        QMessageBox.information(self, "Готово", message)

    def _on_delete(self) -> None:
        name = self._selected_name()
        if not name:
            return
        self._manager.remove_command(name)
        self.reload_list()

    def _on_cancel_shutdown(self) -> None:
        msg = ShutdownCommand.cancel_shutdown()
        QMessageBox.information(self, "Выключение", msg)
