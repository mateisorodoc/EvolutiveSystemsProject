"""Harmony Search lab: the desktop app (PySide6 window around the ManimGL animation).

    .venv\\Scripts\\python qt_app.py

How it works: Manim draws every frame off-screen (no window of its own); each frame is
copied into the big view of a normal Qt window, which you can move, resize and maximize.
The panel on the left changes the Harmony Search parameters; every change re-runs that
search and starts again from the beginning. The Camera panel (and the mouse) give full
control of the 3-D view.

Mouse on the animation:
    left drag            orbit (turn around the surface, tilt up / down)
    right / middle drag  pan            (also: Shift + left drag)
    Ctrl + left drag     roll
    wheel                zoom           (Ctrl + wheel: fine zoom)
    double-click         reset the camera
Keys: see the Help menu (the same ones as in manim_demo.py, plus camera keys).
"""
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from manimlib import color_to_hex  # noqa: E402
from manimlib.event_keys import Keys  # noqa: E402
from manimlib.scene.scene import EndScene  # noqa: E402

from manim_demo import (HarmonySearchApp, PRESETS, CHOICES, LABELS, RUN_NAMES,  # noqa: E402
                        RUN_COLORS, MAX_SPEED, FONT, FONT_DIR, VIEWS, fmt)

RUN_HEX = [color_to_hex(c) for c in RUN_COLORS]
SPEEDS = [0.25 * 2 ** k for k in range(int(math.log2(MAX_SPEED / 0.25)) + 1)]  # x0.25..x4096

# 3Blue1Brown palette
BG, PANEL, LINE = "#0b0b0b", "#121212", "#2c2c2c"
TEXT, MUTED = "#ECE6E2", "#8f8f8f"
BLUE3B, YELLOW3B = "#58C4DD", "#FFFF00"

TIPS = {
    "hms": "Harmony Memory Size: how many harmonies (points) the memory keeps",
    "hmcr": "Harmony Memory Considering Rate: chance that a note is copied from memory\n"
            "(otherwise it is a random note)",
    "par": "Pitch Adjusting Rate: chance that a copied note is nudged a little",
    "bw": "bandwidth: the largest nudge of a pitch adjustment",
    "seed": "random seed: same seed + same parameters = same run",
    "budget": "function evaluations each run is allowed",
}
KEY_HELP = """\
PLAYBACK
SPACE        play / pause
→ / ←        one step forward / back
R            reset to the start
B            jump to the end
↑ / ↓        faster / slower  (x0.25 … x4096)
E            detailed / fast animation (Explain mode)
M            Explain / Compare mode
N            skip the intro

CAMERA
mouse drag             orbit
right / middle drag    pan   (or Shift + drag)
Ctrl + drag            roll
wheel                  zoom  (Ctrl + wheel: fine)
double-click / C       reset the camera
Shift + arrows         orbit / tilt in 10° steps
Ctrl + Shift + ← / →   roll in 10° steps
+ / −                  zoom in / out
V                      3-D / top view
T  F  S                top / front / side view
A                      auto-rotate on / off"""

STYLE = f"""
QWidget {{ font-family: "{FONT}"; font-size: 11pt; color: {TEXT}; }}
QMainWindow, QDockWidget > QWidget {{ background: {BG}; }}
QDockWidget::title {{ background: {BG}; padding: 6px 8px; color: {BLUE3B}; }}
QLabel#hint {{ color: {MUTED}; font-size: 10pt; }}
QGroupBox {{ border: 1px solid {LINE}; border-radius: 6px; margin-top: 16px;
             padding: 10px 8px 6px 8px; background: {PANEL}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
QPushButton {{ background: #161616; border: 1px solid {LINE}; border-radius: 4px;
               padding: 4px 9px; }}
QPushButton:hover {{ border-color: {BLUE3B}; }}
QPushButton:pressed {{ background: #1f3a44; }}
QPushButton:checked {{ background: {BLUE3B}; color: #000; border-color: {BLUE3B}; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {LINE};
                        border-radius: 3px; background: #161616; }}
QCheckBox::indicator:checked {{ background: {BLUE3B}; border-color: {BLUE3B}; }}
QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {BLUE3B}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 12px; height: 12px;
                              margin: -5px 0; border-radius: 6px; }}
QToolBar {{ background: {BG}; border: none; border-bottom: 1px solid {LINE};
            spacing: 2px; padding: 3px; }}
QToolButton {{ padding: 4px 7px; border-radius: 4px; }}
QToolButton:hover {{ background: #1a1a1a; }}
QToolButton:checked {{ background: #1f3a44; color: {BLUE3B}; }}
QComboBox {{ background: #161616; border: 1px solid {LINE}; border-radius: 4px;
             padding: 2px 8px; min-width: 64px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; selection-background-color: {BLUE3B};
                               selection-color: #000; }}
QMenuBar {{ background: {BG}; }}
QMenuBar::item:selected {{ background: #1a1a1a; }}
QMenu {{ background: {PANEL}; border: 1px solid {LINE}; }}
QMenu::item:selected {{ background: {BLUE3B}; color: #000; }}
QStatusBar {{ background: {BG}; color: {MUTED}; border-top: 1px solid {LINE}; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE}; }}
QScrollArea {{ border: none; background: {BG}; }}
"""


