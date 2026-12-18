"""16-bit ретро-пиксельный Шэдоу: скейт, Хаос-Контроль, Супер Шэдоу, ИИ."""

from dataclasses import dataclass
import math
from pathlib import Path
import random
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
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
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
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

RETRO_FONT = (
    "'Consolas', 'DejaVu Sans Mono', 'Ubuntu Mono', 'Courier New', monospace"
)

CHAOS_EMERALDS = [
    QColor("#EF4444"),  # Красный
    QColor("#3B82F6"),  # Синий
    QColor("#FACC15"),  # Жёлтый
    QColor("#22C55E"),  # Зелёный
    QColor("#22D3EE"),  # Голубой
    QColor("#A855F7"),  # Фиолетовый
    QColor("#F8FAFC"),  # Белый
]

MENU_QSS = (
    "QMenu {"
    "  background-color: #090912;"
    "  color: #F8FAFC;"
    "  border: 2px solid #EF4444;"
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
    "  background-color: #991B1B;"
    "  color: #FACC15;"
    "  border: 1px solid #FACC15;"
    "}"
    "QMenu::separator {"
    "  height: 2px;"
    "  background: #2A1624;"
    "  margin: 4px 6px;"
    "}"
)

SCROLL_QSS = (
    "QScrollArea { background: transparent; border: none; }"
    "QScrollBar:vertical {"
    "  background: #090912; width: 6px; margin: 2px 0;"
    "}"
    "QScrollBar::handle:vertical {"
    "  background: #EF4444; border: none;"
    "}"
    "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
    "  height: 0px;"
    "}"
)


@dataclass
class PixelParticle:
    """Пиксельная частица (пламя ботинок, Копьё Хаоса, искры, энергия)."""

    x: float
    y: float
    vx: float
    vy: float
    life: int
    max_life: int
    color: QColor
    size: int = 4
    width: int = 0
    glyph: str = ""


def _draw_chaos_emerald(
    painter: QPainter, cx: int, cy: int, color: QColor
) -> None:
    """Рисует 16-битный пиксельный Изумруд Хаоса с бликом."""
    outline = QColor("#090912")
    painter.fillRect(cx - 5, cy - 8, 10, 16, outline)
    painter.fillRect(cx - 7, cy - 4, 14, 8, outline)
    painter.fillRect(cx - 3, cy - 6, 6, 12, color)
    painter.fillRect(cx - 5, cy - 2, 10, 4, color)
    painter.fillRect(cx - 2, cy - 5, 3, 3, QColor("#FFFFFF"))


