"""Стилизованные диалоговые окна создания и выполнения команд Соника."""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.command_types import CommandType
from core.commands import BaseCommand, CommandFactory, ShutdownCommand
from core.storage import CommandManager

DIALOG_QSS = (
    "QDialog {"
    "  background-color: #0B1220;"
    "  color: #F8FAFC;"
    "  font-family: 'Segoe UI';"
    "  font-size: 9.5pt;"
    "}"
    "QLabel { color: #E2E8F0; }"
    "QLabel#headerTitle {"
    "  color: #FFFFFF;"
    "  font-size: 13pt;"
    "  font-weight: 700;"
    "}"
    "QLabel#headerSub { color: #94A3B8; font-size: 9pt; }"
    "QLabel#fieldLabel {"
    "  color: #CBD5E1;"
    "  font-size: 9pt;"
    "  font-weight: 600;"
    "}"
    "QLabel#hintBox {"
    "  background-color: #0F1A30;"
    "  color: #93C5FD;"
    "  border: 1px solid #1E3A5F;"
    "  border-radius: 8px;"
    "  padding: 8px 12px;"
    "  font-size: 8.5pt;"
    "}"
    "QFrame#cardFrame {"
    "  background-color: #111C33;"
    "  border: 1px solid #223455;"
    "  border-radius: 12px;"
    "}"
    "QLineEdit, QComboBox {"
    "  background-color: #0B1220;"
    "  color: #F8FAFC;"
    "  border: 1.5px solid #263859;"
    "  border-radius: 8px;"
    "  padding: 8px 12px;"
    "  font-size: 9.5pt;"
    "}"
    "QLineEdit:focus, QComboBox:focus { border: 1.5px solid #38BDF8; }"
    "QComboBox::drop-down { border: none; width: 28px; }"
    "QComboBox QAbstractItemView {"
    "  background-color: #0F172A;"
    "  color: #F8FAFC;"
    "  border: 1px solid #334155;"
    "  selection-background-color: #2563EB;"
    "  selection-color: #FFFFFF;"
    "  padding: 4px;"
    "}"
    "QListWidget {"
    "  background-color: #111C33;"
    "  border: 1px solid #223455;"
    "  border-radius: 12px;"
    "  padding: 6px;"
    "  outline: 0;"
    "}"
    "QListWidget::item {"
    "  background-color: #0E172A;"
    "  border: 1px solid #1E293B;"
    "  border-radius: 10px;"
    "  margin: 4px 2px;"
    "}"
    "QListWidget::item:hover {"
    "  background-color: #162440;"
    "  border: 1px solid #334F7C;"
    "}"
    "QListWidget::item:selected {"
    "  background-color: #172B4D;"
    "  border: 1.5px solid #38BDF8;"
    "}"
    "QPushButton {"
    "  background-color: #1E293B;"
    "  color: #F8FAFC;"
    "  border: 1px solid #334155;"
    "  border-radius: 8px;"
    "  padding: 8px 16px;"
    "  font-weight: 600;"
    "}"
    "QPushButton:hover { background-color: #283548; }"
    "QPushButton#primaryBtn {"
    "  background-color: #2563EB;"
    "  color: #FFFFFF;"
    "  border: 1px solid #3B82F6;"
    "}"
    "QPushButton#primaryBtn:hover { background-color: #1D4ED8; }"
    "QPushButton#dangerBtn {"
    "  background-color: #3B1822;"
    "  color: #FCA5A5;"
    "  border: 1px solid #7F1D1D;"
    "}"
    "QPushButton#dangerBtn:hover {"
    "  background-color: #991B1B;"
    "  color: #FFFFFF;"
    "}"
    "QPushButton#warnBtn {"
    "  background-color: #3B280D;"
    "  color: #FCD34D;"
    "  border: 1px solid #92400E;"
    "}"
    "QPushButton#warnBtn:hover {"
    "  background-color: #B45309;"
    "  color: #FFFFFF;"
    "}"
    "QPushButton#ghostBtn {"
    "  background-color: transparent;"
    "  color: #94A3B8;"
    "  border: 1px solid #263859;"
    "}"
    "QPushButton#ghostBtn:hover {"
    "  background-color: #162238;"
    "  color: #F8FAFC;"
    "}"
)