# ---------------------------------------------------------------------------------
#  The animation view: shows the frames Manim draws; the mouse moves the camera
# ---------------------------------------------------------------------------------
class SceneView(QtWidgets.QWidget):
    ASPECT = 16 / 9

    def __init__(self):
        super().__init__()
        self.image = None
        self.scene = None
        self.last_pos = None
        self.drag = None
        self.on_reset = None
        self.setMinimumSize(640, 360)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.OpenHandCursor)

    def target_rect(self):
        """The largest 16:9 rectangle that fits in the widget, centred."""
        w, h = self.width(), self.height()
        if w / h > self.ASPECT:
            w = int(h * self.ASPECT)
        else:
            h = int(w / self.ASPECT)
        return QtCore.QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h)

    def render_size(self):
        """Pixel size Manim should draw at: the view's size on screen (16:9, width a
        multiple of 64 for the GPU read-back), between 640 and 2560 pixels wide."""
        w = self.target_rect().width() * self.devicePixelRatioF()
        w = int(min(max(w, 640), 2560)) // 64 * 64
        return w, w * 9 // 16

    def show_frame(self, camera):
        w, h = camera.pixel_shape
        self.data = bytes(camera.get_frame_bytes())   # keep the bytes alive with the image
        self.image = QtGui.QImage(self.data, w, h, 4 * w, QtGui.QImage.Format_RGBA8888)
        self.update()

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.fillRect(self.rect(), QtGui.QColor(BG))
        if self.image is not None:
            p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
            p.drawImage(self.target_rect(), self.image)

    # ---- mouse: orbit, pan, roll, zoom
    def mousePressEvent(self, e):
        self.last_pos = e.position()
        mods = e.modifiers()
        if e.button() in (Qt.RightButton, Qt.MiddleButton) or mods & Qt.ShiftModifier:
            self.drag = "pan"
        elif mods & Qt.ControlModifier:
            self.drag = "roll"
        else:
            self.drag = "orbit"
        self.setCursor(Qt.SizeAllCursor if self.drag == "pan" else Qt.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        self.last_pos = self.drag = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, e):
        if self.on_reset is not None:
            self.on_reset()

    def mouseMoveEvent(self, e):
        if self.last_pos is None or self.scene is None:
            return
        d = e.position() - self.last_pos
        self.last_pos = e.position()
        frame = self.scene.frame
        if self.drag == "orbit":
            frame.increment_theta(-0.008 * d.x())
            frame.increment_phi(-0.008 * d.y())
        elif self.drag == "roll":
            frame.increment_gamma(0.008 * d.x())
        elif self.drag == "pan":
            units = frame.get_height() / max(1, self.target_rect().height())
            rot = frame.get_inverse_camera_rotation_matrix()   # rows: right, up, out
            frame.shift(units * (-d.x() * rot[0] + d.y() * rot[1]))

    def wheelEvent(self, e):
        if self.scene is not None:
            step = 0.97 if e.modifiers() & Qt.ControlModifier else 0.9
            self.scene.frame.scale(step if e.angleDelta().y() > 0 else 1 / step)