class PixelSpriteStage(QWidget):
    """Сцена 30 FPS: спрайты Шэдоу, 7 Изумрудов, Хаос-Контроль и частицы."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._pixmap: Optional[QPixmap] = None
        self._facing_left = False
        self._offset_y = 0
        self._super_aura = False
        self._hide_sprite = False
        self._warp_radius = 0
        self._emerald_progress = -1.0
        self._emerald_angle = 0.0
        self._particles: List[PixelParticle] = []

    def set_frame(
        self,
        pixmap: Optional[QPixmap],
        facing_left: bool = False,
        offset_y: int = 0,
        super_aura: bool = False,
        hide_sprite: bool = False,
        warp_radius: int = 0,
        emerald_progress: float = -1.0,
        emerald_angle: float = 0.0,
    ) -> None:
        self._pixmap = pixmap
        self._facing_left = facing_left
        self._offset_y = offset_y
        self._super_aura = super_aura
        self._hide_sprite = hide_sprite
        self._warp_radius = warp_radius
        self._emerald_progress = emerald_progress
        self._emerald_angle = emerald_angle
        self.update()

    def spawn_particle(self, particle: PixelParticle) -> None:
        if len(self._particles) < 48:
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

    def _emerald_positions(self) -> List[tuple]:
        if self._emerald_progress < 0.0:
            return []
        cx = self.width() / 2.0
        cy = self.height() * 0.56
        shrink = max(0.22, 1.0 - self._emerald_progress * 0.78)
        rx = min(self.width() * 0.42, 82.0) * shrink
        ry = 30.0 * shrink
        items = []
        for idx, col in enumerate(CHAOS_EMERALDS):
            ang = self._emerald_angle + idx * (2.0 * math.pi / 7.0)
            ex = int(round(cx + math.cos(ang) * rx))
            ey = int(round(cy + math.sin(ang) * ry))
            items.append((math.sin(ang) >= 0.0, ex, ey, col))
        return items

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        # Эффект Хаос-Контроля (расширяющееся циановое пиксельное кольцо)
        if self._warp_radius > 0:
            r = self._warp_radius
            cx = self.width() // 2
            cy = int(self.height() * 0.56)
            pen = QPen(QColor(34, 211, 238, 220), 4)
            painter.setPen(pen)
            painter.drawEllipse(cx - r, cy - r, r * 2, r * 2)
            pen2 = QPen(QColor(248, 250, 252, 180), 2)
            painter.setPen(pen2)
            ir = max(4, r - 10)
            painter.drawEllipse(cx - ir, cy - ir, ir * 2, ir * 2)

        emeralds = self._emerald_positions()
        for in_front, ex, ey, col in emeralds:
            if not in_front:
                _draw_chaos_emerald(painter, ex, ey, col)

        if (
            not self._hide_sprite
            and self._pixmap is not None
            and not self._pixmap.isNull()
        ):
            sh_w = max(46, int(self._pixmap.width() * 0.48))
            sh_x = (self.width() - sh_w) // 2
            sh_y = self.height() - 12
            if self._super_aura:
                painter.fillRect(
                    sh_x - 6, sh_y - 2, sh_w + 12, 10, QColor(250, 204, 21, 95)
                )
                painter.fillRect(
                    sh_x, sh_y, sh_w, 6, QColor(254, 240, 138, 180)
                )
            else:
                painter.fillRect(
                    sh_x, sh_y, sh_w, 8, QColor(127, 29, 29, 95)
                )

            pix = self._pixmap
            if self._facing_left:
                pix = pix.transformed(
                    QTransform().scale(-1, 1),
                    Qt.TransformationMode.FastTransformation,
                )
            draw_x = (self.width() - pix.width()) // 2
            draw_y = self.height() - pix.height() - 6 + self._offset_y
            painter.drawPixmap(draw_x, draw_y, pix)

        for in_front, ex, ey, col in emeralds:
            if in_front:
                _draw_chaos_emerald(painter, ex, ey, col)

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
                pw = p.width if p.width > 0 else p.size
                painter.fillRect(int(p.x), int(p.y), pw, p.size, col)
        painter.end()


class CharacterWidget(QWidget):
    """Ретро-пиксельный Шэдоу: скейт, Хаос-Контроль, Супер Шэдоу, ИИ-чат."""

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
    JUMP_HEADROOM = 38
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

        # Игровое состояние 30 FPS
        self._sprite_size = self.BASE_SPRITE_SIZE
        self._raw_frames: Dict[str, List[QPixmap]] = {}
        self._scaled_frames: Dict[str, List[QPixmap]] = {}
        self._state = "emerald"
        self._state_ticks = 0
        self._state_duration = 80
        self._facing_left = False
        self._move_vx = 0.0
        self._jump_ticks = 0
        self._jump_total = 16
        self._tick_counter = 0
        self._super_ticks = 0
        self._emerald_angle = 0.0
        self._teleported_in_state = False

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

        self._single_click_timer = QTimer(self)
        self._single_click_timer.setSingleShot(True)
        self._single_click_timer.timeout.connect(self.toggle_chat_bar)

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

        # 1. Ретро-облачко Шэдоу (чёрный + алый + золото)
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
            "  background-color: #090912;"
            "  border: 2px solid #EF4444;"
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
            "  background-color: #1F121A; color: #FACC15;"
            "  border: 1px solid #EF4444;"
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

        # 2. Пиксельная сцена 30 FPS
        self.sprite_stage = PixelSpriteStage(self)
        self.sprite_stage.setToolTip(
            "Клик — ИИ-чат | 2×ЛКМ — реплика | Тащить — ЛКМ | ПКМ — меню"
        )
        layout.addWidget(
            self.sprite_stage, alignment=Qt.AlignmentFlag.AlignHCenter
        )

        # 3. Нижний слот чата (скрыт по умолчанию — открывается по клику!)
        self.chat_slot = QWidget(self)
        self.chat_slot.setFixedSize(298, self.CHAT_BAR_H)
        chat_slot_lay = QVBoxLayout(self.chat_slot)
        chat_slot_lay.setContentsMargins(0, 0, 0, 0)
        chat_slot_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.chat_bar = QFrame(self.chat_slot)
        self.chat_bar.setFixedSize(296, self.CHAT_BAR_H)
        self.chat_bar.setStyleSheet(
            "QFrame {"
            "  background-color: #090912;"
            "  border: 2px solid #EF4444;"
            "  border-radius: 2px;"
            "}"
        )

        c_row = QHBoxLayout(self.chat_bar)
        c_row.setContentsMargins(8, 3, 4, 3)
        c_row.setSpacing(6)

        self.chat_input = QLineEdit(self.chat_bar)
        self.chat_input.setPlaceholderText("> СПРОСИ У ШЭДОУ...")
        self.chat_input.setStyleSheet(
            "QLineEdit {"
            "  background: transparent; border: none;"
            "  color: #F8FAFC;"
            f"  font-family: {RETRO_FONT};"
            "  font-size: 9pt; font-weight: 700;"
            "}"
        )
        self.chat_input.returnPressed.connect(self._submit_ai_prompt)
        self.chat_input.installEventFilter(self)
        c_row.addWidget(self.chat_input, stretch=1)

        self.send_btn = QPushButton("▶", self.chat_bar)
        self.send_btn.setFixedSize(30, 26)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setToolTip("Отправить вопрос (Enter) | Esc — скрыть")
        self.send_btn.setStyleSheet(
            "QPushButton {"
            "  background-color: #991B1B; color: #FACC15;"
            "  border: 2px solid #FACC15; border-radius: 1px;"
            f"  font-family: {RETRO_FONT};"
            "  font-size: 9.5pt; font-weight: 700;"
            "}"
            "QPushButton:hover { background-color: #DC2626; color: #FFF; }"
            "QPushButton:disabled { background-color: #27272A; }"
        )
        self.send_btn.clicked.connect(self._submit_ai_prompt)
        c_row.addWidget(self.send_btn)

        self.chat_bar.hide()
        chat_slot_lay.addWidget(self.chat_bar)
        layout.addWidget(
            self.chat_slot, alignment=Qt.AlignmentFlag.AlignHCenter
        )

    def eventFilter(self, obj, event) -> bool:
        """Скрывает строку чата по клавише Esc."""
        if (
            obj is self.chat_input
            and event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Escape
        ):
            self.hide_chat_bar()
            return True
        return super().eventFilter(obj, event)

    def show_chat_bar(self) -> None:
        """Показывает строку ИИ-чата под Шэдоу и ставит фокус ввода."""
        self.chat_bar.show()
        self.activateWindow()
        self.chat_input.setFocus()
        if self._state in ("skate", "dash", "super_fly", "super_dash"):
            target = "super_hover" if self._super_ticks > 0 else "idle"
            self._enter_state(target, 120)

    def hide_chat_bar(self) -> None:
        """Прячет строку ИИ-чата, оставляя на рабочем столе только Шэдоу."""
        self.chat_bar.hide()
        self.chat_input.clearFocus()

    def toggle_chat_bar(self) -> None:
        """Переключает видимость строки ИИ-чата по одиночному клику."""
        if self.chat_bar.isVisible():
            self.hide_chat_bar()
        else:
            self.show_chat_bar()

    def _using_default_character(self) -> bool:
        raw = self._settings_mgr.settings.image_path
        return not raw or not Path(raw).is_file()

    def _load_raw_sprites(self) -> None:
        """Загружает все 27 16-битных кадров Шэдоу из assets/shadow/."""
        shadow_dir = self._default_image.parent / "shadow"
        groups = {
            "idle": [f"idle_{i}.png" for i in range(4)],
            "skate": [f"skate_{i}.png" for i in range(4)],
            "spin": [f"spin_{i}.png" for i in range(8)],
            "powerup": ["powerup_0.png"],
            "super_idle": ["super_idle_0.png"],
            "super_fly": ["super_fly_0.png"],
            "super_spin": [f"super_spin_{i}.png" for i in range(8)],
        }
        self._raw_frames.clear()
        for key, files in groups.items():
            loaded = []
            for fname in files:
                fpath = shadow_dir / fname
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
        if not self._using_default_character():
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
            or self.chat_bar.isVisible()
            or self.chat_input.hasFocus()
        )

    def _enter_state(self, state: str, duration_ticks: int) -> None:
        self._state = state
        self._state_ticks = 0
        self._state_duration = duration_ticks
        self._teleported_in_state = False
        if state == "skate":
            self._move_vx = (-1.0 if self._facing_left else 1.0) * 4.4
        elif state == "dash":
            self._move_vx = (-1.0 if self._facing_left else 1.0) * 7.2
        elif state == "super_fly":
            self._move_vx = (-1.0 if self._facing_left else 1.0) * 5.8
        elif state == "super_dash":
            self._move_vx = (-1.0 if self._facing_left else 1.0) * 8.4
        else:
            self._move_vx = 0.0

    def trigger_chaos_control(self, announce: bool = True) -> None:
        """Запускает фирменный телепорт Хаос-Контроль со вспышкой."""
        if not self._using_default_character():
            return
        self._enter_state("chaos_control", 46)
        if announce:
            self.say(
                "ХАОС-КОНТРОЛЬ!", duration_ms=2600, bounce=False, force=True
            )

    def trigger_chaos_spear(self, announce: bool = True) -> None:
        """Запускает залп золотых пиксельных Копий Хаоса."""
        if not self._using_default_character():
            return
        self._enter_state("chaos_spear", 60)
        if announce:
            self.say(
                "КОПЬЁ ХАОСА!", duration_ms=2600, bounce=False, force=True
            )

    def trigger_super_shadow(self, announce: bool = True) -> None:
        """Запускает трансформацию с 7 Изумрудами Хаоса в Супер Шэдоу."""
        if not self._using_default_character():
            return
        self._emerald_angle = 0.0
        self._enter_state("transform", 72)
        if announce:
            self.say(
                "7 ИЗУМРУДОВ ХАОСА... ПОЗНАЙ СИЛУ СУПЕР ШЭДОУ!",
                duration_ms=4200,
                bounce=False,
                force=True,
            )

    def _burst_particles(
        self, colors: List[QColor], count: int = 16
    ) -> None:
        cx = self.sprite_stage.width() / 2.0
        cy = self.sprite_stage.height() * 0.55
        for i in range(count):
            ang = i * (2.0 * math.pi / count) + random.uniform(-0.15, 0.15)
            spd = random.uniform(2.2, 5.0)
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx,
                    y=cy,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    life=18,
                    max_life=18,
                    color=random.choice(colors),
                    size=random.choice([4, 6]),
                )
            )

    def _perform_teleport_jump(self) -> None:
        """Телепортирует Шэдоу в случайную точку по X на экране."""
        if not self._settings_mgr.settings.roam_enabled:
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        min_x = area.left() + 20
        max_x = max(min_x, area.right() - self.width() - 20)
        shift = random.choice([-1, 1]) * random.randint(180, 380)
        target_x = self.x() + shift
        if target_x < min_x or target_x > max_x:
            target_x = random.randint(min_x, max_x)
        self._facing_left = target_x < self.x()
        self.move(target_x, self.y())

    def _choose_next_behavior(self) -> None:
        """Выбирает следующее автономное действие в характере Шэдоу."""
        if not self._using_default_character():
            self._enter_state("idle", 120)
            return

        if self._state == "transform":
            self._super_ticks = 360
            self._burst_particles(
                [QColor("#FACC15"), QColor("#FEF08A"), QColor("#EF4444")], 18
            )
            self._enter_state("super_hover", 75)
            return

        if self._super_ticks > 0:
            roam = self._settings_mgr.settings.roam_enabled
            if roam and not self._is_user_focused():
                nxt = random.choice(
                    ["super_fly", "super_dash", "super_hover"]
                )
                if nxt in ("super_fly", "super_dash"):
                    self._facing_left = random.choice([True, False])
                    self._enter_state(nxt, 52 if nxt == "super_fly" else 34)
                    return
            self._enter_state("super_hover", 80)
            return

        roam = self._settings_mgr.settings.roam_enabled
        if self._state in ("skate", "dash", "chaos_control"):
            self._enter_state(
                random.choice(["idle", "emerald", "brood", "meditate"]),
                random.randint(70, 125),
            )
            return

        if roam and not self._is_user_focused():
            pool = [
                "skate", "skate", "dash", "chaos_control", "chaos_spear",
                "emerald", "brood", "meditate", "transform", "idle",
            ]
        else:
            pool = [
                "emerald", "brood", "meditate", "chaos_spear",
                "chaos_control", "spin_idle", "transform", "idle",
            ]

        choice = random.choice(pool)
        if choice == "transform":
            self.trigger_super_shadow(announce=False)
        elif choice == "chaos_control":
            self.trigger_chaos_control(announce=False)
        elif choice == "chaos_spear":
            self.trigger_chaos_spear(announce=False)
        elif choice in ("skate", "dash"):
            self._facing_left = random.choice([True, False])
            dur = random.randint(46, 92) if choice == "skate" else 32
            self._enter_state(choice, dur)
        elif choice == "meditate":
            self._enter_state("meditate", random.randint(115, 165))
        elif choice == "spin_idle":
            self._enter_state("spin_idle", 42)
        else:
            self._enter_state(choice, random.randint(80, 125))

    def _move_roaming(self) -> None:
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
        w = self.sprite_stage.width()
        h = self.sprite_stage.height()
        cx = w / 2.0
        is_super = self._super_ticks > 0 or self._state == "transform"

        if self._state == "skate" and self._tick_counter % 2 == 0:
            dir_x = 1.0 if self._facing_left else -1.0
            col = random.choice(
                [QColor("#F97316"), QColor("#FACC15"), QColor("#EF4444")]
            )
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + dir_x * (self._sprite_size * 0.24),
                    y=h - 18 + random.uniform(-4, 2),
                    vx=dir_x * random.uniform(2.0, 3.8),
                    vy=random.uniform(-0.7, 0.3),
                    life=11,
                    max_life=11,
                    color=col,
                    size=5,
                )
            )
        elif self._state in ("dash", "super_fly", "super_dash"):
            if self._tick_counter % 3 == 0:
                dir_x = 1.0 if self._facing_left else -1.0
                if is_super:
                    col = random.choice(
                        [QColor("#FACC15"), QColor("#FEF08A")]
                    )
                else:
                    col = random.choice(
                        [QColor("#EF4444"), QColor("#FACC15")]
                    )
                y_off = 52 if self._state == "super_fly" else 22
                self.sprite_stage.spawn_particle(
                    PixelParticle(
                        x=cx + dir_x * (self._sprite_size * 0.24),
                        y=h - y_off + random.uniform(-10, 6),
                        vx=dir_x * random.uniform(1.5, 3.2),
                        vy=random.uniform(-0.8, 0.4),
                        life=13,
                        max_life=13,
                        color=col,
                        size=5,
                    )
                )
        elif self._state == "chaos_spear" and self._tick_counter % 7 == 0:
            dir_x = -1.0 if self._facing_left else 1.0
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + dir_x * 26,
                    y=h - self._sprite_size * 0.56 + random.uniform(-14, 14),
                    vx=dir_x * 7.8,
                    vy=random.uniform(-0.4, 0.4),
                    life=14,
                    max_life=14,
                    color=random.choice(
                        [QColor("#FACC15"), QColor("#FEF08A")]
                    ),
                    size=4,
                    width=18,
                )
            )
        elif is_super and self._tick_counter % 3 == 0:
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + random.uniform(-44, 44),
                    y=h - random.uniform(22, 118),
                    vx=random.uniform(-0.6, 0.6),
                    vy=random.uniform(-2.0, -0.7),
                    life=16,
                    max_life=16,
                    color=random.choice(
                        [QColor("#FACC15"), QColor("#EF4444")]
                    ),
                    size=random.choice([4, 5]),
                )
            )
        elif (
            self._state in ("spin_idle", "ai_think")
            or self._jump_ticks > 0
        ) and self._tick_counter % 3 == 0:
            ang = random.uniform(0, 2 * math.pi)
            col = random.choice([QColor("#EF4444"), QColor("#FACC15")])
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + math.cos(ang) * 28,
                    y=h - 56 + math.sin(ang) * 24,
                    vx=math.cos(ang) * 1.9,
                    vy=math.sin(ang) * 1.9,
                    life=10,
                    max_life=10,
                    color=col,
                    size=4,
                )
            )
        elif self._state == "emerald" and self._tick_counter % 6 == 0:
            rx = cx + (-34 if self._facing_left else 34)
            ry = h - self._sprite_size * 0.68
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=rx + random.uniform(-14, 14),
                    y=ry + random.uniform(-14, 14),
                    vx=random.uniform(-0.4, 0.4),
                    vy=random.uniform(-1.0, -0.3),
                    life=15,
                    max_life=15,
                    color=random.choice(
                        [QColor("#22C55E"), QColor("#22D3EE")]
                    ),
                    size=4,
                )
            )
        elif self._state == "meditate" and self._tick_counter % 9 == 0:
            self.sprite_stage.spawn_particle(
                PixelParticle(
                    x=cx + random.uniform(-34, 34),
                    y=h - random.uniform(20, 70),
                    vx=random.uniform(-0.3, 0.3),
                    vy=random.uniform(-1.3, -0.6),
                    life=24,
                    max_life=24,
                    color=random.choice(
                        [QColor("#EF4444"), QColor("#A855F7")]
                    ),
                    size=4,
                )
            )

    def _on_game_tick(self) -> None:
        """Главный 30 FPS цикл анимаций Шэдоу, Изумрудов и Хаос-Контроля."""
        if not self.isVisible():
            return

        self._tick_counter += 1
        self._state_ticks += 1
        self.sprite_stage.step_particles()

        if self._super_ticks > 0:
            self._super_ticks -= 1
            if self._super_ticks == 0 and self._state.startswith("super_"):
                self._enter_state("idle", 100)

        if self._is_user_focused() and self._state in (
            "skate", "dash", "super_fly", "super_dash", "chaos_control"
        ):
            nxt = "super_hover" if self._super_ticks > 0 else "idle"
            self._enter_state(nxt, 90)

        is_super = self._super_ticks > 0
        spin_group = "super_spin" if is_super else "spin"

        if self._ai_busy:
            frame = self._get_anim_frame(spin_group, self._tick_counter // 2)
            self._spawn_state_particles()
            self.sprite_stage.set_frame(
                frame, self._facing_left, offset_y=0, super_aura=is_super
            )
            return

        if self._jump_ticks > 0:
            self._jump_ticks -= 1
            progress = 1.0 - (self._jump_ticks / max(1, self._jump_total))
            arc_y = -int(round(math.sin(progress * math.pi) * 30))
            frame = self._get_anim_frame(spin_group, self._tick_counter // 2)
            self._spawn_state_particles()
            self.sprite_stage.set_frame(
                frame, self._facing_left, offset_y=arc_y, super_aura=is_super
            )
            return

        if not self._dragging and self._state_ticks >= self._state_duration:
            self._choose_next_behavior()

        offset_y = 0
        em_progress = -1.0
        super_aura = is_super
        hide_sprite = False
        warp_radius = 0

        if self._state == "transform":
            em_progress = min(
                1.0, self._state_ticks / max(1, self._state_duration)
            )
            self._emerald_angle += 0.14 + em_progress * 0.24
            super_aura = True
            offset_y = -int(round(em_progress * 10))
            flash_sup = em_progress > 0.65 and (self._tick_counter % 4) < 2
            grp = "super_idle" if flash_sup else "powerup"
            frame = self._get_anim_frame(grp, 0)
        elif self._state == "chaos_control":
            frame = self._get_anim_frame("idle", 3)
            t = self._state_ticks
            if t < 16:
                warp_radius = int(12 + t * 4.5)
            elif t < 26:
                hide_sprite = True
                warp_radius = max(0, int(84 - (t - 16) * 7))
                if not self._teleported_in_state and t == 20:
                    self._teleported_in_state = True
                    self._perform_teleport_jump()
                    self._burst_particles(
                        [QColor("#22D3EE"), QColor("#22C55E")], 14
                    )
            else:
                warp_radius = max(0, int((t - 26) * 4.2))
                if t > 38:
                    warp_radius = 0
        elif self._state == "chaos_spear":
            offset_y = -int(round(abs(math.sin(self._tick_counter * 0.3)) * 3))
            frame = self._get_anim_frame("powerup", 0)
        elif self._state == "super_hover":
            offset_y = -8 + int(round(math.sin(self._tick_counter * 0.18) * 5))
            frame = self._get_anim_frame("super_idle", 0)
        elif self._state == "super_fly":
            if self._settings_mgr.settings.roam_enabled:
                self._move_roaming()
            offset_y = -10 + int(
                round(math.sin(self._tick_counter * 0.25) * 4)
            )
            frame = self._get_anim_frame("super_fly", 0)
        elif self._state == "super_dash":
            if self._settings_mgr.settings.roam_enabled:
                self._move_roaming()
            frame = self._get_anim_frame("super_spin", self._tick_counter // 2)
        elif self._state == "skate":
            if self._settings_mgr.settings.roam_enabled:
                self._move_roaming()
            frame = self._get_anim_frame("skate", self._tick_counter // 3)
        elif self._state == "dash":
            if self._settings_mgr.settings.roam_enabled:
                self._move_roaming()
            frame = self._get_anim_frame("spin", self._tick_counter // 2)
        elif self._state == "spin_idle":
            frame = self._get_anim_frame("spin", self._tick_counter // 2)
        elif self._state == "emerald":
            offset_y = int(round(math.sin(self._tick_counter * 0.18) * 2))
            frame = self._get_anim_frame("idle", 3)
        elif self._state == "meditate":
            offset_y = -7 + int(round(math.sin(self._tick_counter * 0.12) * 4))
            frame = self._get_anim_frame("idle", 1)
        elif self._state == "brood":
            idx = 2 if (self._state_ticks // 28) % 2 == 0 else 0
            offset_y = int(round(math.sin(self._tick_counter * 0.14) * 1.5))
            frame = self._get_anim_frame("idle", idx)
        else:
            blink = 1 if (self._tick_counter % 85) in (0, 1, 2) else 0
            offset_y = int(round(math.sin(self._tick_counter * 0.14) * 1.5))
            frame = self._get_anim_frame("idle", blink)

        self._spawn_state_particles()
        self.sprite_stage.set_frame(
            frame,
            self._facing_left,
            offset_y=offset_y,
            super_aura=super_aura,
            hide_sprite=hide_sprite,
            warp_radius=warp_radius,
            emerald_progress=em_progress,
            emerald_angle=self._emerald_angle,
        )

    def _submit_ai_prompt(self) -> None:
        if self._ai_busy:
            return
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()
        self.hide_chat_bar()
        self.ai_prompt_submitted.emit(text)

    def set_chat_busy(self, busy: bool) -> None:
        """Переключает состояние ИИ-чата на время запроса."""
        self._ai_busy = busy
        self.send_btn.setEnabled(not busy)
        self.chat_input.setEnabled(not busy)
        self.send_btn.setText(".." if busy else "▶")
        if busy:
            self._enter_state("ai_think", 999)
        else:
            nxt = "super_hover" if self._super_ticks > 0 else "emerald"
            self._enter_state(nxt, 95)

    def set_pose(self, pose: str) -> None:
        if pose == "transform":
            self.trigger_super_shadow(announce=False)
        else:
            self._enter_state(pose, 100)

    def _apply_scale_geometry(
        self, scale: float, keep_anchor: bool = True
    ) -> None:
        anchor_cx = self.x() + self.width() // 2
        anchor_bottom = self.y() + self.height()

        clamped = clamp_scale(scale)
        self._sprite_size = int(round(self.BASE_SPRITE_SIZE * clamped))
        stage_w = max(230, self._sprite_size + 66)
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
        screen = QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            max_x = max(area.left(), area.right() - self.width())
            max_y = max(area.top(), area.bottom() - self.height())
            pos_x = min(max(pos_x, area.left()), max_x)
            pos_y = min(max(pos_y, area.top()), max_y)
        self.move(pos_x, pos_y)

    def _restore_position(self) -> None:
        self._move_clamped(
            self._settings_mgr.settings.pos_x,
            self._settings_mgr.settings.pos_y,
        )

    def set_scale(self, new_scale: float, announce: bool = False) -> None:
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
            self.say(f"МАСШТАБ: {pct}%.", duration_ms=2200)

    def apply_settings(self) -> None:
        self._rebuild_scaled_cache()
        name = self._settings_mgr.settings.name
        if name == "Шэдоу":
            self.chat_input.setPlaceholderText("> СПРОСИ У ШЭДОУ...")
        else:
            self.chat_input.setPlaceholderText(f"> СПРОСИ У {name.upper()}...")
        frame = self._get_anim_frame("idle", 0)
        self.sprite_stage.set_frame(frame, self._facing_left, offset_y=0)

    def _fit_bubble_height(self) -> None:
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
        if (
            not force
            and not self._settings_mgr.settings.jokes_enabled
            and duration_ms > 0
        ):
            return
        if not self._ai_busy and self._state not in (
            "transform", "chaos_control", "chaos_spear"
        ):
            nxt = "super_hover" if self._super_ticks > 0 else "emerald"
            self._enter_state(nxt, 95)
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
        self._jump_ticks = self._jump_total

    def wheelEvent(self, event: QWheelEvent) -> None:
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
            self._single_click_timer.stop()
            if self._state != "transform":
                nxt = "super_hover" if self._super_ticks > 0 else "idle"
                self._enter_state(nxt, 100)
            self.sprite_stage.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.move(cur - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging:
                self._settings_mgr.settings.pos_x = self.x()
                self._settings_mgr.settings.pos_y = self.y()
                self._settings_mgr.save()
            else:
                local_pos = event.position().toPoint()
                s_pos = self.sprite_stage.mapFrom(self, local_pos)
                if self.sprite_stage.rect().contains(s_pos):
                    self._single_click_timer.start(220)
            self._drag_offset = None
            self._press_global = None
            self._dragging = False
            self.sprite_stage.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._single_click_timer.stop()
            self.say(pick_joke(), duration_ms=4500, bounce=True)
            event.accept()

    def show_context_menu(self, global_pos: QPoint) -> None:
        self._menu_open = True
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)

        act_chat = QAction(">  СПРОСИТЬ У ШЭДОУ (ИИ)", menu)
        act_chat.triggered.connect(self.show_chat_bar)
        menu.addAction(act_chat)

        act_super = QAction("★  СУПЕР ШЭДОУ (7 ИЗУМРУДОВ)", menu)
        act_super.triggered.connect(
            lambda: self.trigger_super_shadow(announce=True)
        )
        menu.addAction(act_super)

        act_cc = QAction("⚡ ХАОС-КОНТРОЛЬ (ТЕЛЕПОРТ)", menu)
        act_cc.triggered.connect(
            lambda: self.trigger_chaos_control(announce=True)
        )
        menu.addAction(act_cc)

        act_cs = QAction("»  КОПЬЁ ХАОСА", menu)
        act_cs.triggered.connect(
            lambda: self.trigger_chaos_spear(announce=True)
        )
        menu.addAction(act_cs)

        menu.addSeparator()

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

        act_joke = QAction("★  РЕПЛИКА ШЭДОУ", menu)
        act_joke.triggered.connect(
            lambda: self.say(pick_joke(), duration_ms=4500, bounce=True)
        )
        menu.addAction(act_joke)

        act_roam = QAction("»  СКОЛЬЗИТЬ ПО ЭКРАНУ", menu)
        act_roam.setCheckable(True)
        act_roam.setChecked(self._settings_mgr.settings.roam_enabled)
        act_roam.triggered.connect(self.toggle_roam)
        menu.addAction(act_roam)

        act_jokes_toggle = QAction("[] РЕЖИМ РЕПЛИК", menu)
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

        act_reset = QAction("↺  ВЕРНУТЬ ШЭДОУ ПО УМОЛЧАНИЮ", menu)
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
        self._settings_mgr.settings.roam_enabled = checked
        self._settings_mgr.save()
        if checked:
            self._enter_state("skate", 75)
            self.say("РЕАКТИВНЫЕ БОТИНКИ АКТИВНЫ.", duration_ms=3000)
        else:
            self._enter_state("idle", 120)
            self.say("ОСТАЮСЬ НА ПОЗИЦИИ.", duration_ms=3000)

    def toggle_jokes(self, checked: bool) -> None:
        self._settings_mgr.settings.jokes_enabled = checked
        self._settings_mgr.save()
        if not checked:
            self.hide_speech()
        else:
            self.say("РЕЖИМ РЕПЛИК АКТИВЕН.", duration_ms=3500)

    def change_image(self) -> None:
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
        self.say("ОБРАЗ ОБНОВЛЁН.", duration_ms=3500)

    def change_name(self) -> None:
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
                f"ИМЯ ПРИНЯТО: {new_name.strip().upper()}.", duration_ms=3500
            )

    def reset_character(self) -> None:
        self._settings_mgr.settings.name = "Шэдоу"
        self._settings_mgr.settings.image_path = ""
        self._settings_mgr.settings.scale = 1.0
        self._super_ticks = 0
        self._apply_scale_geometry(1.0, keep_anchor=True)
        self._settings_mgr.settings.pos_x = self.x()
        self._settings_mgr.settings.pos_y = self.y()
        self._settings_mgr.save()
        self.apply_settings()
        self.say("ШЭДОУ СНОВА В СТРОЮ.", duration_ms=3500)
