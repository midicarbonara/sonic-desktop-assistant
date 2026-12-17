"""Управление значком десктопного помощника в системном трее Windows."""

from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from ui.character_widget import MENU_QSS


class TrayIconManager(QSystemTrayIcon):
    """Значок в системном трее для сворачивания и быстрого доступа."""

    toggle_requested = pyqtSignal()
    show_requested = pyqtSignal()
    hide_requested = pyqtSignal()
    run_requested = pyqtSignal()
    create_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, icon_path: Path, parent=None) -> None:
        super().__init__(QIcon(str(icon_path)), parent)
        self.setToolTip("Шэдоу — 16-bit десктопный помощник")
        self._menu = self._build_menu()
        self.setContextMenu(self._menu)
        self.activated.connect(self._on_activated)

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        menu.setStyleSheet(MENU_QSS)

        act_show = QAction("⚡  Показать помощника", menu)
        act_show.triggered.connect(self.show_requested.emit)
        menu.addAction(act_show)

        act_hide = QAction("▾  Скрыть помощника", menu)
        act_hide.triggered.connect(self.hide_requested.emit)
        menu.addAction(act_hide)

        menu.addSeparator()

        act_run = QAction("▶  Выполнить команду", menu)
        act_run.triggered.connect(self.run_requested.emit)
        menu.addAction(act_run)

        act_create = QAction("＋  Создать команду", menu)
        act_create.triggered.connect(self.create_requested.emit)
        menu.addAction(act_create)

        menu.addSeparator()

        act_quit = QAction("✕  Выход", menu)
        act_quit.triggered.connect(self.quit_requested.emit)
        menu.addAction(act_quit)

        return menu

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_requested.emit()
