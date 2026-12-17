"""Виджет персонажа Соника на рабочем столе (без рамки, с облачком реплик)."""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QSequentialAnimationGroup,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QAction, QMouseEvent, QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLabel,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from core.phrases import pick_joke
from core.storage import SettingsManager


class CharacterWidget(QWidget):
    """Окно персонажа без рамки поверх остальных окон (паттерн Observer)."""

    run_requested = pyqtSignal()
    create_requested = pyqtSignal()
    hide_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(
        self,
        settings_manager: SettingsManager,
        default_image: Path,
    ) -> None:
        super().__init__()
        self._settings_mgr = settings_manager
        self._default_image = default_image
        self._drag_offset: Optional[QPoint] = None
        self._jump_group: Optional[QSequentialAnimationGroup] = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._build_ui()
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self.hide_speech)

        self.apply_settings()
        self.move(
            self._settings_mgr.settings.pos_x,
            self._settings_mgr.settings.pos_y,
        )

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.speech_label = QLabel()
        self.speech_label.setWordWrap(True)
        self.speech_label.setMaximumWidth(250)
        self.speech_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.speech_label.setStyleSheet(
            "QLabel {"
            "  background-color: rgba(27, 54, 93, 238);"
            "  color: #FFFFFF;"
            "  border: 2px solid #38BDF8;"
            "  border-radius: 12px;"
            "  padding: 10px 14px;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9pt;"
            "  font-weight: bold;"
            "}"
        )
        self.speech_label.setMinimumWidth(220)
        self.speech_label.hide()
        layout.addWidget(
            self.speech_label, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        self.image_label = QLabel()
        self.image_label.setFixedSize(200, 200)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setCursor(Qt.CursorShape.OpenHandCursor)
        layout.addWidget(
            self.image_label, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        self.name_label = QLabel()
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setStyleSheet(
            "QLabel {"
            "  background-color: rgba(15, 23, 42, 225);"
            "  color: #FFFFFF;"
            "  border: 1px solid #38BDF8;"
            "  border-radius: 10px;"
            "  padding: 4px 12px;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9pt;"
            "  font-weight: bold;"
            "}"
        )
        layout.addWidget(
            self.name_label, alignment=Qt.AlignmentFlag.AlignHCenter
        )

    def apply_settings(self) -> None:
        """Обновляет изображение и подпись персонажа согласно настройкам."""
        settings = self._settings_mgr.settings
        img_path = Path(settings.image_path) if settings.image_path else None
        if img_path is None or not img_path.is_file():
            img_path = self._default_image

        pixmap = QPixmap(str(img_path))
        if not pixmap.isNull():
            scaled = pixmap.scaled(
                200,
                200,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.image_label.setPixmap(scaled)

        self.name_label.setText(f"{settings.name} — твой помощник")
        self.adjustSize()

    def say(
        self,
        text: str,
        duration_ms: int = 4500,
        bounce: bool = True,
    ) -> None:
        """Показывает речевое облачко над персонажем и запускает прыжок."""
        if not self._settings_mgr.settings.jokes_enabled and duration_ms > 0:
            return
        self.speech_label.setText(text)
        self.speech_label.show()
        self.speech_label.adjustSize()
        self.adjustSize()
        if bounce:
            self.play_bounce()
        if duration_ms > 0:
            self._bubble_timer.start(duration_ms)

    def hide_speech(self) -> None:
        """Скрывает речевое облачко."""
        self.speech_label.hide()
        self.adjustSize()

    def play_bounce(self) -> None:
        """Выполняет короткую анимацию подпрыгивания персонажа."""
        if (
            self._jump_group is not None
            and self._jump_group.state()
            == QSequentialAnimationGroup.State.Running
        ):
            return
        start = self.pos()
        peak = QPoint(start.x(), max(0, start.y() - 26))

        up = QPropertyAnimation(self, b"pos")
        up.setDuration(140)
        up.setStartValue(start)
        up.setEndValue(peak)
        up.setEasingCurve(QEasingCurve.Type.OutQuad)

        down = QPropertyAnimation(self, b"pos")
        down.setDuration(180)
        down.setStartValue(peak)
        down.setEndValue(start)
        down.setEasingCurve(QEasingCurve.Type.OutBounce)

        self._jump_group = QSequentialAnimationGroup(self)
        self._jump_group.addAnimation(up)
        self._jump_group.addAnimation(down)
        self._jump_group.start()

    # ------------------------------------------------------------------
    # Обработка событий мыши и контекстного меню
    # ------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint()
                - self.frameGeometry().topLeft()
            )
            self.image_label.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_context_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            target = event.globalPosition().toPoint() - self._drag_offset
            self.move(target)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            self.image_label.setCursor(Qt.CursorShape.OpenHandCursor)
            self._settings_mgr.settings.pos_x = self.x()
            self._settings_mgr.settings.pos_y = self.y()
            self._settings_mgr.save()
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.say(pick_joke(), duration_ms=4500, bounce=True)
            event.accept()

    def show_context_menu(self, global_pos: QPoint) -> None:
        """Открывает контекстное меню действий помощника."""
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu {"
            "  background-color: #FFFFFF;"
            "  color: #0F172A;"
            "  border: 1px solid #CBD5E1;"
            "  padding: 4px;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9.5pt;"
            "}"
            "QMenu::item {"
            "  color: #0F172A;"
            "  padding: 6px 22px;"
            "  border-radius: 4px;"
            "}"
            "QMenu::item:selected { background-color: #2563EB; color: #FFF; }"
        )

        act_run = QAction("Выполнить команду", menu)
        act_run.triggered.connect(self.run_requested.emit)
        menu.addAction(act_run)

        act_create = QAction("Создать команду", menu)
        act_create.triggered.connect(self.create_requested.emit)
        menu.addAction(act_create)

        menu.addSeparator()

        act_joke = QAction("Кинуть прикол (фраза)", menu)
        act_joke.triggered.connect(
            lambda: self.say(pick_joke(), duration_ms=4500, bounce=True)
        )
        menu.addAction(act_joke)

        act_jokes_toggle = QAction("Режим шуток и реплик", menu)
        act_jokes_toggle.setCheckable(True)
        act_jokes_toggle.setChecked(self._settings_mgr.settings.jokes_enabled)
        act_jokes_toggle.triggered.connect(self.toggle_jokes)
        menu.addAction(act_jokes_toggle)

        menu.addSeparator()

        act_img = QAction("Сменить картинку", menu)
        act_img.triggered.connect(self.change_image)
        menu.addAction(act_img)

        act_name = QAction("Сменить имя", menu)
        act_name.triggered.connect(self.change_name)
        menu.addAction(act_name)

        act_reset = QAction("Вернуть Соника по умолчанию", menu)
        act_reset.triggered.connect(self.reset_character)
        menu.addAction(act_reset)

        menu.addSeparator()

        act_hide = QAction("Свернуть в трей", menu)
        act_hide.triggered.connect(self.hide_requested.emit)
        menu.addAction(act_hide)

        act_quit = QAction("Выход", menu)
        act_quit.triggered.connect(self.quit_requested.emit)
        menu.addAction(act_quit)

        menu.exec(global_pos)

    def toggle_jokes(self, checked: bool) -> None:
        """Включает или отключает речевые облачка с шутками."""
        self._settings_mgr.settings.jokes_enabled = checked
        self._settings_mgr.save()
        if not checked:
            self.hide_speech()
        else:
            self.say("Режим шуток снова в деле!", duration_ms=3500)

    def change_image(self) -> None:
        """Открывает диалог выбора нового изображения персонажа."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите изображение персонажа",
            "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.gif)",
        )
        if not file_path:
            return
        self._settings_mgr.settings.image_path = file_path
        self._settings_mgr.save()
        self.apply_settings()
        self.say("Новый образ — огонь!", duration_ms=3500)

    def change_name(self) -> None:
        """Открывает диалог смены имени персонажа."""
        new_name, ok = QInputDialog.getText(
            self,
            "Смена имени помощника",
            "Введите новое имя персонажа:",
            text=self._settings_mgr.settings.name,
        )
        if ok and new_name.strip():
            self._settings_mgr.settings.name = new_name.strip()
            self._settings_mgr.save()
            self.apply_settings()
            self.say(f"Теперь зови меня {new_name.strip()}!", duration_ms=3500)

    def reset_character(self) -> None:
        """Возвращает стандартного Соника и его имя."""
        self._settings_mgr.settings.name = "Соник"
        self._settings_mgr.settings.image_path = ""
        self._settings_mgr.save()
        self.apply_settings()
        self.say("Соник снова в строю!", duration_ms=3500)