BADGE_STYLES = {
    CommandType.OPEN_FOLDER: ("ПАПКА", "#1E3A8A", "#93C5FD", "#2563EB"),
    CommandType.OPEN_FILE: ("ФАЙЛ", "#064E3B", "#6EE7B7", "#059669"),
    CommandType.OPEN_URL: ("САЙТ", "#4C1D95", "#C4B5FD", "#7C3AED"),
    CommandType.LAUNCH_APP: ("ПРОГРАММА", "#155E75", "#67E8F9", "#0891B2"),
    CommandType.REMINDER: ("ТАЙМЕР", "#78350F", "#FDE68A", "#D97706"),
    CommandType.LOCK_PC: ("ЭКРАН", "#334155", "#E2E8F0", "#64748B"),
    CommandType.RESTART: ("РЕСТАРТ", "#7C2D12", "#FDBA74", "#EA580C"),
    CommandType.SHUTDOWN: ("ПИТАНИЕ", "#7F1D1D", "#FCA5A5", "#DC2626"),
}


def _center_dialog(dialog: QDialog) -> None:
    """Размещает диалоговое окно ровно по центру основного экрана."""
    screen = QApplication.primaryScreen()
    if screen is None:
        return
    area = screen.availableGeometry()
    dialog.adjustSize()
    pos_x = area.center().x() - dialog.width() // 2
    pos_y = area.center().y() - dialog.height() // 2
    dialog.move(pos_x, pos_y)


