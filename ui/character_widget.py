"""Виджет персонажа Соника: фиксированный холст, ИИ-чат и живая анимация."""

import math
from pathlib import Path
import random
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QSequentialAnimationGroup,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QAction, QColor, QMouseEvent, QPixmap, QWheelEvent
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.commands import BaseCommand
from core.phrases import pick_joke
from core.storage import SettingsManager, clamp_scale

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

SCROLL_QSS = (
    "QScrollArea { background: transparent; border: none; }"
    "QScrollBar:vertical {"
    "  background: transparent; width: 5px; margin: 2px 0;"
    "}"
    "QScrollBar::handle:vertical {"
    "  background: rgba(56, 189, 248, 160); border-radius: 2px;"
    "}"
    "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
    "  height: 0px;"
    "}"
)


class CharacterWidget(QWidget):
    """Окно персонажа без рамки поверх остальных окон (паттерн Observer)."""

    run_requested = pyqtSignal()
    create_requested = pyqtSignal()
    quick_run_requested = pyqtSignal(str)
    ai_prompt_submitted = pyqtSignal(str)
    ai_clear_requested = pyqtSignal()
    ai_config_requested = pyqtSignal()
    hide_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    BASE_SPRITE_W = 196
    BASE_SPRITE_H = 188
    BUBBLE_SLOT_W = 304
    BUBBLE_SLOT_H = 144
    JUMP_HEADROOM = 24
    CHAT_BAR_H = 38

    def __init__(
        self,
        settings_manager: SettingsManager,
        default_image: Path,
        commands_provider: Optional[Callable[[], List[BaseCommand]]] = None,
    ) -> None:
        super().__init__()
        self._settings_mgr = settings_manager
        self._default_image = default_image
        self._commands_provider = commands_provider
        self._drag_offset: Optional[QPoint] = None
        self._press_global: Optional[QPoint] = None
        self._dragging = False
        self._jump_group: Optional[QSequentialAnimationGroup] = None
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._sprite_w = self.BASE_SPRITE_W
        self._sprite_h = self.BASE_SPRITE_H
        self._sprite_base_pos = QPoint(22, self.JUMP_HEADROOM)
        self._pose_pixmaps: Dict[str, QPixmap] = {}
        self._current_pose = "idle"
        self._idle_phase = 0.0
        self._next_idle_action = "ring"
        self._ai_busy = False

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

        self._breathe_timer = QTimer(self)
        self._breathe_timer.timeout.connect(self._on_breathe_tick)
        self._breathe_timer.start(45)

        self._pose_timer = QTimer(self)
        self._pose_timer.setSingleShot(True)
        self._pose_timer.timeout.connect(self._on_idle_pose_timeout)

        self._apply_scale_geometry(
            self._settings_mgr.settings.scale, keep_anchor=False
        )
        self.apply_settings()
        self._restore_position()
        self._schedule_next_idle_pose()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # 1. Фиксированный верхний слот для облачка (под шутки и ответы ИИ)
        self.bubble_slot = QWidget(self)
        self.bubble_slot.setFixedSize(self.BUBBLE_SLOT_W, self.BUBBLE_SLOT_H)
        bubble_slot_lay = QVBoxLayout(self.bubble_slot)
        bubble_slot_lay.setContentsMargins(2, 2, 2, 2)
        bubble_slot_lay.setAlignment(
            Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter
        )

        self.bubble_frame = QFrame(self.bubble_slot)
        self.bubble_frame.setFixedWidth(self.BUBBLE_SLOT_W - 6)
        self.bubble_frame.setStyleSheet(
            "QFrame {"
            "  background-color: qlineargradient("
            "    x1:0, y1:0, x2:1, y2:1,"
            "    stop:0 rgba(15, 23, 42, 246),"
            "    stop:1 rgba(30, 58, 138, 242)"
            "  );"
            "  border: 1.5px solid #38BDF8;"
            "  border-radius: 14px;"
            "}"
        )
        b_row = QHBoxLayout(self.bubble_frame)
        b_row.setContentsMargins(10, 7, 6, 7)
        b_row.setSpacing(4)

        self.speech_scroll = QScrollArea(self.bubble_frame)
        self.speech_scroll.setWidgetResizable(True)
        self.speech_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.speech_scroll.setStyleSheet(SCROLL_QSS)

        self.speech_label = QLabel()
        self.speech_label.setWordWrap(True)
        self.speech_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.speech_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.speech_label.setStyleSheet(
            "QLabel {"
            "  background: transparent;"
            "  border: none;"
            "  color: #F8FAFC;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9pt;"
            "  font-weight: 600;"
            "}"
        )
        self.speech_scroll.setWidget(self.speech_label)
        b_row.addWidget(self.speech_scroll, stretch=1)

        self.close_bubble_btn = QPushButton("✕", self.bubble_frame)
        self.close_bubble_btn.setFixedSize(18, 18)
        self.close_bubble_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_bubble_btn.setStyleSheet(
            "QPushButton {"
            "  background: transparent; border: none;"
            "  color: #94A3B8; font-size: 8.5pt; font-weight: 700;"
            "}"
            "QPushButton:hover { color: #FFFFFF; }"
        )
        self.close_bubble_btn.clicked.connect(self.hide_speech)
        b_row.addWidget(
            self.close_bubble_btn, alignment=Qt.AlignmentFlag.AlignTop
        )

        self._bubble_opacity = QGraphicsOpacityEffect(self.bubble_frame)
        self._bubble_opacity.setOpacity(0.0)
        self.bubble_frame.setGraphicsEffect(self._bubble_opacity)
        self.bubble_frame.hide()
        bubble_slot_lay.addWidget(self.bubble_frame)
        layout.addWidget(
            self.bubble_slot, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        # 2. Фиксированная сцена спрайта: анимируется только спрайт, не окно
        self.sprite_stage = QWidget(self)
        self.image_label = QLabel(self.sprite_stage)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setCursor(Qt.CursorShape.OpenHandCursor)
        self.image_label.setToolTip(
            "ЛКМ — перетащить | 2×ЛКМ — шутка | Колесо — размер | ПКМ — меню"
        )
        sprite_shadow = QGraphicsDropShadowEffect(self.image_label)
        sprite_shadow.setBlurRadius(20)
        sprite_shadow.setOffset(0, 6)
        sprite_shadow.setColor(QColor(2, 6, 23, 150))
        self.image_label.setGraphicsEffect(sprite_shadow)
        layout.addWidget(
            self.sprite_stage, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        # 3. Встроенная строка быстрого ИИ-чата прямо под Соником
        self.chat_bar = QFrame(self)
        self.chat_bar.setFixedSize(284, self.CHAT_BAR_H)
        self.chat_bar.setStyleSheet(
            "QFrame {"
            "  background-color: rgba(15, 23, 42, 242);"
            "  border: 1.5px solid #38BDF8;"
            "  border-radius: 19px;"
            "}"
        )
        chat_shadow = QGraphicsDropShadowEffect(self.chat_bar)
        chat_shadow.setBlurRadius(16)
        chat_shadow.setOffset(0, 4)
        chat_shadow.setColor(QColor(2, 6, 23, 175))
        self.chat_bar.setGraphicsEffect(chat_shadow)

        c_row = QHBoxLayout(self.chat_bar)
        c_row.setContentsMargins(12, 3, 5, 3)
        c_row.setSpacing(6)

        self.chat_input = QLineEdit(self.chat_bar)
        self.chat_input.setPlaceholderText("⚡ Спроси у Соника...")
        self.chat_input.setStyleSheet(
            "QLineEdit {"
            "  background: transparent;"
            "  border: none;"
            "  color: #F8FAFC;"
            "  font-family: 'Segoe UI';"
            "  font-size: 9pt;"
            "  font-weight: 500;"
            "}"
        )
        self.chat_input.returnPressed.connect(self._submit_ai_prompt)
        c_row.addWidget(self.chat_input, stretch=1)

        self.send_btn = QPushButton("➤", self.chat_bar)
        self.send_btn.setFixedSize(28, 28)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setToolTip("Отправить вопрос Сонику (Enter)")
        self.send_btn.setStyleSheet(
            "QPushButton {"
            "  background-color: #2563EB;"
            "  color: #FFFFFF;"
            "  border: none;"
            "  border-radius: 14px;"
            "  font-size: 10pt;"
            "  font-weight: 700;"
            "}"
            "QPushButton:hover { background-color: #3B82F6; }"
            "QPushButton:disabled { background-color: #334155; }"
        )
        self.send_btn.clicked.connect(self._submit_ai_prompt)
        c_row.addWidget(self.send_btn)

        layout.addWidget(
            self.chat_bar, alignment=Qt.AlignmentFlag.AlignHCenter
        )

    def _submit_ai_prompt(self) -> None:
        if self._ai_busy:
            return
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()
        self.ai_prompt_submitted.emit(text)

    def set_chat_busy(self, busy: bool) -> None:
        """Переключает состояние строки ИИ-чата на время запроса."""
        self._ai_busy = busy
        self.send_btn.setEnabled(not busy)
        self.chat_input.setEnabled(not busy)
        self.send_btn.setText("…" if busy else "➤")
        if busy:
            self.set_pose("ring")
        else:
            self.set_pose("idle")
            self._schedule_next_idle_pose()

    def _is_jumping(self) -> bool:
        return (
            self._jump_group is not None
            and self._jump_group.state()
            == QSequentialAnimationGroup.State.Running
        )

    def _using_default_sonic(self) -> bool:
        raw = self._settings_mgr.settings.image_path
        return not raw or not Path(raw).is_file()

    def _load_scaled_pixmap(self, path: Path) -> QPixmap:
        pix = QPixmap(str(path))
        if pix.isNull():
            return pix
        return pix.scaled(
            self._sprite_w,
            self._sprite_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _rebuild_pose_cache(self) -> None:
        """Кэширует спрайты Соника (обычный, крутит кольцо, зевает)."""
        self._pose_pixmaps.clear()
        if not self._using_default_sonic():
            custom = Path(self._settings_mgr.settings.image_path)
            self._pose_pixmaps["idle"] = self._load_scaled_pixmap(custom)
            return

        assets_dir = self._default_image.parent
        pose_files = {
            "idle": self._default_image,
            "ring": assets_dir / "sonic_ring.png",
            "yawn": assets_dir / "sonic_yawn.png",
        }
        for key, fpath in pose_files.items():
            if fpath.is_file():
                self._pose_pixmaps[key] = self._load_scaled_pixmap(fpath)

    def set_pose(self, pose: str) -> None:
        """Переключает активную позу персонажа без изменения геометрии."""
        target = pose if pose in self._pose_pixmaps else "idle"
        self._current_pose = target
        pix = self._pose_pixmaps.get(target)
        if pix is not None and not pix.isNull():
            self.image_label.setPixmap(pix)

    def _schedule_next_idle_pose(self) -> None:
        """Запускает ожидание до следующей пассивной анимации Соника."""
        delay_ms = random.randint(5500, 8500)
        self._pose_timer.start(delay_ms)

    def _on_idle_pose_timeout(self) -> None:
        """Чередует пассивные позы: крутит кольцо на пальце / зевает."""
        if not self._using_default_sonic() or self._dragging or self._ai_busy:
            self._schedule_next_idle_pose()
            return

        if self._current_pose != "idle":
            self.set_pose("idle")
            self._schedule_next_idle_pose()
            return

        action = self._next_idle_action
        self._next_idle_action = "yawn" if action == "ring" else "ring"
        if action in self._pose_pixmaps:
            self.set_pose(action)
            hold_ms = 4600 if action == "ring" else 3600
            self._pose_timer.start(hold_ms)
        else:
            self._schedule_next_idle_pose()

    def _on_breathe_tick(self) -> None:
        """Мягкое пассивное покачивание спрайта (дыхание / вращение кольца)."""
        if self._dragging or self._is_jumping() or not self.isVisible():
            return
        speed = 0.24 if self._current_pose == "ring" else 0.13
        amp = 3.2 if self._current_pose == "ring" else 2.2
        self._idle_phase = (self._idle_phase + speed) % (2.0 * math.pi)
        offset_y = int(round(math.sin(self._idle_phase) * amp))
        self.image_label.move(
            self._sprite_base_pos.x(),
            self._sprite_base_pos.y() + offset_y,
        )

    def _apply_scale_geometry(
        self, scale: float, keep_anchor: bool = True
    ) -> None:
        """Пересчитывает холст под масштаб, удерживая ноги Соника на месте."""
        if self._jump_group is not None:
            self._jump_group.stop()

        anchor_cx = self.x() + self.width() // 2
        anchor_bottom = self.y() + self.height()

        clamped = clamp_scale(scale)
        self._sprite_w = int(round(self.BASE_SPRITE_W * clamped))
        self._sprite_h = int(round(self.BASE_SPRITE_H * clamped))
        stage_w = max(220, self._sprite_w + 44)
        stage_h = self._sprite_h + self.JUMP_HEADROOM + 6

        self.sprite_stage.setFixedSize(stage_w, stage_h)
        self.image_label.setFixedSize(self._sprite_w, self._sprite_h)
        self._sprite_base_pos = QPoint(
            (stage_w - self._sprite_w) // 2, self.JUMP_HEADROOM
        )
        self.image_label.move(self._sprite_base_pos)

        canvas_w = max(self.BUBBLE_SLOT_W + 16, stage_w + 16)
        canvas_h = self.BUBBLE_SLOT_H + stage_h + self.CHAT_BAR_H + 22
        self.setFixedSize(canvas_w, canvas_h)

        if keep_anchor:
            new_x = anchor_cx - canvas_w // 2
            new_y = anchor_bottom - canvas_h
            self._move_clamped(new_x, new_y)

    def _move_clamped(self, pos_x: int, pos_y: int) -> None:
        """Перемещает окно в пределах доступной области экрана."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            max_x = max(area.left(), area.right() - self.width())
            max_y = max(area.top(), area.bottom() - self.height())
            pos_x = min(max(pos_x, area.left()), max_x)
            pos_y = min(max(pos_y, area.top()), max_y)
        self.move(pos_x, pos_y)

    def _restore_position(self) -> None:
        """Восстанавливает позицию персонажа в пределах видимого экрана."""
        self._move_clamped(
            self._settings_mgr.settings.pos_x,
            self._settings_mgr.settings.pos_y,
        )

    def set_scale(self, new_scale: float, announce: bool = False) -> None:
        """Изменяет размер персонажа с сохранением в JSON."""
        clamped = clamp_scale(new_scale)
        if abs(clamped - self._settings_mgr.settings.scale) < 0.001:
            return
        self._settings_mgr.settings.scale = clamped
        self._apply_scale_geometry(clamped, keep_anchor=True)
        self._settings_mgr.settings.pos_x = self.x()
        self._settings_mgr.settings.pos_y = self.y()
        self._settings_mgr.save()
        self.apply_settings()
        if announce:
            pct = int(round(clamped * 100))
            self.say(f"Размер обновлён: {pct}%!", duration_ms=2200)

    def apply_settings(self) -> None:
        """Обновляет изображение, позы и подсказку в строке чата."""
        self._rebuild_pose_cache()
        self.set_pose(self._current_pose)
        name = self._settings_mgr.settings.name
        if name == "Соник":
            self.chat_input.setPlaceholderText("⚡ Спроси у Соника...")
        else:
            self.chat_input.setPlaceholderText(f"⚡ Спроси у {name}...")

    def _fit_bubble_height(self) -> None:
        """Подгоняет высоту облачка под текст внутри фиксированного слота."""
        inner_w = self.bubble_frame.width() - 42
        self.speech_label.setFixedWidth(inner_w)
        self.speech_label.adjustSize()
        needed_h = self.speech_label.sizeHint().height() + 20
        target_h = min(self.BUBBLE_SLOT_H - 6, max(44, needed_h))
        self.bubble_frame.setFixedHeight(target_h)
        vbar = self.speech_scroll.verticalScrollBar()
        if vbar is not None:
            vbar.setValue(0)

    def say(
        self,
        text: str,
        duration_ms: int = 4500,
        bounce: bool = True,
        force: bool = False,
    ) -> None:
        """Плавно показывает реплику или ответ ИИ без смещения окна."""
        if (
            not force
            and not self._settings_mgr.settings.jokes_enabled
            and duration_ms > 0
        ):
            return
        if not self._ai_busy:
            self.set_pose("idle")
            self._schedule_next_idle_pose()
        self._bubble_timer.stop()
        if self._fade_anim is not None:
            self._fade_anim.stop()

        self.speech_label.setText(text)
        self._fit_bubble_height()
        self.bubble_frame.show()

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
        if not self.bubble_frame.isVisible():
            return
        self._bubble_timer.stop()
        if self._fade_anim is not None:
            self._fade_anim.stop()

        fade_out = QPropertyAnimation(self._bubble_opacity, b"opacity", self)
        fade_out.setDuration(220)
        fade_out.setStartValue(self._bubble_opacity.opacity())
        fade_out.setEndValue(0.0)
        fade_out.setEasingCurve(QEasingCurve.Type.InCubic)
        fade_out.finished.connect(self.bubble_frame.hide)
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
    # Обработка событий мыши, колеса и контекстного меню
    # ------------------------------------------------------------------

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Колесо над Соником меняет размер, над облачком — прокручивает."""
        if self.bubble_frame.isVisible():
            b_pos = self.bubble_frame.mapFrom(self, event.position().toPoint())
            if self.bubble_frame.rect().contains(b_pos):
                super().wheelEvent(event)
                return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        step = 0.1 if delta > 0 else -0.1
        self.set_scale(self._settings_mgr.settings.scale + step)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.activateWindow()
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
            self.set_pose("idle")
            self.image_label.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.move(cur - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging:
                self._settings_mgr.settings.pos_x = self.x()
                self._settings_mgr.settings.pos_y = self.y()
                self._settings_mgr.save()
                self._schedule_next_idle_pose()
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

        if self._commands_provider is not None:
            commands = self._commands_provider()
            if commands:
                quick_menu = menu.addMenu("⚡  Быстрый запуск")
                quick_menu.setStyleSheet(MENU_QSS)
                for cmd in commands[:10]:
                    q_act = QAction(cmd.name, quick_menu)
                    q_act.triggered.connect(
                        lambda _chk=False, n=cmd.name: (
                            self.quick_run_requested.emit(n)
                        )
                    )
                    quick_menu.addAction(q_act)

        menu.addSeparator()

        act_joke = QAction("🎲  Кинуть прикол (фраза)", menu)
        act_joke.triggered.connect(
            lambda: self.say(pick_joke(), duration_ms=4500, bounce=True)
        )
        menu.addAction(act_joke)

        act_jokes_toggle = QAction("💬  Режим шуток и реплик", menu)
        act_jokes_toggle.setCheckable(True)
        act_jokes_toggle.setChecked(self._settings_mgr.settings.jokes_enabled)
        act_jokes_toggle.triggered.connect(self.toggle_jokes)
        menu.addAction(act_jokes_toggle)

        act_ai_clear = QAction("🧹  Очистить память ИИ-чата", menu)
        act_ai_clear.triggered.connect(self.ai_clear_requested.emit)
        menu.addAction(act_ai_clear)

        act_ai_key = QAction("🔑  Настроить API-ключ ИИ", menu)
        act_ai_key.triggered.connect(self.ai_config_requested.emit)
        menu.addAction(act_ai_key)

        menu.addSeparator()

        cur_scale = self._settings_mgr.settings.scale
        cur_pct = int(round(cur_scale * 100))
        size_menu = menu.addMenu(f"📐  Размер ({cur_pct}%)")
        size_menu.setStyleSheet(MENU_QSS)

        act_bigger = QAction("＋  Увеличить (+15%)", size_menu)
        act_bigger.triggered.connect(
            lambda: self.set_scale(cur_scale + 0.15, announce=True)
        )
        size_menu.addAction(act_bigger)

        act_smaller = QAction("－  Уменьшить (-15%)", size_menu)
        act_smaller.triggered.connect(
            lambda: self.set_scale(cur_scale - 0.15, announce=True)
        )
        size_menu.addAction(act_smaller)
        size_menu.addSeparator()

        presets = [
            ("Маленький (70%)", 0.7),
            ("Обычный (100%)", 1.0),
            ("Большой (130%)", 1.3),
            ("Гигантский (160%)", 1.6),
        ]
        for label, val in presets:
            p_act = QAction(label, size_menu)
            p_act.setCheckable(True)
            p_act.setChecked(abs(cur_scale - val) < 0.05)
            p_act.triggered.connect(
                lambda _chk=False, s=val: self.set_scale(s, announce=True)
            )
            size_menu.addAction(p_act)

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
        """Возвращает стандартного Соника, имя и размер 100%."""
        self._settings_mgr.settings.name = "Соник"
        self._settings_mgr.settings.image_path = ""
        self._settings_mgr.settings.scale = 1.0
        self._apply_scale_geometry(1.0, keep_anchor=True)
        self._settings_mgr.settings.pos_x = self.x()
        self._settings_mgr.settings.pos_y = self.y()
        self._settings_mgr.save()
        self.apply_settings()
        self.say("Соник снова в строю (100%)!", duration_ms=3500)
