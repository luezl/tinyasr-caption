import time

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSlider,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import config

FONT_FAMILY = "Microsoft YaHei UI"

OVERLAY_QSS = """
QFrame#subCard {
    background: qlineargradient(x1:0, y1:0, x2:0.3, y2:1,
        stop:0 rgba(26, 30, 42, 242),
        stop:0.55 rgba(16, 19, 27, 246),
        stop:1 rgba(10, 12, 18, 250));
    border-radius: 18px;
    border: 1px solid rgba(255, 255, 255, 26);
}
"""

CONTROL_QSS = """
QFrame#mainCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #12161d, stop:1 #0d1015);
    border-radius: 18px;
    border: 1px solid rgba(255, 255, 255, 18);
}
QLabel { color: #e7ecf4; background: transparent; }
QLabel#title { font-size: 17px; font-weight: 600; }
QLabel#subtitle { color: #7f8a9c; font-size: 11px; }
QLabel#section { color: #7f8a9c; font-size: 11px; font-weight: 600; letter-spacing: 1px; }
QLabel#field { color: #a7b1c2; font-size: 12px; }
QLabel#hint { color: #6c7688; font-size: 11px; }
QFrame#card2 {
    background: #181c25;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 10);
}
QComboBox {
    background: #202632;
    color: #e7ecf4;
    border: 1px solid #2c3545;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    min-height: 20px;
    selection-background-color: #2f3d57;
}
QComboBox:hover { border-color: #3d4a61; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background: #202632;
    color: #e7ecf4;
    border: 1px solid #2c3545;
    selection-background-color: #2f3d57;
    outline: none;
    padding: 4px;
}
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3b82f6, stop:1 #6366f1);
    color: white;
    border: none;
    border-radius: 11px;
    font-size: 14px;
    font-weight: 600;
    padding: 12px 18px;
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4b90f7, stop:1 #7378f5);
}
QPushButton#primary:pressed { background: #3567c4; }
QPushButton#danger {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ef4444, stop:1 #e0563f);
    color: white;
    border: none;
    border-radius: 11px;
    font-size: 14px;
    font-weight: 600;
    padding: 12px 18px;
}
QPushButton#ghost {
    background: #1c2230;
    color: #c8d1df;
    border: 1px solid #2a3445;
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 12px;
}
QPushButton#ghost:hover { background: #242c3d; border-color: #3a4860; }
QPushButton#ghost:checked { background: #22324f; color: #9fc2ff; border-color: #3b5b8f; }
QPushButton#small {
    background: transparent;
    color: #8b97aa;
    border: 1px solid #2a3445;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11px;
}
QPushButton#small:hover { background: #1c2230; color: #dfe6f1; }
QPushButton#winbtn {
    background: transparent;
    border: none;
    color: #8b96a8;
    font-size: 14px;
    padding: 4px 10px;
    border-radius: 6px;
}
QPushButton#winbtn:hover { background: #222836; color: white; }
QSlider::groove:horizontal { height: 4px; background: #2a3240; border-radius: 2px; }
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3b82f6, stop:1 #6366f1);
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QTextBrowser#history { background: transparent; border: none; color: #c9d2e0; font-size: 12px; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #2c3545; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def _shadow(widget, blur=40, dy=10, alpha=160):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(effect)
    return effect


class SubtitleOverlay(QWidget):
    def __init__(self, on_quit=None, on_show_control=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("同传字幕")
        self._on_quit = on_quit
        self._on_show_control = on_show_control
        self._font_size = 26
        self._locked = False
        self._drag_offset = None
        self._last_render = None
        self._current = None
        self._opacity = 0.92

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(0)

        self.card = QFrame()
        self.card.setObjectName("subCard")
        outer.addWidget(self.card)
        _shadow(self.card, blur=44, dy=10, alpha=150)

        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(30, 14, 30, 20)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.pill = QLabel("同传字幕")
        self.pill.setStyleSheet(
            "background: rgba(99, 131, 255, 42); color: #a8c4ff; border-radius: 10px;"
            "padding: 3px 12px; font-size: 12px; font-weight: 600;"
        )
        head.addWidget(self.pill)
        head.addStretch(1)
        self.mode_label = QLabel("● 等待中")
        self.mode_label.setStyleSheet("color: rgba(255,255,255,120); font-size: 12px; font-weight: 600;")
        head.addWidget(self.mode_label)
        self._status = "waiting"
        lay.addLayout(head)

        self.src_label = QLabel("")
        self.src_label.setWordWrap(False)
        self.src_label.setAlignment(Qt.AlignCenter)
        self.src_label.setStyleSheet("color: #8ea0b9; background: transparent;")
        lay.addWidget(self.src_label)

        self.tgt_label = QLabel("")
        self.tgt_label.setWordWrap(True)
        self.tgt_label.setAlignment(Qt.AlignCenter)
        self.tgt_label.setStyleSheet("color: #f6f8ff; background: transparent;")
        lay.addWidget(self.tgt_label)

        self.setStyleSheet(OVERLAY_QSS)
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self._width = int(min(1080, screen.width() * 0.86))
        self.setFixedWidth(self._width)
        self._relayout(keep_bottom=False)
        self.show_hint()
        self._move_to_default()

    # ----- placement -----
    def _move_to_default(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        x = screen.x() + (screen.width() - self.width()) // 2
        y = screen.y() + screen.height() - self.height() - 40
        self.move(x, y)

    def _font(self, px, weight=QFont.Normal):
        f = QFont(FONT_FAMILY)
        f.setPixelSize(int(px))
        f.setWeight(weight)
        return f

    def _relayout(self, keep_bottom=True):
        """窗口尺寸只随字号变化，不随字幕内容变化，避免刷新时窗口跳动。"""
        size = self._font_size
        small = max(12, int(size * 0.52))
        src_h = int(small * 1.6)
        tgt_h = int(size * 1.36 * 2)
        header_h = 24
        total = 40 + 14 + header_h + 8 + src_h + 4 + tgt_h + 20
        self.src_label.setFont(self._font(small))
        self.tgt_label.setFont(self._font(size, QFont.DemiBold))
        self.src_label.setFixedHeight(src_h)
        self.tgt_label.setFixedHeight(tgt_h)
        if self.height() != total:
            bottom = self.y() + self.height()
            self.setFixedHeight(total)
            if keep_bottom:
                self.move(self.x(), bottom - total)

    # ----- content -----
    def show_hint(self):
        self._render("同传字幕", "", "点击「开始翻译」，字幕会实时显示在这里", big=False)

    def show_waiting(self):
        self._render("同传字幕", "", "等待对方说话…", big=False)

    def set_status(self, kind):
        if kind == getattr(self, "_status", None):
            return
        self._status = kind
        if kind == "listening":
            text, color = "● 聆听中…", "rgba(126, 226, 168, 235)"
        elif kind == "translating":
            text, color = "● 翻译中…", "rgba(159, 194, 255, 235)"
        else:
            text, color = "● 等待中", "rgba(255, 255, 255, 120)"
        self.mode_label.setText(text)
        self.mode_label.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 600;")

    def _render(self, tag, src, tgt, show_src=True, big=True):
        key = (tag, src, tgt, show_src, big)
        if key == self._last_render:
            return
        self._last_render = key
        self._current = (tag, src, tgt, show_src, big)
        self.pill.setText(tag)
        avail = self._width - 100
        if big:
            size = self._font_size
            while size > 14:
                fm = QFontMetrics(self._font(size, QFont.DemiBold))
                rect = fm.boundingRect(QRect(0, 0, avail, 10000), Qt.TextWordWrap, tgt)
                if rect.height() <= int(size * 1.36 * 2):
                    break
                size -= 2
            self.tgt_label.setFont(self._font(size, QFont.DemiBold))
            small = max(12, int(self._font_size * 0.52))
            src_font = self._font(small)
            self.src_label.setFont(src_font)
            if show_src and src:
                self.src_label.setText(QFontMetrics(src_font).elidedText(src, Qt.ElideLeft, avail))
                self.src_label.setVisible(True)
            else:
                self.src_label.setText("")
                self.src_label.setVisible(False)
        else:
            self.tgt_label.setFont(self._font(17))
            self.src_label.setText("")
            self.src_label.setVisible(False)
        self.tgt_label.setText(tgt)

    def render_segment(self, tag, src, tgt, show_src, pending, original_lang_is_zh):
        if original_lang_is_zh:
            self._render(tag, "", src, show_src=False, big=True)
            return
        if not tgt and pending:
            tgt = "…"
        self._render(tag, src, tgt, show_src=show_src, big=True)

    def set_font_size(self, px):
        self._font_size = int(px)
        self._relayout(keep_bottom=True)
        self._last_render = None
        if self._current:
            tag, src, tgt, show_src, big = self._current
            self._render(tag, src, tgt, show_src, big)

    def set_opacity(self, value):
        self._opacity = max(0.3, min(1.0, value))
        self.setWindowOpacity(self._opacity)

    def set_locked(self, locked):
        self._locked = locked
        self.setWindowFlag(Qt.WindowTransparentForInput, locked)
        self.show()

    def set_mode_text(self, text):
        self.mode_label.setText(text)

    # ----- interaction -----
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

    def mouseDoubleClickEvent(self, event):
        self._move_to_default()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#1b212c; color:#e7ecf4; border:1px solid #2c3545; border-radius:8px; padding:6px; }"
            "QMenu::item { padding:6px 22px; border-radius:6px; }"
            "QMenu::item:selected { background:#2a3446; }"
        )
        act_copy = menu.addAction("复制当前字幕")
        act_font_up = menu.addAction("增大字号")
        act_font_down = menu.addAction("减小字号")
        menu.addSeparator()
        act_settings = menu.addAction("打开控制台")
        act_hide = menu.addAction("隐藏字幕")
        menu.addSeparator()
        act_quit = menu.addAction("退出")
        chosen = menu.exec(event.globalPos())
        if chosen == act_copy and self._current:
            tag, src, tgt = self._current[0], self._current[1], self._current[2]
            QGuiApplication.clipboard().setText((src + "\n" if src else "") + tgt)
        elif chosen == act_font_up:
            self.set_font_size(min(44, self._font_size + 2))
        elif chosen == act_font_down:
            self.set_font_size(max(16, self._font_size - 2))
        elif chosen == act_settings and self._on_show_control:
            self._on_show_control()
        elif chosen == act_hide:
            self.hide()
        elif chosen == act_quit and self._on_quit:
            self._on_quit()


class TitleBar(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self._win = parent
        self._drag = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self._win.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            self._win.move(event.globalPosition().toPoint() - self._drag)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = None


class ControlPanel(QWidget):
    def __init__(self, engine, overlay, on_quit=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.engine = engine
        self.overlay = overlay
        self._on_quit = on_quit
        self._on_show_control = None
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("同传字幕 控制台")
        self.setStyleSheet(CONTROL_QSS)
        self._versions = {}
        self._snaps = {}
        self._history_sig = None
        self._running = False
        self._devices = []
        self._build()
        self._load_devices()
        self.overlay.set_font_size(self.slider_font.value())
        self.overlay.set_opacity(self.slider_opacity.value() / 100.0)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(90)

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(0)

        card = QFrame()
        card.setObjectName("mainCard")
        outer.addWidget(card)
        _shadow(card, blur=46, dy=12, alpha=170)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(22, 14, 22, 18)
        lay.setSpacing(12)

        bar = TitleBar(self)
        bar.setFixedHeight(40)
        bh = QHBoxLayout(bar)
        bh.setContentsMargins(0, 0, 0, 0)
        bh.setSpacing(8)

        dot = QLabel("●")
        dot.setStyleSheet("color: #5b8cff; font-size: 15px;")
        dot.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bh.addWidget(dot)
        title = QLabel("同传字幕")
        title.setObjectName("title")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bh.addWidget(title)
        sub = QLabel("日语会议 · 实时中文字幕")
        sub.setObjectName("subtitle")
        sub.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bh.addWidget(sub)
        bh.addStretch(1)
        btn_min = QPushButton("—")
        btn_min.setObjectName("winbtn")
        btn_min.setCursor(Qt.PointingHandCursor)
        btn_min.clicked.connect(self.showMinimized)
        bh.addWidget(btn_min)
        btn_close = QPushButton("✕")
        btn_close.setObjectName("winbtn")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.clicked.connect(self._quit)
        bh.addWidget(btn_close)
        lay.addWidget(bar)

        # status row
        srow = QHBoxLayout()
        srow.setSpacing(8)
        self.status_pill = QLabel("● 待机中")
        srow.addWidget(self.status_pill)
        srow.addStretch(1)
        self.latency_label = QLabel("离线 · 本地 CPU 推理")
        self.latency_label.setObjectName("hint")
        srow.addWidget(self.latency_label)
        lay.addLayout(srow)
        self._set_status("idle", "● 待机中")

        # source card
        src_card = QFrame()
        src_card.setObjectName("card2")
        sl = QVBoxLayout(src_card)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.setSpacing(8)
        sec = QLabel("声音来源")
        sec.setObjectName("section")
        sl.addWidget(sec)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        l1 = QLabel("对方声音")
        l1.setObjectName("field")
        l1.setFixedWidth(58)
        r1.addWidget(l1)
        self.combo_remote_dev = QComboBox()
        r1.addWidget(self.combo_remote_dev, 1)
        self.combo_remote_lang = QComboBox()
        self.combo_remote_lang.addItem("日语", "ja")
        self.combo_remote_lang.addItem("中文", "zh")
        self.combo_remote_lang.setFixedWidth(74)
        r1.addWidget(self.combo_remote_lang)
        sl.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        l2 = QLabel("我方声音")
        l2.setObjectName("field")
        l2.setFixedWidth(58)
        r2.addWidget(l2)
        self.combo_self_dev = QComboBox()
        r2.addWidget(self.combo_self_dev, 1)
        self.combo_self_lang = QComboBox()
        self.combo_self_lang.addItem("中文", "zh")
        self.combo_self_lang.addItem("日语", "ja")
        self.combo_self_lang.setFixedWidth(74)
        r2.addWidget(self.combo_self_lang)
        sl.addLayout(r2)

        hint = QLabel("提示：对方声音选「系统声音」即可捕获会议软件里对方说的话")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        sl.addWidget(hint)
        lay.addWidget(src_card)

        # actions
        arow = QHBoxLayout()
        arow.setSpacing(10)
        self.btn_start = QPushButton("开始翻译")
        self.btn_start.setObjectName("primary")
        self.btn_start.setCursor(Qt.PointingHandCursor)
        self.btn_start.setMinimumHeight(44)
        self.btn_start.clicked.connect(self._toggle)
        arow.addWidget(self.btn_start, 1)
        self.btn_clear = QPushButton("清空")
        self.btn_clear.setObjectName("ghost")
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.setMinimumHeight(44)
        self.btn_clear.clicked.connect(self._clear)
        arow.addWidget(self.btn_clear)
        lay.addLayout(arow)

        # settings card
        set_card = QFrame()
        set_card.setObjectName("card2")
        stl = QVBoxLayout(set_card)
        stl.setContentsMargins(14, 12, 14, 12)
        stl.setSpacing(10)

        frow = QHBoxLayout()
        frow.setSpacing(10)
        lf = QLabel("字幕字号")
        lf.setObjectName("field")
        lf.setFixedWidth(72)
        frow.addWidget(lf)
        self.slider_font = QSlider(Qt.Horizontal)
        self.slider_font.setRange(18, 44)
        self.slider_font.setValue(26)
        frow.addWidget(self.slider_font, 1)
        self.font_value = QLabel("26")
        self.font_value.setObjectName("hint")
        self.font_value.setFixedWidth(26)
        self.font_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        frow.addWidget(self.font_value)
        stl.addLayout(frow)
        self.slider_font.valueChanged.connect(self._font_changed)

        orow = QHBoxLayout()
        orow.setSpacing(10)
        lo = QLabel("不透明度")
        lo.setObjectName("field")
        lo.setFixedWidth(72)
        orow.addWidget(lo)
        self.slider_opacity = QSlider(Qt.Horizontal)
        self.slider_opacity.setRange(40, 100)
        self.slider_opacity.setValue(92)
        orow.addWidget(self.slider_opacity, 1)
        self.opacity_value = QLabel("92%")
        self.opacity_value.setObjectName("hint")
        self.opacity_value.setFixedWidth(34)
        self.opacity_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        orow.addWidget(self.opacity_value)
        stl.addLayout(orow)
        self.slider_opacity.valueChanged.connect(self._opacity_changed)

        brow = QHBoxLayout()
        brow.setSpacing(8)
        self.btn_overlay = QPushButton("显示字幕")
        self.btn_overlay.setObjectName("ghost")
        self.btn_overlay.setCursor(Qt.PointingHandCursor)
        self.btn_overlay.clicked.connect(self._toggle_overlay)
        brow.addWidget(self.btn_overlay, 1)
        self.btn_lock = QPushButton("锁定字幕")
        self.btn_lock.setObjectName("ghost")
        self.btn_lock.setCheckable(True)
        self.btn_lock.setCursor(Qt.PointingHandCursor)
        self.btn_lock.toggled.connect(self._toggle_lock)
        brow.addWidget(self.btn_lock, 1)
        stl.addLayout(brow)
        lay.addWidget(set_card)

        # history
        hist_card = QFrame()
        hist_card.setObjectName("card2")
        hl = QVBoxLayout(hist_card)
        hl.setContentsMargins(14, 12, 14, 10)
        hl.setSpacing(6)
        hhead = QHBoxLayout()
        hsec = QLabel("字幕记录")
        hsec.setObjectName("section")
        hhead.addWidget(hsec)
        hhead.addStretch(1)
        self.btn_copy = QPushButton("复制全部")
        self.btn_copy.setObjectName("small")
        self.btn_copy.setCursor(Qt.PointingHandCursor)
        self.btn_copy.clicked.connect(self._copy_history)
        hhead.addWidget(self.btn_copy)
        hl.addLayout(hhead)
        self.history = QTextBrowser()
        self.history.setObjectName("history")
        self.history.setOpenExternalLinks(False)
        self.history.setMinimumHeight(200)
        self.history.setStyleSheet("QTextBrowser { background: transparent; border: none; }")
        hl.addWidget(self.history, 1)
        lay.addWidget(hist_card, 1)

        foot = QLabel("全程本地推理，无需联网 · 音视频不会离开这台电脑")
        foot.setObjectName("hint")
        foot.setAlignment(Qt.AlignCenter)
        lay.addWidget(foot)

        self.resize(560, 780)
        self._move_default()

    def _move_default(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.move(screen.x() + 40, screen.y() + 40)

    # ----- devices -----
    def _load_devices(self):
        from .engine import list_audio_sources

        try:
            self._devices = list_audio_sources()
        except Exception:
            self._devices = []
        self.combo_remote_dev.clear()
        self.combo_self_dev.clear()
        self.combo_self_dev.addItem("关闭（只翻译对方）", None)
        default_index = 0
        for i, dev in enumerate(self._devices):
            if dev["kind"] == "system":
                self.combo_remote_dev.addItem(dev["name"], dev)
                if dev.get("default") and default_index == 0:
                    default_index = self.combo_remote_dev.count() - 1
            elif dev["kind"] == "mic":
                self.combo_remote_dev.addItem(dev["name"], dev)
                self.combo_self_dev.addItem(dev["name"].replace("麦克风 · ", "麦克风 · "), dev)
                if dev.get("default"):
                    self.combo_self_dev.setCurrentIndex(self.combo_self_dev.count() - 1)
        self.combo_remote_dev.setCurrentIndex(default_index)

    # ----- settings -----
    def _font_changed(self, v):
        self.font_value.setText(str(v))
        self.overlay.set_font_size(v)

    def _opacity_changed(self, v):
        self.opacity_value.setText(f"{v}%")
        self.overlay.set_opacity(v / 100.0)

    def _toggle_overlay(self):
        if self.overlay.isVisible():
            self.overlay.hide()
        else:
            self.overlay.show()
            self.overlay.raise_()
        self._sync_overlay_button()

    def _sync_overlay_button(self):
        self.btn_overlay.setText("隐藏字幕" if self.overlay.isVisible() else "显示字幕")

    def _toggle_lock(self, checked):
        self.overlay.set_locked(checked)
        self.btn_lock.setText("已锁定（鼠标穿透）" if checked else "锁定字幕")

    def _set_status(self, kind, text):
        styles = {
            "idle": ("rgba(255,255,255,14)", "#9aa6b8"),
            "loading": ("rgba(250,204,21,28)", "#facc15"),
            "running": ("rgba(74,222,128,26)", "#4ade80"),
            "error": ("rgba(248,113,113,28)", "#f87171"),
        }
        bg, fg = styles.get(kind, styles["idle"])
        self.status_pill.setText(text)
        self.status_pill.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: 10px; padding: 3px 12px;"
            "font-size: 12px; font-weight: 600;"
        )

    # ----- run control -----
    def _toggle(self):
        if self._running:
            self._stop()
        else:
            self._start()

    def _start(self):
        remote_dev = self.combo_remote_dev.currentData()
        self_dev = self.combo_self_dev.currentData()
        if remote_dev is None and self_dev is None:
            self._set_status("error", "● 没有可用的音频设备")
            return
        remote_lang = self.combo_remote_lang.currentData()
        self_lang = self.combo_self_lang.currentData()
        self._versions = {}
        self._snaps = {}
        self._history_sig = None
        self.history.clear()
        self.engine.warmup_translation()
        self.engine.start(remote_lang, self_lang, remote_dev, self_dev)
        self._running = True
        self.btn_start.setText("停止翻译")
        self.btn_start.setObjectName("danger")
        self.btn_start.style().unpolish(self.btn_start)
        self.btn_start.style().polish(self.btn_start)
        self._set_status("loading", "● 正在加载模型…")
        self.latency_label.setText("离线 · 本地 CPU · 说完再译")
        self.overlay.show()
        self.overlay.raise_()
        self._sync_overlay_button()
        if self._on_show_control:
            self._on_show_control()

    def _stop(self):
        self.engine.stop()
        self._running = False
        self.btn_start.setText("开始翻译")
        self.btn_start.setObjectName("primary")
        self.btn_start.style().unpolish(self.btn_start)
        self.btn_start.style().polish(self.btn_start)
        self._set_status("idle", "● 已停止")

    def _clear(self):
        self.engine.clear()
        self.history.clear()
        self._history_sig = None
        self._versions = {}
        self._snaps = {}
        self.overlay.show_hint()

    def _quit(self):
        self.engine.shutdown()
        if self._on_quit:
            self._on_quit()

    # ----- refresh loop -----
    def _poll(self):
        views = self.engine.views
        if not views:
            return
        changed = False
        for key, view in views.items():
            snap = view.snapshot()
            if self._versions.get(key) != snap["version"]:
                self._versions[key] = snap["version"]
                changed = True
            self._snaps[key] = snap
        if changed:
            self._update_status()
            self._update_history()
        self._update_overlay()

    def _update_status(self):
        if not self._running:
            return
        errors = []
        running = 0
        loading = 0
        for key, snap in self._snaps.items():
            st = snap["status"]
            if st == "error":
                errors.append(snap["error"] or "音频设备错误")
            elif st == "running":
                running += 1
            elif st == "loading":
                loading += 1
        if errors and not running and not loading:
            self._running = False
            self.btn_start.setText("重新开始")
            self.btn_start.setObjectName("primary")
            self.btn_start.style().unpolish(self.btn_start)
            self.btn_start.style().polish(self.btn_start)
            self._set_status("error", "● " + errors[0][:40])
            return
        if running:
            self._set_status("running", "● 正在翻译")
        elif loading:
            self._set_status("loading", "● 正在加载模型…")

    def _update_overlay(self):
        best = None
        for key in ("remote", "self"):
            snap = self._snaps.get(key)
            if not snap:
                continue
            if snap["status"] in ("off", "idle"):
                continue
            if snap["live_src"] or snap["lines"]:
                if best is None or snap["last_activity"] >= best[1]["last_activity"]:
                    best = (key, snap)
            elif best is None:
                best = (key, snap)
        if best is None:
            return
        key, snap = best
        view = self.engine.views[key]
        lang = view.lang
        tag = f"{view.label} · {config.LANG_LABEL.get(lang, lang)}"
        show_src = lang != "zh"
        now = time.monotonic()
        finals = [ln for ln in snap["lines"] if not ln[3]]
        tentatives = [ln for ln in snap["lines"] if ln[3]]
        latest = finals[-1] if finals else None
        if (latest is not None and latest[2] == "pending") or any(t[2] == "pending" for t in tentatives):
            self.overlay.set_status("translating")
        elif tentatives or snap["live_src"] or (now - snap["last_activity"]) < 1.3:
            self.overlay.set_status("listening")
        else:
            self.overlay.set_status("waiting")
        if latest is None:
            if self._running and snap["status"] == "running":
                self.overlay.show_waiting()
            return
        if show_src and latest[2] == "pending":
            return
        self.overlay.render_segment(
            tag,
            latest[0],
            latest[1],
            show_src=show_src,
            pending=False,
            original_lang_is_zh=(not show_src),
        )

    def _update_history(self):
        entries = []
        for key in ("remote", "self"):
            view = self.engine.views.get(key)
            if view is None:
                continue
            for src, tgt, state, ts in view.history():
                if state == "pending":
                    continue
                entries.append((ts, view.label, src, tgt, state))
        sig = [(e[0], e[2], e[3]) for e in entries]
        if sig == self._history_sig:
            return
        self._history_sig = sig
        sb = self.history.verticalScrollBar()
        prev_value = sb.value()
        was_at_bottom = prev_value >= sb.maximum() - 4
        entries = entries[-80:]
        parts = []
        for ts, label, src, tgt, state in entries:
            t = time.strftime("%H:%M:%S", time.localtime(ts))
            zh = tgt if tgt else ("…" if state == "pending" else "")
            parts.append(
                "<div style='margin: 0 0 12px 0;'>"
                f"<span style='color:#69758a; font-size:11px;'>{t} · {label}</span><br/>"
                f"<span style='color:#8c9bb1; font-size:12px;'>{_esc(src)}</span><br/>"
                f"<span style='color:#e8eef8; font-size:14px; font-weight:600;'>{_esc(zh)}</span>"
                "</div>"
            )
        if not parts:
            self.history.setHtml("<span style='color:#5d687a;'>尚无字幕记录</span>")
        else:
            self.history.setHtml("".join(parts))
            if was_at_bottom:
                sb.setValue(sb.maximum())
            else:
                sb.setValue(min(prev_value, sb.maximum()))

    def _copy_history(self):
        entries = []
        for key in ("remote", "self"):
            view = self.engine.views.get(key)
            if view is None:
                continue
            for src, tgt, state, ts in view.history():
                entries.append((ts, view.label, src, tgt))
        entries.sort(key=lambda e: e[0])
        lines = []
        for ts, label, src, tgt in entries:
            t = time.strftime("%H:%M:%S", time.localtime(ts))
            lines.append(f"[{t}] {label}：{src}")
            if tgt:
                lines.append(f"    {tgt}")
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.btn_copy.setText("已复制")
        QTimer.singleShot(1200, lambda: self.btn_copy.setText("复制全部"))


def _esc(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