def _build_header(
    title: str,
    subtitle: str,
    icon_path: Optional[Path] = None,
) -> QWidget:
    """Создаёт верхний заголовок диалога с аватаром Соника."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 4)
    row.setSpacing(12)

    badge = QLabel()
    badge.setFixedSize(44, 44)
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge.setStyleSheet(
        "background-color: #162544;"
        "border: 1.5px solid #38BDF8;"
        "border-radius: 22px;"
        "color: #38BDF8;"
        "font-size: 16pt;"
    )
    if icon_path is not None and icon_path.is_file():
        pix = QPixmap(str(icon_path)).scaled(
            32,
            32,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        badge.setPixmap(pix)
    else:
        badge.setText("⚡")
    row.addWidget(badge)

    text_col = QVBoxLayout()
    text_col.setSpacing(2)
    lbl_title = QLabel(title)
    lbl_title.setObjectName("headerTitle")
    lbl_sub = QLabel(subtitle)
    lbl_sub.setObjectName("headerSub")
    text_col.addWidget(lbl_title)
    text_col.addWidget(lbl_sub)
    row.addLayout(text_col, stretch=1)
    return box


def _format_card_detail(cmd: BaseCommand) -> str:
    """Форматирует подпись параметра для карточки команды."""
    if cmd.command_type == CommandType.SHUTDOWN:
        return f"Таймер выключения: {cmd.option or '30'} сек."
    if cmd.command_type == CommandType.RESTART:
        return f"Таймер перезагрузки: {cmd.option or '30'} сек."
    if cmd.command_type == CommandType.LOCK_PC:
        return "Мгновенная блокировка экрана Windows"
    if cmd.command_type == CommandType.REMINDER:
        return f"Напоминание: {cmd.option}"
    detail = cmd.option
    if len(detail) > 58:
        detail = "..." + detail[-55:]
    return detail


def _make_command_card(cmd: BaseCommand) -> QWidget:
    """Создаёт карточку команды с цветным бейджем типа и описанием."""
    card = QWidget()
    card.setStyleSheet("background: transparent;")
    row = QHBoxLayout(card)
    row.setContentsMargins(12, 10, 12, 10)
    row.setSpacing(12)

    tag, bg_col, fg_col, brd_col = BADGE_STYLES[cmd.command_type]
    pill = QLabel(tag)
    pill.setFixedSize(88, 26)
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pill.setStyleSheet(
        f"background-color: {bg_col};"
        f"color: {fg_col};"
        f"border: 1px solid {brd_col};"
        "border-radius: 13px;"
        "font-size: 7.5pt;"
        "font-weight: 700;"
    )
    row.addWidget(pill)

    info = QVBoxLayout()
    info.setSpacing(2)
    title = QLabel(cmd.name)
    title.setStyleSheet(
        "color: #F8FAFC; font-size: 10pt; font-weight: 700;"
    )
    sub = QLabel(_format_card_detail(cmd))
    sub.setStyleSheet("color: #94A3B8; font-size: 8.5pt;")
    info.addWidget(title)
    info.addWidget(sub)
    row.addLayout(info, stretch=1)
    return card


class CreateCommandDialog(QDialog):
    """Стилизованное окно создания новой пользовательской команды."""

    def __init__(
        self,
        manager: CommandManager,
        parent=None,
        icon_path: Optional[Path] = None,
    ) -> None:
        super().__init__(parent)
        self._manager = manager
        self._icon_path = icon_path
        self.setWindowTitle("Новая команда — Соник")
        if icon_path is not None and icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumWidth(530)
        self.setStyleSheet(DIALOG_QSS)
        self._build_ui()
        self._on_type_changed()
        _center_dialog(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        root.addWidget(
            _build_header(
                "Создание новой команды",
                "Доступно 8 типов действий: файлы, сайты, программы и питание",
                self._icon_path,
            )
        )

        card = QFrame()
        card.setObjectName("cardFrame")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(10)

        lbl_name = QLabel("Название команды")
        lbl_name.setObjectName("fieldLabel")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Например: Открыть курсовую")
        card_layout.addWidget(lbl_name)
        card_layout.addWidget(self.name_edit)

        lbl_type = QLabel("Тип действия")
        lbl_type.setObjectName("fieldLabel")
        self.type_combo = QComboBox()
        for cmd_type in CommandType:
            self.type_combo.addItem(cmd_type.label, cmd_type)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        card_layout.addWidget(lbl_type)
        card_layout.addWidget(self.type_combo)

        self.option_label = QLabel("Путь к папке")
        self.option_label.setObjectName("fieldLabel")
        card_layout.addWidget(self.option_label)

        option_row = QHBoxLayout()
        option_row.setSpacing(8)
        self.option_edit = QLineEdit()
        self.browse_btn = QPushButton("Обзор...")
        self.browse_btn.setFixedWidth(104)
        self.browse_btn.clicked.connect(self._on_browse)
        option_row.addWidget(self.option_edit, stretch=1)
        option_row.addWidget(self.browse_btn)
        card_layout.addLayout(option_row)

        self.hint_label = QLabel()
        self.hint_label.setObjectName("hintBox")
        self.hint_label.setWordWrap(True)
        card_layout.addWidget(self.hint_label)

        root.addWidget(card)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel_btn = QPushButton("Отмена")
        cancel_btn.setObjectName("ghostBtn")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Сохранить команду")
        save_btn.setObjectName("primaryBtn")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        root.addLayout(buttons)

    def _selected_type(self) -> CommandType:
        return self.type_combo.currentData()

    def _on_type_changed(self) -> None:
        cmd_type = self._selected_type()
        self.option_label.show()
        self.option_edit.show()
        if cmd_type == CommandType.OPEN_FOLDER:
            self.option_label.setText("Путь к папке")
            self.option_edit.setPlaceholderText("Выберите каталог на диске")
            self.option_edit.setText("")
            self.browse_btn.show()
            self.hint_label.setText(
                "Откроет выбранную папку в Проводнике Windows одним кликом."
            )
        elif cmd_type == CommandType.OPEN_FILE:
            self.option_label.setText("Путь к файлу")
            self.option_edit.setPlaceholderText("Выберите документ или файл")
            self.option_edit.setText("")
            self.browse_btn.show()
            self.hint_label.setText(
                "Откроет файл в программе по умолчанию (Word, PDF, код и др.)."
            )
        elif cmd_type == CommandType.OPEN_URL:
            self.option_label.setText("Адрес сайта (URL)")
            self.option_edit.setPlaceholderText("https://e.sfu-kras.ru/")
            self.option_edit.setText("")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Откроет указанную страницу в основном браузере."
            )
        elif cmd_type == CommandType.LAUNCH_APP:
            self.option_label.setText("Программа или путь к .exe")
            self.option_edit.setPlaceholderText(
                "Например: calc, notepad, mspaint или путь к .exe"
            )
            self.option_edit.setText("")
            self.browse_btn.show()
            self.hint_label.setText(
                "Запустит системную утилиту (calc, notepad) или любой .exe."
            )
        elif cmd_type == CommandType.REMINDER:
            self.option_label.setText("Время и текст (сек: сообщение)")
            self.option_edit.setPlaceholderText("10: Пора сделать перерыв!")
            self.option_edit.setText("5: Пора на защиту!")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Через заданное число секунд Соник подпрыгнет и выведет "
                "твоё напоминание прямо поверх всех окон."
            )
        elif cmd_type == CommandType.LOCK_PC:
            self.option_label.hide()
            self.option_edit.setText("")
            self.option_edit.hide()
            self.browse_btn.hide()
            self.hint_label.setText(
                "Мгновенно заблокирует экран Windows (аналог Win+L)."
            )
        elif cmd_type == CommandType.RESTART:
            self.option_label.setText("Задержка перезагрузки (секунд)")
            self.option_edit.setPlaceholderText("От 5 до 3600 секунд")
            self.option_edit.setText("30")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Запланирует перезагрузку ПК после подтверждения. "
                "Таймер всегда можно отменить."
            )
        else:
            self.option_label.setText("Задержка выключения (секунд)")
            self.option_edit.setPlaceholderText("От 5 до 3600 секунд")
            self.option_edit.setText("30")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Запланирует безопасное выключение ПК после подтверждения. "
                "Таймер всегда можно отменить."
            )

    def _on_browse(self) -> None:
        cmd_type = self._selected_type()
        if cmd_type == CommandType.OPEN_FOLDER:
            path = QFileDialog.getExistingDirectory(self, "Выберите папку")
        elif cmd_type == CommandType.LAUNCH_APP:
            path, _ = QFileDialog.getOpenFileName(
                self, "Выберите программу", "", "Программы (*.exe);;Все (*.*)"
            )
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
            QMessageBox.warning(self, "Ошибка проверки", str(err))
            return
        self.accept()


class RunCommandDialog(QDialog):
    """Стилизованное окно карточек команд с поиском, запуском и удалением."""

    command_executed = pyqtSignal(object)

    def __init__(
        self,
        manager: CommandManager,
        parent=None,
        icon_path: Optional[Path] = None,
    ) -> None:
        super().__init__(parent)
        self._manager = manager
        self._icon_path = icon_path
        self.setWindowTitle("Команды помощника — Соник")
        if icon_path is not None and icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumSize(600, 460)
        self.setStyleSheet(DIALOG_QSS)
        self._build_ui()
        self.reload_list()
        _center_dialog(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            _build_header(
                "Управление командами",
                "Двойной клик по карточке сразу запускает выбранное действие",
                self._icon_path,
            )
        )

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Поиск команды по названию, типу или пути..."
        )
        self.search_edit.textChanged.connect(self.reload_list)
        root.addWidget(self.search_edit)

        self.list_widget = QListWidget()
        self.list_widget.setSpacing(2)
        self.list_widget.itemDoubleClicked.connect(
            lambda _item: self._on_run()
        )
        root.addWidget(self.list_widget, stretch=1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)

        run_btn = QPushButton("▶  Выполнить")
        run_btn.setObjectName("primaryBtn")
        run_btn.setDefault(True)
        run_btn.clicked.connect(self._on_run)

        del_btn = QPushButton("Удалить")
        del_btn.setObjectName("dangerBtn")
        del_btn.clicked.connect(self._on_delete)

        cancel_sd_btn = QPushButton("Отменить выкл.")
        cancel_sd_btn.setObjectName("warnBtn")
        cancel_sd_btn.clicked.connect(self._on_cancel_shutdown)

        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("ghostBtn")
        close_btn.clicked.connect(self.accept)

        buttons.addWidget(run_btn)
        buttons.addWidget(del_btn)
        buttons.addWidget(cancel_sd_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        root.addLayout(buttons)

    def reload_list(self) -> None:
        """Перечитывает и фильтрует карточки команд из CommandManager."""
        query = self.search_edit.text().strip().lower()
        self.list_widget.clear()
        for cmd in self._manager.get_commands():
            haystack = f"{cmd.name} {cmd.option} {cmd.command_type.label}"
            if query and query not in haystack.lower():
                continue
            item = QListWidgetItem(self.list_widget)
            item.setData(Qt.ItemDataRole.UserRole, cmd.name)
            item.setSizeHint(QSize(0, 62))
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, _make_command_card(cmd))
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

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
        if cmd.command_type in (CommandType.SHUTDOWN, CommandType.RESTART):
            reply = QMessageBox.question(
                self,
                "Подтверждение питания",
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
        self.command_executed.emit(cmd)
        if cmd.command_type in (CommandType.SHUTDOWN, CommandType.RESTART):
            QMessageBox.information(self, "Таймер запущен", message)
        else:
            self.accept()

    def _on_delete(self) -> None:
        name = self._selected_name()
        if not name:
            return
        self._manager.remove_command(name)
        self.reload_list()

    def _on_cancel_shutdown(self) -> None:
        msg = ShutdownCommand.cancel_shutdown()
        QMessageBox.information(self, "Выключение", msg)
