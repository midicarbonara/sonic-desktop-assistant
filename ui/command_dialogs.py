"""Ретро 16-bit пиксельные окна создания и выполнения команд Соника."""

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

RETRO_FONT = (
    "'Consolas', 'DejaVu Sans Mono', 'Ubuntu Mono', 'Courier New', monospace"
)

DIALOG_QSS = (
    "QDialog {"
    "  background-color: #090912;"
    "  color: #F8FAFC;"
    f"  font-family: {RETRO_FONT};"
    "  font-size: 9.5pt;"
    "}"
    "QLabel { color: #E2E8F0; }"
    "QLabel#headerTitle {"
    "  color: #FACC15;"
    "  font-size: 13pt;"
    "  font-weight: 700;"
    "}"
    "QLabel#headerSub { color: #FCA5A5; font-size: 8.5pt; }"
    "QLabel#fieldLabel {"
    "  color: #EF4444;"
    "  font-size: 9pt;"
    "  font-weight: 700;"
    "}"
    "QLabel#hintBox {"
    "  background-color: #160D16;"
    "  color: #FDE68A;"
    "  border: 2px solid #7F1D1D;"
    "  border-radius: 2px;"
    "  padding: 8px 10px;"
    "  font-size: 8.5pt;"
    "}"
    "QFrame#cardFrame {"
    "  background-color: #120F1C;"
    "  border: 2px solid #EF4444;"
    "  border-radius: 2px;"
    "}"
    "QLineEdit, QComboBox {"
    "  background-color: #07070E;"
    "  color: #F8FAFC;"
    "  border: 2px solid #991B1B;"
    "  border-radius: 2px;"
    "  padding: 7px 10px;"
    "  font-size: 9.5pt;"
    "  font-weight: 700;"
    "}"
    "QLineEdit:focus, QComboBox:focus { border: 2px solid #FACC15; }"
    "QComboBox::drop-down { border: none; width: 28px; }"
    "QComboBox QAbstractItemView {"
    "  background-color: #090912;"
    "  color: #F8FAFC;"
    "  border: 2px solid #EF4444;"
    "  selection-background-color: #991B1B;"
    "  selection-color: #FACC15;"
    "  padding: 4px;"
    "}"
    "QListWidget {"
    "  background-color: #120F1C;"
    "  border: 2px solid #EF4444;"
    "  border-radius: 2px;"
    "  padding: 6px;"
    "  outline: 0;"
    "}"
    "QListWidget::item {"
    "  background-color: #090912;"
    "  border: 2px solid #3B1822;"
    "  border-radius: 2px;"
    "  margin: 4px 2px;"
    "}"
    "QListWidget::item:hover {"
    "  background-color: #24101B;"
    "  border: 2px solid #EF4444;"
    "}"
    "QListWidget::item:selected {"
    "  background-color: #3B1219;"
    "  border: 2px solid #FACC15;"
    "}"
    "QPushButton {"
    "  background-color: #1C1626;"
    "  color: #F8FAFC;"
    "  border: 2px solid #EF4444;"
    "  border-radius: 2px;"
    "  padding: 7px 14px;"
    "  font-weight: 700;"
    "}"
    "QPushButton:hover { background-color: #991B1B; color: #FACC15; }"
    "QPushButton#primaryBtn {"
    "  background-color: #991B1B;"
    "  color: #FACC15;"
    "  border: 2px solid #FACC15;"
    "}"
    "QPushButton#primaryBtn:hover { background-color: #DC2626; color: #FFF; }"
    "QPushButton#dangerBtn {"
    "  background-color: #35090D;"
    "  color: #FCA5A5;"
    "  border: 2px solid #EF4444;"
    "}"
    "QPushButton#dangerBtn:hover { background-color: #B91C1C; color: #FFF; }"
    "QPushButton#warnBtn {"
    "  background-color: #3B1F06;"
    "  color: #FDE68A;"
    "  border: 2px solid #F59E0B;"
    "}"
    "QPushButton#warnBtn:hover { background-color: #B45309; color: #FFF; }"
    "QPushButton#ghostBtn {"
    "  background-color: #090912;"
    "  color: #CBD5E1;"
    "  border: 2px solid #3F3F46;"
    "}"
    "QPushButton#ghostBtn:hover { border: 2px solid #EF4444; color: #FFF; }"
)

