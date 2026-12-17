"""Ретро-пиксельный виджет Соника (30 FPS анимации, прогулка, ИИ-чат)."""

from dataclasses import dataclass
import math
from pathlib import Path
import random
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPixmap,
    QTransform,
    QWheelEvent,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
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

RETRO_FONT = "'Consolas', 'Courier New', monospace"

MENU_QSS = (
    "QMenu {"
    "  background-color: #0D1229;"
    "  color: #F8FAFC;"
    "  border: 2px solid #38BDF8;"
    "  border-radius: 2px;"
    "  padding: 5px;"
    f"  font-family: {RETRO_FONT};"
    "  font-size: 9.5pt;"
    "  font-weight: 700;"
    "}"
    "QMenu::item {"
    "  color: #E2E8F0;"
    "  padding: 6px 20px 6px 12px;"
    "  border: 1px solid transparent;"
    "}"
    "QMenu::item:selected {"
    "  background-color: #1D4ED8;"
    "  color: #FACC15;"
    "  border: 1px solid #FACC15;"
    "}"
    "QMenu::separator {"
    "  height: 2px;"
    "  background: #1E2D59;"
    "  margin: 4px 6px;"
    "}"
)

SCROLL_QSS = (
    "QScrollArea { background: transparent; border: none; }"
    "QScrollBar:vertical {"
    "  background: #0B1026; width: 6px; margin: 2px 0;"
    "}"
    "QScrollBar::handle:vertical {"
    "  background: #FACC15; border: none;"
    "}"
    "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
    "  height: 0px;"
    "}"
)


@dataclass
class PixelParticle:
    """Пиксельная частица (пыль, искра Spin-Dash, блеск кольца, Zzz)."""

    x: float
    y: float
    vx: float
    vy: float
    life: int
    max_life: int
    color: QColor
    size: int = 4
    glyph: str = ""


