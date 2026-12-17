"""Виджет персонажа Соника на рабочем столе (фиксированный холст, анимация)."""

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
from PyQt6.QtGui import QAction, QColor, QMouseEvent, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QInputDialog,
    QLabel,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from core.phrases import pick_joke
from core.storage import SettingsManager

MENU_QSS = (
    "QMenu {"
    "  background-color: #0F172A;"
    "  color: #F8FAFC;"
    "  border: 1px solid #334155;"
    "  border-radius: 10px;"
    "  padding: 6px;"
    "  font-family: 'Segoe UI';"
    "  font-size: 9.5pt;"
    "}"
    "QMenu::item {"
    "  color: #F8FAFC;"
    "  padding: 7px 22px 7px 14px;"
    "  border-radius: 6px;"
    "}"
    "QMenu::item:selected {"
    "  background-color: #2563EB;"
    "  color: #FFFFFF;"
    "}"
    "QMenu::separator {"
    "  height: 1px;"
    "  background: #1E293B;"
    "  margin: 5px 8px;"
    "}"
)


class CharacterWidget(QWidget):
    """Окно персонажа без рамки поверх остальных окон (паттерн Observer)."""

    run_requested = pyqtSignal()
    create_requested = pyqtSignal()
    hide_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    CANVAS_W = 296
    CANVAS_H = 356
    SPRITE_STAGE_W = 240
    SPRITE_STAGE_H = 216
    SPRITE_W = 196
    SPRITE_H = 188
    SPRITE_BASE_X = (SPRITE_STAGE_W - SPRITE_W) // 2
    SPRITE_BASE_Y = 24

    def __init__(
        self,
        settings_manager: SettingsManager,
        default_image: Path,
    ) -> None:
        super().__init__()
        self._settings_mgr = settings_manager
        self._default_image = default_image
        self._drag_offset: Optional[QPoint] = None
        self._press_global: Optional[QPoint] = None
        self._dragging = False
        self._jump_group: Optional[QSequentialAnimationGroup] = None
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._sprite_base_pos = QPoint(
            self.SPRITE_BASE_X, self.SPRITE_BASE_Y
        )

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(self.CANVAS_W, self.CANVAS_H)

        self._build_ui()

        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self.hide_speech)

        self.apply_settings()
        self._restore_position()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # 1. Фиксированный верхний слот для облачка (окно никогда не дёргается)
        self.bubble_slot = QWidget(self)
        self.bubble_slot.setFixedSize(280, 92)
        bubble_layout = QVBoxLayout(self.bubble_slot)
        bubble_layout.setContentsMargins(4, 2, 4, 2)
        bubble_layout.setAlignment(
            Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter
        )

        self.speech_label = QLabel(self.bubble_slot)
        self.speech_label.setWordWrap(True)
        self.speech_label.setMinimumWidth(210)
        self.speech_label.setMaximumWidth(272)
        self.speech_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.speech_label.setStyleSheet(
            "QLabel {"
            "  background-color: qlineargradient("
            "    x1:0, y1:0, x2:1, y2:1,"
            "    stop:0 rgba(15, 23, 42, 244),"
            "    stop:1 rgba(30, 58, 138, 240)"
            "  );"
            "  color: #F8FAFC;"
            "  border: 1.5px solid #38BDF8;"
            "  border-radius: 14px;"
            "  padding: 9px 14px;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9pt;"
            "  font-weight: 600;"
            "}"
        )
        self._bubble_opacity = QGraphicsOpacityEffect(self.speech_label)
        self._bubble_opacity.setOpacity(0.0)
        self.speech_label.setGraphicsEffect(self._bubble_opacity)
        self.speech_label.hide()
        bubble_layout.addWidget(self.speech_label)
        layout.addWidget(
            self.bubble_slot, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        # 2. Фиксированная сцена спрайта: прыгает только спрайт, не окно
        self.sprite_stage = QWidget(self)
        self.sprite_stage.setFixedSize(
            self.SPRITE_STAGE_W, self.SPRITE_STAGE_H
        )
        self.image_label = QLabel(self.sprite_stage)
        self.image_label.setFixedSize(self.SPRITE_W, self.SPRITE_H)
        self.image_label.move(self._sprite_base_pos)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setCursor(Qt.CursorShape.OpenHandCursor)
        self.image_label.setToolTip(
            "ЛКМ — перетащить | 2×ЛКМ — прикол | ПКМ — меню"
        )
        sprite_shadow = QGraphicsDropShadowEffect(self.image_label)
        sprite_shadow.setBlurRadius(20)
        sprite_shadow.setOffset(0, 6)
        sprite_shadow.setColor(QColor(2, 6, 23, 150))
        self.image_label.setGraphicsEffect(sprite_shadow)
        layout.addWidget(
            self.sprite_stage, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        # 3. Нижний бейдж имени персонажа
        self.name_label = QLabel(self)
        self.name_label.setFixedHeight(30)
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setStyleSheet(
            "QLabel {"
            "  background-color: rgba(15, 23, 42, 235);"
            "  color: #E2E8F0;"
            "  border: 1px solid #38BDF8;"
            "  border-radius: 15px;"
            "  padding: 0px 16px;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9pt;"
            "  font-weight: 700;"
            "}"
        )
        badge_shadow = QGraphicsDropShadowEffect(self.name_label)
        badge_shadow.setBlurRadius(14)
        badge_shadow.setOffset(0, 3)
        badge_shadow.setColor(QColor(2, 6, 23, 160))
        self.name_label.setGraphicsEffect(badge_shadow)
        layout.addWidget(
            self.name_label, alignment=Qt.AlignmentFlag.AlignHCenter
        )

    def _restore_position(self) -> None:
        """Восстанавливает позицию персонажа в пределах видимого экрана."""
        pos_x = self._settings_mgr.settings.pos_x
        pos_y = self._settings_mgr.settings.pos_y
        screen = QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            max_x = max(area.left(), area.right() - self.width())
            max_y = max(area.top(), area.bottom() - self.height())
            pos_x = min(max(pos_x, area.left()), max_x)
            pos_y = min(max(pos_y, area.top()), max_y)
        self.move(pos_x, pos_y)

    def apply_settings(self) -> None:
        """Обновляет изображение и подпись персонажа согласно настройкам."""
        settings = self._settings_mgr.settings
        img_path = Path(settings.image_path) if settings.image_path else None
        if img_path is None or not img_path.is_file():
            img_path = self._default_image

        pixmap = QPixmap(str(img_path))
        if not pixmap.isNull():
            scaled = pixmap.scaled(
                self.SPRITE_W,
                self.SPRITE_H,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.image_label.setPixmap(scaled)

        self.name_label.setText(f"⚡ {settings.name} — твой помощник")

    def say(
        self,
        text: str,
        duration_ms: int = 4500,
        bounce: bool = True,
    ) -> None:
        """Плавно показывает реплику над персонажем без смещения окна."""
        if not self._settings_mgr.settings.jokes_enabled and duration_ms > 0:
            return
        self._bubble_timer.stop()
        if self._fade_anim is not None:
            self._fade_anim.stop()

        self.speech_label.setText(text)
        self.speech_label.adjustSize()
        self.speech_label.show()

        fade_in = QPropertyAnimation(self._bubble_opacity, b"opacity", self)
        fade_in.setDuration(160)
        fade_in.setStartValue(self._bubble_opacity.opacity())
        fade_in.setEndValue(1.0)
        fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = fade_in
        fade_in.start()

        if bounce:
            self.play_bounce()
        if duration_ms > 0:
            self._bubble_timer.start(duration_ms)

    def hide_speech(self) -> None:
        """Плавно скрывает речевое облачко без изменения размеров окна."""
        if not self.speech_label.isVisible():
            return
        if self._fade_anim is not None:
            self._fade_anim.stop()

        fade_out = QPropertyAnimation(self._bubble_opacity, b"opacity", self)
        fade_out.setDuration(220)
        fade_out.setStartValue(self._bubble_opacity.opacity())
        fade_out.setEndValue(0.0)
        fade_out.setEasingCurve(QEasingCurve.Type.InCubic)
        fade_out.finished.connect(self.speech_label.hide)
        self._fade_anim = fade_out
        fade_out.start()

    def play_bounce(self) -> None:
        """Плавный прыжок спрайта внутри фиксированной сцены (без дрейфа)."""
        if self._jump_group is not None:
            self._jump_group.stop()
            self.image_label.move(self._sprite_base_pos)

        start = QPoint(self._sprite_base_pos)
        peak = QPoint(start.x(), max(0, start.y() - 18))

        up = QPropertyAnimation(self.image_label, b"pos", self)
        up.setDuration(120)
        up.setStartValue(start)
        up.setEndValue(peak)
        up.setEasingCurve(QEasingCurve.Type.OutCubic)

        down = QPropertyAnimation(self.image_label, b"pos", self)
        down.setDuration(220)
        down.setStartValue(peak)
        down.setEndValue(start)
        down.setEasingCurve(QEasingCurve.Type.OutBounce)

        group = QSequentialAnimationGroup(self)
        group.addAnimation(up)
        group.addAnimation(down)
        self._jump_group = group
        group.start()

    # ------------------------------------------------------------------
    # Обработка событий мыши и контекстного меню
    # ------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global = event.globalPosition().toPoint()
            self._drag_offset = (
                self._press_global - self.frameGeometry().topLeft()
            )
            self._dragging = False
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_context_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._drag_offset is not None
            and self._press_global is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            cur = event.globalPosition().toPoint()
            if (
                not self._dragging
                and (cur - self._press_global).manhattanLength() < 5
            ):
                return
            self._dragging = True
            self.image_label.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.move(cur - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging:
                self._settings_mgr.settings.pos_x = self.x()
                self._settings_mgr.settings.pos_y = self.y()
                self._settings_mgr.save()
            self._drag_offset = None
            self._press_global = None
            self._dragging = False
            self.image_label.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.say(pick_joke(), duration_ms=4500, bounce=True)
            event.accept()

    def show_context_menu(self, global_pos: QPoint) -> None:
        """Открывает стилизованное контекстное меню действий помощника."""
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)

        act_run = QAction("▶  Выполнить команду", menu)
        act_run.triggered.connect(self.run_requested.emit)
        menu.addAction(act_run)

        act_create = QAction("＋  Создать команду", menu)
        act_create.triggered.connect(self.create_requested.emit)
        menu.addAction(act_create)

        menu.addSeparator()

        act_joke = QAction("⚡  Кинуть прикол (фраза)", menu)
        act_joke.triggered.connect(
            lambda: self.say(pick_joke(), duration_ms=4500, bounce=True)
        )
        menu.addAction(act_joke)

        act_jokes_toggle = QAction("💬  Режим шуток и реплик", menu)
        act_jokes_toggle.setCheckable(True)
        act_jokes_toggle.setChecked(self._settings_mgr.settings.jokes_enabled)
        act_jokes_toggle.triggered.connect(self.toggle_jokes)
        menu.addAction(act_jokes_toggle)

        menu.addSeparator()

        act_img = QAction("🖼  Сменить картинку", menu)
        act_img.triggered.connect(self.change_image)
        menu.addAction(act_img)

        act_name = QAction("✏  Сменить имя", menu)
        act_name.triggered.connect(self.change_name)
        menu.addAction(act_name)

        act_reset = QAction("↺  Вернуть Соника по умолчанию", menu)
        act_reset.triggered.connect(self.reset_character)
        menu.addAction(act_reset)

        menu.addSeparator()

        act_hide = QAction("▾  Свернуть в трей", menu)
        act_hide.triggered.connect(self.hide_requested.emit)
        menu.addAction(act_hide)

        act_quit = QAction("✕  Выход", menu)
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