BADGE_STYLES = {
    CommandType.OPEN_FOLDER: ("ПАПКА", "#1E3A8A", "#93C5FD", "#38BDF8"),
    CommandType.OPEN_FILE: ("ФАЙЛ", "#064E3B", "#6EE7B7", "#22C55E"),
    CommandType.OPEN_URL: ("САЙТ", "#4C1D95", "#DDD6FE", "#A855F7"),
    CommandType.LAUNCH_APP: ("ПРОГ", "#155E75", "#67E8F9", "#06B6D4"),
    CommandType.REMINDER: ("ТАЙМЕР", "#78350F", "#FDE68A", "#FACC15"),
    CommandType.LOCK_PC: ("ЭКРАН", "#1E293B", "#E2E8F0", "#94A3B8"),
    CommandType.RESTART: ("РЕСТАРТ", "#7C2D12", "#FDBA74", "#F97316"),
    CommandType.SHUTDOWN: ("ПИТАНИЕ", "#7F1D1D", "#FCA5A5", "#EF4444"),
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
    """Создаёт ретро-аркадную шапку диалога с пиксельным Соником."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 4)
    row.setSpacing(12)

    badge = QLabel()
    badge.setFixedSize(48, 48)
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge.setStyleSheet(
        "background-color: #121A3B;"
        "border: 2px solid #FACC15;"
        "border-radius: 2px;"
        "color: #FACC15;"
        "font-size: 16pt;"
    )
    if icon_path is not None and icon_path.is_file():
        pix = QPixmap(str(icon_path)).scaled(
            40,
            40,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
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
        return f"ТАЙМЕР ВЫКЛ: {cmd.option or '30'} СЕК."
    if cmd.command_type == CommandType.RESTART:
        return f"ТАЙМЕР РЕСТАРТА: {cmd.option or '30'} СЕК."
    if cmd.command_type == CommandType.LOCK_PC:
        return "МГНОВЕННАЯ БЛОКИРОВКА ЭКРАНА ОС"
    if cmd.command_type == CommandType.REMINDER:
        return f"НАПОМИНАНИЕ: {cmd.option}"
    detail = cmd.option
    if len(detail) > 54:
        detail = "..." + detail[-51:]
    return detail


def _make_command_card(cmd: BaseCommand) -> QWidget:
    """Создаёт ретро-карточку команды с пиксельным бейджем типа."""
    card = QWidget()
    card.setStyleSheet("background: transparent;")
    row = QHBoxLayout(card)
    row.setContentsMargins(10, 8, 10, 8)
    row.setSpacing(12)

    tag, bg_col, fg_col, brd_col = BADGE_STYLES[cmd.command_type]
    pill = QLabel(f"[{tag}]")
    pill.setFixedSize(92, 26)
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pill.setStyleSheet(
        f"background-color: {bg_col};"
        f"color: {fg_col};"
        f"border: 2px solid {brd_col};"
        "border-radius: 1px;"
        "font-size: 8pt;"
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
    sub.setStyleSheet("color: #93C5FD; font-size: 8.5pt;")
    info.addWidget(title)
    info.addWidget(sub)
    row.addLayout(info, stretch=1)
    return card


class CreateCommandDialog(QDialog):
    """Ретро 16-bit окно создания новой пользовательской команды."""

    def __init__(
        self,
        manager: CommandManager,
        parent=None,
        icon_path: Optional[Path] = None,
    ) -> None:
        super().__init__(parent)
        self._manager = manager
        self._icon_path = icon_path
        self.setWindowTitle("НОВАЯ КОМАНДА // 16-BIT SHADOW")
        if icon_path is not None and icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumWidth(540)
        self.setStyleSheet(DIALOG_QSS)
        self._build_ui()
        self._on_type_changed()
        _center_dialog(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        root.addWidget(
            _build_header(
                "СОЗДАНИЕ НОВОЙ КОМАНДЫ",
                "8 ТИПОВ ДЕЙСТВИЙ: ФАЙЛЫ, САЙТЫ, ПРОГРАММЫ, ТАЙМЕР И ПИТАНИЕ",
                self._icon_path,
            )
        )

        card = QFrame()
        card.setObjectName("cardFrame")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 14, 14, 14)
        card_layout.setSpacing(9)

        lbl_name = QLabel("> НАЗВАНИЕ КОМАНДЫ")
        lbl_name.setObjectName("fieldLabel")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Например: Открыть курсовую")
        card_layout.addWidget(lbl_name)
        card_layout.addWidget(self.name_edit)

        lbl_type = QLabel("> ТИП ДЕЙСТВИЯ")
        lbl_type.setObjectName("fieldLabel")
        self.type_combo = QComboBox()
        for cmd_type in CommandType:
            self.type_combo.addItem(cmd_type.label, cmd_type)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        card_layout.addWidget(lbl_type)
        card_layout.addWidget(self.type_combo)

        self.option_label = QLabel("> ПУТЬ К ПАПКЕ")
        self.option_label.setObjectName("fieldLabel")
        card_layout.addWidget(self.option_label)

        option_row = QHBoxLayout()
        option_row.setSpacing(8)
        self.option_edit = QLineEdit()
        self.browse_btn = QPushButton("ОБЗОР...")
        self.browse_btn.setFixedWidth(106)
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
        cancel_btn = QPushButton("ОТМЕНА")
        cancel_btn.setObjectName("ghostBtn")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("СОХРАНИТЬ")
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
            self.option_label.setText("> ПУТЬ К ПАПКЕ")
            self.option_edit.setPlaceholderText("Выберите каталог на диске")
            self.option_edit.setText("")
            self.browse_btn.show()
            self.hint_label.setText(
                "Откроет выбранную папку в Проводнике Windows одним кликом."
            )
        elif cmd_type == CommandType.OPEN_FILE:
            self.option_label.setText("> ПУТЬ К ФАЙЛУ")
            self.option_edit.setPlaceholderText("Выберите документ или файл")
            self.option_edit.setText("")
            self.browse_btn.show()
            self.hint_label.setText(
                "Откроет файл в программе по умолчанию (Word, PDF, код и др.)."
            )
        elif cmd_type == CommandType.OPEN_URL:
            self.option_label.setText("> АДРЕС САЙТА (URL)")
            self.option_edit.setPlaceholderText("https://e.sfu-kras.ru/")
            self.option_edit.setText("")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Откроет указанную страницу в основном браузере."
            )
        elif cmd_type == CommandType.LAUNCH_APP:
            self.option_label.setText("> ПРОГРАММА ИЛИ ПУТЬ К ФАЙЛУ")
            self.option_edit.setPlaceholderText(
                "Например: calc, firefox, gnome-calculator или путь"
            )
            self.option_edit.setText("")
            self.browse_btn.show()
            self.hint_label.setText(
                "Запустит системную утилиту (calc, firefox, code) или файл."
            )
        elif cmd_type == CommandType.REMINDER:
            self.option_label.setText("> ВРЕМЯ И ТЕКСТ (СЕК: СООБЩЕНИЕ)")
            self.option_edit.setPlaceholderText("10: Пора сделать перерыв!")
            self.option_edit.setText("5: Пора на защиту!")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Через заданное число секунд Соник сделает Spin-Dash и "
                "выведет твоё напоминание поверх всех окон."
            )
        elif cmd_type == CommandType.LOCK_PC:
            self.option_label.hide()
            self.option_edit.setText("")
            self.option_edit.hide()
            self.browse_btn.hide()
            self.hint_label.setText(
                "Мгновенно заблокирует экран ОС (Windows или Linux)."
            )
        elif cmd_type == CommandType.RESTART:
            self.option_label.setText("> ЗАДЕРЖКА ПЕРЕЗАГРУЗКИ (СЕК)")
            self.option_edit.setPlaceholderText("От 5 до 3600 секунд")
            self.option_edit.setText("30")
            self.browse_btn.hide()
            self.hint_label.setText(
                "Запланирует перезагрузку ПК после подтверждения. "
                "Таймер всегда можно отменить."
            )
        else:
            self.option_label.setText("> ЗАДЕРЖКА ВЫКЛЮЧЕНИЯ (СЕК)")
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
                self, "Выберите программу", "", "Все файлы (*)"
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
    """Ретро 16-bit окно карточек команд с поиском, запуском и удалением."""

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
        self.setWindowTitle("КОМАНДЫ // 16-BIT SHADOW")
        if icon_path is not None and icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumSize(610, 460)
        self.setStyleSheet(DIALOG_QSS)
        self._build_ui()
        self.reload_list()
        _center_dialog(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        root.addWidget(
            _build_header(
                "УПРАВЛЕНИЕ КОМАНДАМИ",
                "ДВОЙНОЙ КЛИК ПО КАРТОЧКЕ СРАЗУ ЗАПУСКАЕТ ДЕЙСТВИЕ",
                self._icon_path,
            )
        )

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "> ПОИСК ПО НАЗВАНИЮ, ТИПУ ИЛИ ПУТИ..."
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

        run_btn = QPushButton("▶ ВЫПОЛНИТЬ")
        run_btn.setObjectName("primaryBtn")
        run_btn.setDefault(True)
        run_btn.clicked.connect(self._on_run)

        del_btn = QPushButton("УДАЛИТЬ")
        del_btn.setObjectName("dangerBtn")
        del_btn.clicked.connect(self._on_delete)

        cancel_sd_btn = QPushButton("ОТМЕНИТЬ ВЫКЛ.")
        cancel_sd_btn.setObjectName("warnBtn")
        cancel_sd_btn.clicked.connect(self._on_cancel_shutdown)

        close_btn = QPushButton("ЗАКРЫТЬ")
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