class PixelSpriteStage(QWidget):
    """Игровая сцена 30 FPS: покадровые спрайты, прыжки и частицы."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._pixmap: Optional[QPixmap] = None
        self._facing_left = False
        self._offset_y = 0
        self._particles: List[PixelParticle] = []

    def set_frame(
        self,
        pixmap: Optional[QPixmap],
        facing_left: bool = False,
        offset_y: int = 0,
    ) -> None:
        self._pixmap = pixmap
        self._facing_left = facing_left
        self._offset_y = offset_y
        self.update()

    def spawn_particle(self, particle: PixelParticle) -> None:
        if len(self._particles) < 28:
            self._particles.append(particle)

    def step_particles(self) -> None:
        alive: List[PixelParticle] = []
        for p in self._particles:
            p.x += p.vx
            p.y += p.vy
            p.life -= 1
            if p.life > 0:
                alive.append(p)
        self._particles = alive

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        # Пиксельная тень под ногами
        if self._pixmap is not None and not self._pixmap.isNull():
            sh_w = max(44, int(self._pixmap.width() * 0.48))
            sh_h = 8
            sh_x = (self.width() - sh_w) // 2
            sh_y = self.height() - 12
            painter.fillRect(sh_x, sh_y, sh_w, sh_h, QColor(5, 8, 22, 130))

            pix = self._pixmap
            if self._facing_left:
                pix = pix.transformed(
                    QTransform().scale(-1, 1),
                    Qt.TransformationMode.FastTransformation,
                )
            draw_x = (self.width() - pix.width()) // 2
            draw_y = self.height() - pix.height() - 6 + self._offset_y
            painter.drawPixmap(draw_x, draw_y, pix)

        # Пиксельные эффекты (пыль, искры, Zzz)
        for p in self._particles:
            alpha = int(255 * (p.life / max(1, p.max_life)))
            col = QColor(p.color)
            col.setAlpha(max(0, min(255, alpha)))
            if p.glyph:
                font = QFont("Consolas", p.size, QFont.Weight.Bold)
                painter.setFont(font)
                painter.setPen(col)
                painter.drawText(int(p.x), int(p.y), p.glyph)
            else:
                painter.fillRect(int(p.x), int(p.y), p.size, p.size, col)
        painter.end()


class CharacterWidget(QWidget):
    """Ретро-пиксельный Соник с 30 FPS анимацией, прогулкой и ИИ-чатом."""

    run_requested = pyqtSignal()
    create_requested = pyqtSignal()
    quick_run_requested = pyqtSignal(str)
    ai_prompt_submitted = pyqtSignal(str)
    ai_clear_requested = pyqtSignal()
    ai_config_requested = pyqtSignal()
    hide_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    BASE_SPRITE_SIZE = 160
    BUBBLE_SLOT_W = 312
    BUBBLE_SLOT_H = 144
    JUMP_HEADROOM = 34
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
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._ai_busy = False
        self._menu_open = False

        # Игровое состояние (30 FPS)
        self._sprite_size = self.BASE_SPRITE_SIZE
        self._raw_frames: Dict[str, List[QPixmap]] = {}
        self._scaled_frames: Dict[str, List[QPixmap]] = {}
        self._state = "idle"
        self._state_ticks = 0
        self._state_duration = 110
        self._facing_left = False
        self._move_vx = 0.0
        self._jump_ticks = 0
        self._jump_total = 16
        self._tick_counter = 0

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

        self._load_raw_sprites()
        self._apply_scale_geometry(
            self._settings_mgr.settings.scale, keep_anchor=False
        )
        self.apply_settings()
        self._restore_position()

        self._game_timer = QTimer(self)
        self._game_timer.timeout.connect(self._on_game_tick)
        self._game_timer.start(33)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 6)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # 1. Ретро-пиксельное облачко сверху (фиксированный слот)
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
            "  background-color: #0D1229;"
            "  border: 2px solid #FACC15;"
            "  border-radius: 2px;"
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
            "  background: transparent; border: none;"
            "  color: #F8FAFC;"
            f"  font-family: {RETRO_FONT};"
            "  font-size: 9pt; font-weight: 700;"
            "}"
        )
        self.speech_scroll.setWidget(self.speech_label)
        b_row.addWidget(self.speech_scroll, stretch=1)

        self.close_bubble_btn = QPushButton("X", self.bubble_frame)
        self.close_bubble_btn.setFixedSize(20, 20)
        self.close_bubble_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_bubble_btn.setStyleSheet(
            "QPushButton {"
            "  background-color: #1E293B; color: #FACC15;"
            "  border: 1px solid #38BDF8;"
            f"  font-family: {RETRO_FONT};"
            "  font-size: 8pt; font-weight: 700;"
            "}"
            "QPushButton:hover { background-color: #DC2626; color: #FFF; }"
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

        # 2. Игровая пиксельная сцена 30 FPS
        self.sprite_stage = PixelSpriteStage(self)
        self.sprite_stage.setToolTip(
            "ЛКМ — перетащить | 2×ЛКМ — шутка | Колесо — размер | ПКМ — меню"
        )
        layout.addWidget(
            self.sprite_stage, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        # 3. Ретро-пиксельная строка ИИ-чата прямо под Соником
        self.chat_bar = QFrame(self)
        self.chat_bar.setFixedSize(296, self.CHAT_BAR_H)
        self.chat_bar.setStyleSheet(
            "QFrame {"
            "  background-color: #0D1229;"
            "  border: 2px solid #38BDF8;"
            "  border-radius: 2px;"
            "}"
        )

        c_row = QHBoxLayout(self.chat_bar)
        c_row.setContentsMargins(8, 3, 4, 3)
        c_row.setSpacing(6)

        self.chat_input = QLineEdit(self.chat_bar)
        self.chat_input.setPlaceholderText("> СПРОСИ У СОНИКА...")
        self.chat_input.setStyleSheet(
            "QLineEdit {"
            "  background: transparent; border: none;"
            "  color: #F8FAFC;"
            f"  font-family: {RETRO_FONT};"
            "  font-size: 9pt; font-weight: 700;"
            "}"
        )
        self.chat_input.returnPressed.connect(self._submit_ai_prompt)
        c_row.addWidget(self.chat_input, stretch=1)

        self.send_btn = QPushButton("▶", self.chat_bar)
        self.send_btn.setFixedSize(30, 26)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setToolTip("Отправить вопрос Сонику (Enter)")
        self.send_btn.setStyleSheet(
            "QPushButton {"
            "  background-color: #1D4ED8; color: #FACC15;"
            "  border: 2px solid #FACC15; border-radius: 1px;"
            f"  font-family: {RETRO_FONT};"
            "  font-size: 9.5pt; font-weight: 700;"
            "}"
            "QPushButton:hover { background-color: #2563EB; color: #FFF; }"
            "QPushButton:disabled { background-color: #1E293B; }"
        )
        self.send_btn.clicked.connect(self._submit_ai_prompt)
        c_row.addWidget(self.send_btn)

        layout.addWidget(
            self.chat_bar, alignment=Qt.AlignmentFlag.AlignHCenter
        )

    def _using_default_sonic(self) -> bool:
        raw = self._settings_mgr.settings.image_path
        return not raw or not Path(raw).is_file()

    def _load_raw_sprites(self) -> None:
        """Загружает все 16-битные пиксельные кадры из assets/pixel/."""
        pixel_dir = self._default_image.parent / "pixel"
        groups = {
            "idle": [f"idle_{i}.png" for i in range(4)],
            "run": [f"run_{i}.png" for i in range(4)],
            "spin": [f"spin_{i}.png" for i in range(8)],
            "yawn": ["yawn_0.png"],
            "nap": ["nap_0.png"],
        }
        self._raw_frames.clear()
        for key, files in groups.items():
            loaded = []
            for fname in files:
                fpath = pixel_dir / fname
                if fpath.is_file():
                    pix = QPixmap(str(fpath))
                    if not pix.isNull():
                        loaded.append(pix)
            if loaded:
                self._raw_frames[key] = loaded
        if "idle" not in self._raw_frames and self._default_image.is_file():
            self._raw_frames["idle"] = [QPixmap(str(self._default_image))]

    def _rebuild_scaled_cache(self) -> None:
        """Масштабирует спрайты методом ближайшего соседа (чёткие пиксели)."""
        self._scaled_frames.clear()
        sz = self._sprite_size
        if not self._using_default_sonic():
            custom = QPixmap(self._settings_mgr.settings.image_path)
            if not custom.isNull():
                scaled = custom.scaled(
                    sz,
                    sz,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                self._scaled_frames["idle"] = [scaled]
                return

        for key, frames in self._raw_frames.items():
            self._scaled_frames[key] = [
                f.scaled(
                    sz,
                    sz,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                for f in frames
            ]

    def _get_anim_frame(self, group: str, idx: int) -> Optional[QPixmap]:
        frames = self._scaled_frames.get(group) or self._scaled_frames.get(
            "idle"
        )
        if not frames:
            return None
        return frames[idx % len(frames)]

    def _is_user_focused(self) -> bool:
        return (
            self._dragging
            or self._menu_open
            or self.chat_input.hasFocus()
            or self.chat_bar.underMouse()
        )

    def _enter_state(self, state: str, duration_ticks: int) -> None:
        self._state = state
        self._state_ticks = 0
        self._state_duration = duration_ticks
        if state == "run":
            direction = -1.0 if self._facing_left else 1.0
            self._move_vx = direction * 3.6
        elif state == "dash":
            direction = -1.0 if self._facing_left else 1.0
            self._move_vx = direction * 6.5
        else:
            self._move_vx = 0.0

    def _choose_next_behavior(self) -> None:
        """Выбирает следующее автономное действие Соника (как в Pets GPT)."""
        if not self._using_default_sonic():
            self._enter_state("idle", 120)
            return

        if self._state == "yawn":
            self._enter_state("nap", random.randint(150, 220))
            return

        roam = self._settings_mgr.settings.roam_enabled
        if self._state in ("run", "dash"):
            self._enter_state(
                random.choice(["idle", "ring", "tap"]),
                random.randint(75, 130),
            )
            return

        if roam and not self._is_user_focused():
            pool = ["run", "run", "dash", "ring", "tap", "yawn", "idle"]
        else:
            pool = ["ring", "tap", "yawn", "spin_idle", "idle"]

        choice = random.choice(pool)
        if choice in ("run", "dash"):
            self._facing_left = random.choice([True, False])
            dur = random.randint(45, 95) if choice == "run" else 34
            self._enter_state(choice, dur)
        elif choice == "ring":
            self._enter_state("ring", random.randint(105, 145))
        elif choice == "tap":
            self._enter_state("tap", random.randint(85, 125))
        elif choice == "yawn":
            self._enter_state("yawn", 65)
        elif choice == "spin_idle":
            self._enter_state("spin_idle", 42)
        else:
            self._enter_state("idle", random.randint(70, 110))

    def _move_roaming(self) -> None:
        """Плавно перемещает Соника по горизонтали в пределах экрана."""
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        min_x = area.left() + 8
        max_x = max(min_x, area.right() - self.width() - 8)
        new_x = self.x() + int(round(self._move_vx))

        if new_x <= min_x:
            new_x = min_x
            self._facing_left = False
            self._move_vx = abs(self._move_vx)
        elif new_x >= max_x:
            new_x = max_x
            self._facing_left = True
            self._move_vx = -abs(self._move_vx)

        self.move(new_x, self.y())

    def _spawn_state_particles(self) -> None:
        """Генерирует пиксельные эффекты под текущее состояние Соника."""
        w = self.sprite_stage.width()
        h = self.sprite_stage.height()
        cx = w / 2.0

        if self._state in ("run", "dash") and self._tick_counter % 4 == 0:
            dir_x = 1.0 if self._facing_left else -1.0
            color = (
                QColor("#38BDF8")
                if self._state == "dash"
                else QColor("#E2E8F0")
            )
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + dir_x * (self._sprite_size * 0.22),
                    y=h - 18 + random.uniform(-4, 2),
                    vx=dir_x * random.uniform(1.0, 2.4),
                    vy=random.uniform(-0.8, -0.2),
                    life=12,
                    max_life=12,
                    color=color,
                    size=5,
                )
            )
        elif (
            self._state in ("spin_idle", "ai_think")
            or self._jump_ticks > 0
        ) and self._tick_counter % 3 == 0:
            angle = random.uniform(0, 2 * math.pi)
            col = random.choice([QColor("#38BDF8"), QColor("#FACC15")])
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + math.cos(angle) * 28,
                    y=h - 56 + math.sin(angle) * 24,
                    vx=math.cos(angle) * 1.8,
                    vy=math.sin(angle) * 1.8,
                    life=10,
                    max_life=10,
                    color=col,
                    size=4,
                )
            )
        elif self._state == "ring" and self._tick_counter % 6 == 0:
            rx = cx + (-36 if self._facing_left else 36)
            ry = h - self._sprite_size * 0.72
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=rx + random.uniform(-12, 12),
                    y=ry + random.uniform(-12, 12),
                    vx=random.uniform(-0.4, 0.4),
                    vy=random.uniform(-0.9, -0.3),
                    life=14,
                    max_life=14,
                    color=QColor("#FACC15"),
                    size=4,
                )
            )
        elif self._state == "nap" and self._tick_counter % 20 == 0:
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + random.uniform(8, 22),
                    y=h - self._sprite_size * 0.62,
                    vx=0.45,
                    vy=-1.1,
                    life=34,
                    max_life=34,
                    color=QColor("#93C5FD"),
                    size=random.choice([9, 11]),
                    glyph=random.choice(["Z", "z"]),
                )
            )

    def _on_game_tick(self) -> None:
        """Главный 30 FPS цикл покадровой анимации, прыжков и прогулки."""
        if not self.isVisible():
            return

        self._tick_counter += 1
        self._state_ticks += 1
        self.sprite_stage.step_particles()

        # Если пользователь печатает или открыл меню — остановиться на месте
        if self._is_user_focused() and self._state in ("run", "dash"):
            self._enter_state("idle", 90)

        # Состояние «ИИ думает» — заряженный Spin-Dash на месте
        if self._ai_busy:
            frame = self._get_anim_frame("spin", self._tick_counter // 2)
            self._spawn_state_particles()
            self.sprite_stage.set_frame(frame, self._facing_left, offset_y=0)
            return

        # Активный прыжок (Spin-Dash дуга вверх и обратно ровно на место)
        if self._jump_ticks > 0:
            self._jump_ticks -= 1
            progress = 1.0 - (self._jump_ticks / max(1, self._jump_total))
            arc_y = -int(round(math.sin(progress * math.pi) * 28))
            frame = self._get_anim_frame("spin", self._tick_counter // 2)
            self._spawn_state_particles()
            self.sprite_stage.set_frame(
                frame, self._facing_left, offset_y=arc_y
            )
            return

        # Смена автономного поведения по таймеру
        if not self._dragging and self._state_ticks >= self._state_duration:
            self._choose_next_behavior()

        offset_y = 0
        if self._state == "run":
            if self._settings_mgr.settings.roam_enabled:
                self._move_roaming()
            frame = self._get_anim_frame("run", self._tick_counter // 3)
        elif self._state == "dash":
            if self._settings_mgr.settings.roam_enabled:
                self._move_roaming()
            frame = self._get_anim_frame("spin", self._tick_counter // 2)
        elif self._state == "spin_idle":
            frame = self._get_anim_frame("spin", self._tick_counter // 2)
        elif self._state == "tap":
            seq = [2, 2, 1, 2, 1, 2]
            idx = seq[(self._tick_counter // 5) % len(seq)]
            frame = self._get_anim_frame("idle", idx)
        elif self._state == "ring":
            offset_y = int(round(math.sin(self._tick_counter * 0.2) * 2))
            frame = self._get_anim_frame("idle", 3)
        elif self._state == "yawn":
            frame = self._get_anim_frame("yawn", 0)
        elif self._state == "nap":
            offset_y = int(round(math.sin(self._tick_counter * 0.08) * 1.5))
            frame = self._get_anim_frame("nap", 0)
        else:
            # Спокойная стойка с редким подмигиванием и дыханием
            blink = 1 if (self._tick_counter % 85) in (0, 1, 2) else 0
            offset_y = int(round(math.sin(self._tick_counter * 0.14) * 1.5))
            frame = self._get_anim_frame("idle", blink)

        self._spawn_state_particles()
        self.sprite_stage.set_frame(
            frame, self._facing_left, offset_y=offset_y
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
        self.send_btn.setText(".." if busy else "▶")
        if busy:
            self._enter_state("ai_think", 999)
        else:
            self._enter_state("idle", 120)

    def set_pose(self, pose: str) -> None:
        """Устанавливает конкретную позу/состояние анимации."""
        if pose in ("idle", "ring", "tap", "yawn", "nap", "run", "dash"):
            self._enter_state(pose, 110)

    def _apply_scale_geometry(
        self, scale: float, keep_anchor: bool = True
    ) -> None:
        """Пересчитывает холст под масштаб, удерживая ноги Соника на месте."""
        anchor_cx = self.x() + self.width() // 2
        anchor_bottom = self.y() + self.height()

        clamped = clamp_scale(scale)
        self._sprite_size = int(round(self.BASE_SPRITE_SIZE * clamped))
        stage_w = max(220, self._sprite_size + 56)
        stage_h = self._sprite_size + self.JUMP_HEADROOM

        self.sprite_stage.setFixedSize(stage_w, stage_h)

        canvas_w = max(self.BUBBLE_SLOT_W + 12, stage_w + 12)
        canvas_h = self.BUBBLE_SLOT_H + stage_h + self.CHAT_BAR_H + 18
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
            self.say(f"РАЗМЕР: {pct}%!", duration_ms=2200)

    def apply_settings(self) -> None:
        """Обновляет масштабированные кадры и текст в строке чата."""
        self._rebuild_scaled_cache()
        name = self._settings_mgr.settings.name
        if name == "Соник":
            self.chat_input.setPlaceholderText("> СПРОСИ У СОНИКА...")
        else:
            self.chat_input.setPlaceholderText(f"> СПРОСИ У {name.upper()}...")
        frame = self._get_anim_frame("idle", 0)
        self.sprite_stage.set_frame(frame, self._facing_left, offset_y=0)

    def _fit_bubble_height(self) -> None:
        """Подгоняет высоту облачка под текст внутри фиксированного слота."""
        inner_w = self.bubble_frame.width() - 44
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
            self._enter_state("idle", 120)
        self._bubble_timer.stop()
        if self._fade_anim is not None:
            self._fade_anim.stop()

        self.speech_label.setText(text)
        self._fit_bubble_height()
        self.bubble_frame.show()

        fade_in = QPropertyAnimation(self._bubble_opacity, b"opacity", self)
        fade_in.setDuration(140)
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
        fade_out.setDuration(200)
        fade_out.setStartValue(self._bubble_opacity.opacity())
        fade_out.setEndValue(0.0)
        fade_out.setEasingCurve(QEasingCurve.Type.InCubic)
        fade_out.finished.connect(self.bubble_frame.hide)
        self._fade_anim = fade_out
        fade_out.start()

    def play_bounce(self) -> None:
        """Запускает прыжок Spin-Dash по параболе строго внутри сцены."""
        self._jump_ticks = self._jump_total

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
            self._enter_state("idle", 100)
            self.sprite_stage.setCursor(Qt.CursorShape.ClosedHandCursor)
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
            self.sprite_stage.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.say(pick_joke(), duration_ms=4500, bounce=True)
            event.accept()

    def show_context_menu(self, global_pos: QPoint) -> None:
        """Открывает ретро-контекстное меню действий помощника."""
        self._menu_open = True
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)

        act_run = QAction("▶  ВЫПОЛНИТЬ КОМАНДУ", menu)
        act_run.triggered.connect(self.run_requested.emit)
        menu.addAction(act_run)

        act_create = QAction("+  СОЗДАТЬ КОМАНДУ", menu)
        act_create.triggered.connect(self.create_requested.emit)
        menu.addAction(act_create)

        if self._commands_provider is not None:
            commands = self._commands_provider()
            if commands:
                quick_menu = menu.addMenu("⚡ БЫСТРЫЙ ЗАПУСК")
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

        act_joke = QAction("★  КИНУТЬ ПРИКОЛ", menu)
        act_joke.triggered.connect(
            lambda: self.say(pick_joke(), duration_ms=4500, bounce=True)
        )
        menu.addAction(act_joke)

        act_roam = QAction("»  ГУЛЯТЬ ПО ЭКРАНУ", menu)
        act_roam.setCheckable(True)
        act_roam.setChecked(self._settings_mgr.settings.roam_enabled)
        act_roam.triggered.connect(self.toggle_roam)
        menu.addAction(act_roam)

        act_jokes_toggle = QAction("[] РЕЖИМ ШУТОК", menu)
        act_jokes_toggle.setCheckable(True)
        act_jokes_toggle.setChecked(self._settings_mgr.settings.jokes_enabled)
        act_jokes_toggle.triggered.connect(self.toggle_jokes)
        menu.addAction(act_jokes_toggle)

        act_ai_clear = QAction("×  ОЧИСТИТЬ ПАМЯТЬ ИИ", menu)
        act_ai_clear.triggered.connect(self.ai_clear_requested.emit)
        menu.addAction(act_ai_clear)

        act_ai_key = QAction("#  НАСТРОИТЬ API-КЛЮЧ", menu)
        act_ai_key.triggered.connect(self.ai_config_requested.emit)
        menu.addAction(act_ai_key)

        menu.addSeparator()

        cur_scale = self._settings_mgr.settings.scale
        cur_pct = int(round(cur_scale * 100))
        size_menu = menu.addMenu(f"[] РАЗМЕР ({cur_pct}%)")
        size_menu.setStyleSheet(MENU_QSS)

        act_bigger = QAction("+  УВЕЛИЧИТЬ (+15%)", size_menu)
        act_bigger.triggered.connect(
            lambda: self.set_scale(cur_scale + 0.15, announce=True)
        )
        size_menu.addAction(act_bigger)

        act_smaller = QAction("-  УМЕНЬШИТЬ (-15%)", size_menu)
        act_smaller.triggered.connect(
            lambda: self.set_scale(cur_scale - 0.15, announce=True)
        )
        size_menu.addAction(act_smaller)
        size_menu.addSeparator()

        presets = [
            ("МАЛЕНЬКИЙ (70%)", 0.7),
            ("ОБЫЧНЫЙ (100%)", 1.0),
            ("БОЛЬШОЙ (130%)", 1.3),
            ("ГИГАНТ (160%)", 1.6),
        ]
        for label, val in presets:
            p_act = QAction(label, size_menu)
            p_act.setCheckable(True)
            p_act.setChecked(abs(cur_scale - val) < 0.05)
            p_act.triggered.connect(
                lambda _chk=False, s=val: self.set_scale(s, announce=True)
            )
            size_menu.addAction(p_act)

        act_img = QAction("[] СМЕНИТЬ КАРТИНКУ", menu)
        act_img.triggered.connect(self.change_image)
        menu.addAction(act_img)

        act_name = QAction("[] СМЕНИТЬ ИМЯ", menu)
        act_name.triggered.connect(self.change_name)
        menu.addAction(act_name)

        act_reset = QAction("↺  ВЕРНУТЬ ПИКСЕЛЬ-СОНИКА", menu)
        act_reset.triggered.connect(self.reset_character)
        menu.addAction(act_reset)

        menu.addSeparator()

        act_hide = QAction("▼  СВЕРНУТЬ В ТРЕЙ", menu)
        act_hide.triggered.connect(self.hide_requested.emit)
        menu.addAction(act_hide)

        act_quit = QAction("×  ВЫХОД", menu)
        act_quit.triggered.connect(self.quit_requested.emit)
        menu.addAction(act_quit)

        try:
            menu.exec(global_pos)
        finally:
            self._menu_open = False

    def toggle_roam(self, checked: bool) -> None:
        """Включает или отключает бег Соника по экрану."""
        self._settings_mgr.settings.roam_enabled = checked
        self._settings_mgr.save()
        if checked:
            self._enter_state("run", 75)
            self.say("ПОГНАЛИ БЕГАТЬ ПО ЭКРАНУ!", duration_ms=3000)
        else:
            self._enter_state("idle", 120)
            self.say("СТОЮ НА ПОСТУ — НИ ШАГУ В СТОРОНУ!", duration_ms=3000)

    def toggle_jokes(self, checked: bool) -> None:
        """Включает или отключает речевые облачка с шутками."""
        self._settings_mgr.settings.jokes_enabled = checked
        self._settings_mgr.save()
        if not checked:
            self.hide_speech()
        else:
            self.say("РЕЖИМ ШУТОК СНОВА ВКЛЮЧЁН!", duration_ms=3500)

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
        self.say("НОВЫЙ СКИН ЗАГРУЖЕН!", duration_ms=3500)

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
            self.say(
                f"ТЕПЕРЬ Я — {new_name.strip().upper()}!", duration_ms=3500
            )

    def reset_character(self) -> None:
        """Возвращает 16-битного Соника, имя и размер 100%."""
        self._settings_mgr.settings.name = "Соник"
        self._settings_mgr.settings.image_path = ""
        self._settings_mgr.settings.scale = 1.0
        self._apply_scale_geometry(1.0, keep_anchor=True)
        self._settings_mgr.settings.pos_x = self.x()
        self._settings_mgr.settings.pos_y = self.y()
        self._settings_mgr.save()
        self.apply_settings()
        self.say("16-BIT СОНИК СНОВА В СТРОЮ!", duration_ms=3500)