# ---------------------------------------------------------------------------------
#  Parameter controls
# ---------------------------------------------------------------------------------
class ParamControl(QtWidgets.QWidget):
    """name  [slider]  value  -- the slider moves over the allowed values (CHOICES)."""
    committed = QtCore.Signal()

    def __init__(self, key, value, color):
        super().__init__()
        self.key, self.values = key, CHOICES[key]
        self.name = QtWidgets.QLabel(LABELS[key])
        self.name.setMinimumWidth(78)
        self.slider = QtWidgets.QSlider(Qt.Horizontal)
        self.slider.setRange(0, len(self.values) - 1)
        self.slider.setFocusPolicy(Qt.NoFocus)    # keys belong to the animation
        self.slider.setStyleSheet(f"QSlider::sub-page:horizontal {{ background: {color}; }}")
        self.label = QtWidgets.QLabel()
        self.label.setMinimumWidth(44)
        self.label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.label.setStyleSheet(f"color: {color}; font-weight: bold;")
        for w in (self, self.name, self.slider):
            w.setToolTip(TIPS[key])
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.name)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.label)
        self.slider.valueChanged.connect(self.moved)
        self.slider.sliderReleased.connect(self.committed)
        self.set_value(value)

    @property
    def value(self):
        return self.values[self.slider.value()]

    def set_value(self, v):
        i = min(range(len(self.values)), key=lambda j: abs(self.values[j] - v))
        self.slider.blockSignals(True)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        self.label.setText(fmt(self.key, self.value))

    def moved(self):
        self.label.setText(fmt(self.key, self.value))
        if not self.slider.isSliderDown():      # a click or the wheel: commit at once
            self.committed.emit()               # (a drag commits when released)


class RunBox(QtWidgets.QGroupBox):
    """Presets + the five parameters of one Harmony Search run."""
    changed = QtCore.Signal(int, dict)

    def __init__(self, r, params):
        super().__init__(RUN_NAMES[r])
        self.r = r
        self.setStyleSheet(f"QGroupBox::title {{ color: {RUN_HEX[r]}; }}")
        lay = QtWidgets.QVBoxLayout(self)
        presets = QtWidgets.QGridLayout()
        names = list(PRESETS) + ["Random"]
        for i, name in enumerate(names):
            b = QtWidgets.QPushButton(name)
            b.setFocusPolicy(Qt.NoFocus)
            if name == "Random":
                b.setToolTip("new random values for every parameter, on every click")
            else:
                b.setToolTip(", ".join(f"{LABELS[k]} {fmt(k, v)}"
                                       for k, v in PRESETS[name].items()))
            b.clicked.connect(lambda _=False, n=name: self.apply_preset(n))
            presets.addWidget(b, i // 2, i % 2)
        lay.addLayout(presets)
        self.controls = {}
        for key in ("hms", "hmcr", "par", "bw", "seed"):
            c = ParamControl(key, params[key], RUN_HEX[r])
            c.committed.connect(self.emit_change)
            self.controls[key] = c
            lay.addWidget(c)

    def params(self):
        return {k: c.value for k, c in self.controls.items()}

    def apply_preset(self, name):
        if name == "Random":      # fresh random values on every click
            values = {k: random.choice(CHOICES[k]) for k in self.controls}
        else:
            values = PRESETS[name]
        for k, v in values.items():
            self.controls[k].set_value(v)
        self.emit_change()

    def emit_change(self):
        self.changed.emit(self.r, self.params())


# ---------------------------------------------------------------------------------
#  Camera controls: angles, zoom, preset views, auto-rotate
# ---------------------------------------------------------------------------------
class CameraPanel(QtWidgets.QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QtWidgets.QVBoxLayout(self)
        grid = QtWidgets.QGridLayout()
        self.sliders = {}
        spec = [("theta", "turn θ", -180, 180), ("phi", "tilt φ", 0, 180),
                ("gamma", "roll γ", -180, 180), ("zoom", "zoom", 0, 100)]
        for row, (key, text, lo, hi) in enumerate(spec):
            s = QtWidgets.QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            s.setFocusPolicy(Qt.NoFocus)
            val = QtWidgets.QLabel()
            val.setMinimumWidth(40)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            s.valueChanged.connect(lambda v, k=key: self.slider_moved(k, v))
            grid.addWidget(QtWidgets.QLabel(text), row, 0)
            grid.addWidget(s, row, 1)
            grid.addWidget(val, row, 2)
            self.sliders[key] = (s, val)
        lay.addLayout(grid)

        views = QtWidgets.QGridLayout()
        for i, (name, tip, slot) in enumerate([
                ("3-D", "the default 3-D view of this mode", lambda: self.preset(None)),
                ("Top", "straight down  (T)", lambda: self.preset((0, 0, 0))),
                ("Front", "from the front  (F)", lambda: self.preset((0, 90, 0))),
                ("Side", "from the side  (S)", lambda: self.preset((90, 90, 0))),
                ("Reset", "angles, zoom and pan back to default  (C, double-click)",
                 lambda: self.win.send(ord("c")))]):
            b = QtWidgets.QPushButton(name)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(slot)
            views.addWidget(b, i // 3, i % 3)
        lay.addLayout(views)

        rot = QtWidgets.QHBoxLayout()
        self.auto = QtWidgets.QCheckBox("Auto-rotate")
        self.auto.setFocusPolicy(Qt.NoFocus)
        self.auto.setToolTip("turn slowly around the surface  (A)")
        self.rot_speed = QtWidgets.QSlider(Qt.Horizontal)
        self.rot_speed.setRange(2, 90)
        self.rot_speed.setValue(15)
        self.rot_speed.setFocusPolicy(Qt.NoFocus)
        self.rot_speed.setToolTip("auto-rotate speed (degrees per second)")
        rot.addWidget(self.auto)
        rot.addWidget(self.rot_speed, 1)
        lay.addLayout(rot)
        hint = QtWidgets.QLabel("drag: orbit · right drag: pan · Ctrl+drag: roll\n"
                                "wheel: zoom · double-click: reset")
        hint.setObjectName("hint")
        lay.addWidget(hint)

    @property
    def frame(self):
        return self.win.scene.frame if self.win.scene is not None else None

    def preset(self, angles):
        if self.win.scene is None:
            return
        if angles is None:
            angles = VIEWS[self.win.scene.mode][0]
        self.win.send(("camera", None, tuple(angles)))

    def slider_moved(self, key, v):
        s, label = self.sliders[key]
        label.setText(f"{v}°" if key != "zoom" else f"{self.zoom_factor(v):.2f}×")
        f = self.frame               # sync() blocks signals, so this is always the user
        if f is None:
            return
        if key == "theta":
            f.set_theta(math.radians(v))
        elif key == "phi":
            f.set_phi(math.radians(v))
        elif key == "gamma":
            f.set_gamma(math.radians(v))
        else:
            f.set_height(self.default_height() / self.zoom_factor(v))

    # zoom slider 0..100 <-> 0.25x .. 4x (log scale, 50 = 1x)
    @staticmethod
    def zoom_factor(v):
        return 4 ** ((v - 50) / 50)

    def default_height(self):
        mode = self.win.scene.mode if self.win.scene is not None else "explain"
        return VIEWS[mode][2]

    def sync(self):
        """Show the camera's current state on the sliders (unless one is being dragged)."""
        f = self.frame
        if f is None:
            return
        vals = {"theta": math.degrees(f.get_theta()), "phi": math.degrees(f.get_phi()),
                "gamma": math.degrees(f.get_gamma()),
                "zoom": 50 + 50 * math.log(max(1e-6, self.default_height() / f.get_height()), 4)}
        for key, v in vals.items():
            s, label = self.sliders[key]
            if s.isSliderDown():
                continue
            if key in ("theta", "gamma"):
                v = (v + 180) % 360 - 180
            v = int(round(min(max(v, s.minimum()), s.maximum())))
            if s.value() != v:
                s.blockSignals(True)
                s.setValue(v)
                s.blockSignals(False)
                label.setText(f"{v}°" if key != "zoom" else f"{self.zoom_factor(v):.2f}×")

    def step_rotation(self, dt):
        if self.auto.isChecked() and self.frame is not None:
            self.frame.increment_theta(math.radians(self.rot_speed.value()) * min(dt, 0.1))


# ---------------------------------------------------------------------------------
#  The main window
# ---------------------------------------------------------------------------------
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Harmony Search lab")
        self.scene = None
        self.closing = False
        self.view = SceneView()
        self.view.on_reset = lambda: self.send(ord("c"))
        self.setCentralWidget(self.view)
        self.build_actions()
        self.build_menus_and_toolbar()
        self.build_panel()
        self.status = QtWidgets.QLabel()
        self.statusBar().addWidget(self.status, 1)
        self.resize(1500, 860)

    # ---- actions: most send a key to the animation (same keys as manim_demo.py)
    def build_actions(self):
        spec = [  # name, text, shortcut, key code sent to the scene, icon
            ("play", "▶  Play", "Space", Keys.SPACE, None),
            ("back", "◀  Step back", "Left", Keys.LEFT, None),
            ("step", "Step  ▶", "Right", Keys.RIGHT, None),
            ("reset", "↺  Reset", "R", ord("r"), None),
            ("end", "Jump to end  ⏭", "B", ord("b"), None),
            ("slower", "−  Slower", "Down", Keys.DOWN, None),
            ("faster", "Faster  +", "Up", Keys.UP, None),
            ("detail", "Detailed animation", "E", ord("e"), None),
            ("mode", "Switch Explain / Compare", "M", ord("m"), None),
            ("view", "3-D / top view", "V", ord("v"), None),
            ("camera", "Reset camera", "C", ord("c"), None),
            ("skip", "Skip intro", "N", ord("n"), None),
        ]
        self.acts = {}
        for name, text, shortcut, key, icon in spec:
            a = QtGui.QAction(text, self)
            a.setShortcut(QtGui.QKeySequence(shortcut))
            a.setShortcutContext(Qt.WindowShortcut)
            a.triggered.connect(lambda _=False, k=key: self.send(k))
            self.addAction(a)
            self.acts[name] = a
        self.acts["detail"].setCheckable(True)
        self.acts["detail"].setChecked(True)

        # camera keys act on the camera directly (instant)
        deg = math.radians
        cam = [  # name, text, shortcuts, function(frame)
            ("orbit_l", "Orbit left", ["Shift+Left"], lambda f: f.increment_theta(deg(10))),
            ("orbit_r", "Orbit right", ["Shift+Right"], lambda f: f.increment_theta(deg(-10))),
            ("tilt_u", "Tilt up", ["Shift+Up"], lambda f: f.increment_phi(deg(-10))),
            ("tilt_d", "Tilt down", ["Shift+Down"], lambda f: f.increment_phi(deg(10))),
            ("roll_l", "Roll left", ["Ctrl+Shift+Left"], lambda f: f.increment_gamma(deg(10))),
            ("roll_r", "Roll right", ["Ctrl+Shift+Right"], lambda f: f.increment_gamma(deg(-10))),
            ("zoom_in", "Zoom in", ["+", "="], lambda f: f.scale(0.85)),
            ("zoom_out", "Zoom out", ["-"], lambda f: f.scale(1 / 0.85)),
        ]
        for name, text, keys, fn in cam:
            a = QtGui.QAction(text, self)
            a.setShortcuts([QtGui.QKeySequence(k) for k in keys])
            a.setShortcutContext(Qt.WindowShortcut)
            a.triggered.connect(lambda _=False, fn=fn: self.scene is not None and fn(self.scene.frame))
            self.addAction(a)
            self.acts[name] = a
        for name, text, key, angles in [("top", "Top view", "T", (0, 0, 0)),
                                        ("front", "Front view", "F", (0, 90, 0)),
                                        ("side", "Side view", "S", (90, 90, 0))]:
            a = QtGui.QAction(text, self)
            a.setShortcut(QtGui.QKeySequence(key))
            a.triggered.connect(lambda _=False, ang=angles: self.send(("camera", None, ang)))
            self.addAction(a)
            self.acts[name] = a
        a = QtGui.QAction("Auto-rotate", self)
        a.setShortcut(QtGui.QKeySequence("A"))
        a.triggered.connect(lambda: self.camera_panel.auto.toggle())
        self.addAction(a)
        self.acts["autorot"] = a

    def build_menus_and_toolbar(self):
        a = self.acts
        m = self.menuBar().addMenu("&File")
        save = m.addAction("Save frame as PNG...")
        save.setShortcut(QtGui.QKeySequence.Save)
        save.triggered.connect(self.save_frame)
        m.addSeparator()
        quit_ = m.addAction("Quit")
        quit_.setShortcut(QtGui.QKeySequence.Quit)
        quit_.triggered.connect(self.close)
        m = self.menuBar().addMenu("&Run")
        for n in ("play", "step", "back", "reset", "end", None, "faster", "slower", "detail"):
            m.addSeparator() if n is None else m.addAction(a[n])
        m = self.menuBar().addMenu("&View")
        for n in ("mode", "skip", None, "view", "top", "front", "side", "camera", None,
                  "orbit_l", "orbit_r", "tilt_u", "tilt_d", "roll_l", "roll_r",
                  "zoom_in", "zoom_out", "autorot"):
            m.addSeparator() if n is None else m.addAction(a[n])
        m = self.menuBar().addMenu("&Help")
        m.addAction("Keys and mouse", lambda: QtWidgets.QMessageBox.information(
            self, "Keys and mouse", KEY_HELP))
        m.addAction("About", lambda: QtWidgets.QMessageBox.about(
            self, "About", "Harmony Search lab\n\nHarmony Search on the Rastrigin function,\n"
                           "animated with ManimGL (github.com/3b1b/manim)."))

        tb = self.addToolBar("Playback")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        for n in ("play", "back", "step", "reset", "end"):
            tb.addAction(a[n])
        tb.addSeparator()
        tb.addAction(a["slower"])
        self.speed_box = QtWidgets.QComboBox()
        for v in SPEEDS:
            self.speed_box.addItem(f"×{v:g}", v)
        self.speed_box.setFocusPolicy(Qt.NoFocus)
        self.speed_box.setToolTip("playback speed (evaluations per frame when fast)")
        self.speed_box.setCurrentIndex(SPEEDS.index(1.0))
        self.speed_box.currentIndexChanged.connect(
            lambda i: self.send(("speed", None, self.speed_box.itemData(i))))
        tb.addWidget(self.speed_box)
        tb.addAction(a["faster"])
        tb.addSeparator()
        tb.addAction(a["detail"])
        tb.addAction(a["view"])
        tb.addAction(a["camera"])
        for b in tb.findChildren(QtWidgets.QToolButton):
            b.setFocusPolicy(Qt.NoFocus)

    # ---- the dock panels on the left
    def build_panel(self):
        panel = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(panel)

        modes = QtWidgets.QHBoxLayout()
        self.mode_btns = {}
        group = QtWidgets.QButtonGroup(self)
        for mode in ("explain", "compare"):
            b = QtWidgets.QPushButton(mode.capitalize())
            b.setCheckable(True)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, m=mode: self.send(("mode", None, m)))
            group.addButton(b)
            modes.addWidget(b)
            self.mode_btns[mode] = b
        self.mode_btns["explain"].setChecked(True)
        lay.addLayout(modes)
        hint = QtWidgets.QLabel("Explain: Run A, step by step.\n"
                                "Compare: Run A vs Run B, side by side.")
        hint.setObjectName("hint")
        lay.addWidget(hint)

        defaults = [dict(PRESETS["Classic"], seed=1), dict(PRESETS["Stuck"], seed=1)]
        self.run_boxes = []
        for r in (0, 1):
            box = RunBox(r, defaults[r])
            box.changed.connect(lambda r, p: self.send(("params", r, p)))
            self.run_boxes.append(box)
            lay.addWidget(box)

        budget_box = QtWidgets.QGroupBox("Both runs")
        bl = QtWidgets.QVBoxLayout(budget_box)
        self.budget = ParamControl("budget", 2000, TEXT)
        self.budget.committed.connect(lambda: self.send(("budget", None, self.budget.value)))
        bl.addWidget(self.budget)
        lay.addWidget(budget_box)

        cam_box = QtWidgets.QGroupBox("Camera")
        cl = QtWidgets.QVBoxLayout(cam_box)
        self.camera_panel = CameraPanel(self)
        cl.addWidget(self.camera_panel)
        lay.addWidget(cam_box)
        lay.addStretch(1)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(panel)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        dock = QtWidgets.QDockWidget("Parameters", self)
        dock.setWidget(scroll)
        dock.setFeatures(QtWidgets.QDockWidget.DockWidgetMovable
                         | QtWidgets.QDockWidget.DockWidgetFloatable)
        dock.setMinimumWidth(330)
        self.addDockWidget(Qt.LeftDockWidgetArea, dock)

    # ---- talking to the animation
    def send(self, event):
        if self.scene is not None:
            self.scene.events.append(event)

    def sync(self):
        """Show the animation's state in the widgets (keys can change it too)."""
        s = self.scene
        if not hasattr(s, "ev"):
            return
        self.acts["play"].setText("❚❚  Pause" if s.playing else "▶  Play")
        self.acts["detail"].setChecked(s.explain)
        self.acts["detail"].setEnabled(s.mode == "explain")
        self.mode_btns[s.mode].setChecked(True)
        if s.speed in SPEEDS and self.speed_box.currentData() != s.speed:
            self.speed_box.blockSignals(True)
            self.speed_box.setCurrentIndex(SPEEDS.index(s.speed))
            self.speed_box.blockSignals(False)
        self.camera_panel.sync()
        parts = ["playing" if s.playing else "paused", f"{s.mode} mode",
                 f"evaluations {s.ev} / {s.budget}", f"speed ×{s.speed:g}"]
        if getattr(s, "ex_track", None) is not None and getattr(s, "cmp_tracks", [None])[0]:
            for t in s.tracks:
                parts.append(f"{t.name}: best f = {t.hist[t.index(s.ev)]['best']:.4f}")
        text = "    |    ".join(parts)
        if self.status.text() != text:
            self.status.setText(text)

    def save_frame(self):
        if self.view.image is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save frame", "frame.png",
                                                        "PNG image (*.png)")
        if path:
            self.view.image.save(path)

    def closeEvent(self, e):
        self.closing = True
        e.accept()


# ---------------------------------------------------------------------------------
#  The animation, driven by the Qt window instead of a Manim window
# ---------------------------------------------------------------------------------
class QtHarmonySearch(HarmonySearchApp):
    interactive = True
    samples = 4          # multisampling: smooth (anti-aliased) edges

    def __init__(self, win, **kwargs):
        self.win = win
        self.next_frame = time.time()
        self.last_draw = time.time()
        super().__init__(**kwargs)

    def is_window_closing(self):
        return self.win.closing

    def draw_frame(self, dt=0, force_draw=False):
        """Draw the frame off-screen, show it in the Qt view, let Qt handle its events,
        and wait so that animations run in real time."""
        if self.win.closing:
            raise EndScene()
        if self.skip_animations and not force_draw:
            return
        now = time.time()
        self.win.camera_panel.step_rotation(now - self.last_draw)
        self.last_draw = now
        self.camera.default_pixel_shape = self.win.view.render_size()
        self.camera.capture(*self.mobjects)
        self.win.view.show_frame(self.camera)
        self.win.sync()
        app = QtWidgets.QApplication.instance()
        self.next_frame = max(self.next_frame + dt, time.time() - 0.1)
        while True:
            app.processEvents()
            left = self.next_frame - time.time()
            if left <= 0 or self.win.closing:
                break
            time.sleep(min(left, 0.004))


def theme_palette():
    p = QtGui.QPalette()
    for role, c in [(QtGui.QPalette.Window, BG), (QtGui.QPalette.WindowText, TEXT),
                    (QtGui.QPalette.Base, "#000000"), (QtGui.QPalette.AlternateBase, PANEL),
                    (QtGui.QPalette.Text, TEXT), (QtGui.QPalette.Button, "#161616"),
                    (QtGui.QPalette.ButtonText, TEXT), (QtGui.QPalette.Highlight, BLUE3B),
                    (QtGui.QPalette.HighlightedText, "#000000"),
                    (QtGui.QPalette.ToolTipBase, PANEL), (QtGui.QPalette.ToolTipText, TEXT)]:
        p.setColor(role, QtGui.QColor(c))
    p.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Text, QtGui.QColor("#666"))
    p.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.ButtonText, QtGui.QColor("#666"))
    return p


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    for f in sorted(os.listdir(FONT_DIR)):
        if f.lower().endswith((".ttf", ".otf")):
            QtGui.QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, f))
    app.setFont(QtGui.QFont(FONT, 11))
    app.setPalette(theme_palette())
    app.setStyleSheet(STYLE)
    win = MainWindow()
    win.show()
    app.processEvents()
    scene = QtHarmonySearch(win, camera_config=dict(resolution=win.view.render_size(),
                                                    fps=30))
    win.scene = win.view.scene = scene
    scene.run()          # returns when the window is closed


if __name__ == "__main__":
    main()
