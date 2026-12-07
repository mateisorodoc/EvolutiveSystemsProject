"""Harmony Search lab: the desktop app (PySide6 window around the ManimGL animation).

    .venv\\Scripts\\python qt_app.py

How it works: Manim draws every frame off-screen (no window of its own); each frame is
copied into the big view of a normal Qt window, which you can move, resize and maximize.
The panel on the left changes the Harmony Search parameters; every change re-runs that
search and starts again from the beginning.

Mouse on the animation: drag to rotate the 3-D view, wheel to zoom.
Keys: see the Help menu (the same ones as in manim_demo.py).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from manimlib import color_to_hex  # noqa: E402
from manimlib.event_keys import Keys  # noqa: E402
from manimlib.scene.scene import EndScene  # noqa: E402

from manim_demo import (HarmonySearchApp, PRESETS, CHOICES, LABELS, RUN_NAMES,  # noqa: E402
                        RUN_COLORS, fmt)

RUN_HEX = [color_to_hex(c) for c in RUN_COLORS]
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
SPACE        play / pause
→ / ←        one step forward / back
R            reset to the start
B            jump to the end
↑ / ↓        faster / slower
E            detailed / fast animation (Explain mode)
M            Explain / Compare mode
V            3-D / top view
C            reset the camera
N            skip the intro

Mouse on the animation: drag to rotate, wheel to zoom."""


# ---------------------------------------------------------------------------------
#  The animation view: shows the frames Manim draws, turns mouse drags into rotation
# ---------------------------------------------------------------------------------
class SceneView(QtWidgets.QWidget):
    ASPECT = 16 / 9

    def __init__(self):
        super().__init__()
        self.image = None
        self.scene = None
        self.last_pos = None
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
        p.fillRect(self.rect(), Qt.black)
        if self.image is not None:
            p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
            p.drawImage(self.target_rect(), self.image)

    # mouse: rotate and zoom the camera
    def mousePressEvent(self, e):
        self.last_pos = e.position()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        self.last_pos = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseMoveEvent(self, e):
        if self.last_pos is None or self.scene is None:
            return
        d = e.position() - self.last_pos
        self.last_pos = e.position()
        frame = self.scene.frame
        frame.increment_theta(-0.008 * d.x())
        frame.increment_phi(-0.008 * d.y())

    def wheelEvent(self, e):
        if self.scene is not None:
            self.scene.frame.scale(0.9 if e.angleDelta().y() > 0 else 1 / 0.9)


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
        self.setStyleSheet(f"QGroupBox {{ color: {RUN_HEX[r]}; font-weight: bold; }}")
        lay = QtWidgets.QVBoxLayout(self)
        presets = QtWidgets.QHBoxLayout()
        for name in PRESETS:
            b = QtWidgets.QPushButton(name)
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(", ".join(f"{LABELS[k]} {fmt(k, v)}" for k, v in PRESETS[name].items()))
            b.clicked.connect(lambda _=False, n=name: self.apply_preset(n))
            presets.addWidget(b)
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
        for k, v in PRESETS[name].items():
            self.controls[k].set_value(v)
        self.emit_change()

    def emit_change(self):
        self.changed.emit(self.r, self.params())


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
        self.setCentralWidget(self.view)
        self.build_actions()
        self.build_menus_and_toolbar()
        self.build_panel()
        self.status = QtWidgets.QLabel()
        self.statusBar().addWidget(self.status, 1)
        self.resize(1500, 820)

    # ---- actions: every one sends a key to the animation (same keys as manim_demo.py)
    def build_actions(self):
        st = self.style().standardIcon
        S = QtWidgets.QStyle
        spec = [  # name, text, shortcut, key code sent to the scene, icon
            ("play", "Play", "Space", Keys.SPACE, S.SP_MediaPlay),
            ("back", "Step back", "Left", Keys.LEFT, S.SP_MediaSeekBackward),
            ("step", "Step", "Right", Keys.RIGHT, S.SP_MediaSeekForward),
            ("reset", "Reset", "R", ord("r"), S.SP_BrowserReload),
            ("end", "Jump to end", "B", ord("b"), S.SP_MediaSkipForward),
            ("slower", "Slower", "Down", Keys.DOWN, S.SP_ArrowDown),
            ("faster", "Faster", "Up", Keys.UP, S.SP_ArrowUp),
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
            if icon is not None:
                a.setIcon(st(icon))
            a.triggered.connect(lambda _=False, k=key: self.send(k))
            self.addAction(a)
            self.acts[name] = a
        self.acts["detail"].setCheckable(True)
        self.acts["detail"].setChecked(True)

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
        for n in ("mode", "view", "camera", "skip"):
            m.addAction(a[n])
        m = self.menuBar().addMenu("&Help")
        m.addAction("Keys and mouse", lambda: QtWidgets.QMessageBox.information(
            self, "Keys and mouse", KEY_HELP))
        m.addAction("About", lambda: QtWidgets.QMessageBox.about(
            self, "About", "Harmony Search lab\n\nHarmony Search on the Rastrigin function,\n"
                           "animated with ManimGL (github.com/3b1b/manim)."))

        tb = self.addToolBar("Playback")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for n in ("play", "back", "step", "reset", "end"):
            tb.addAction(a[n])
        tb.addSeparator()
        tb.addAction(a["slower"])
        self.speed_label = QtWidgets.QLabel(" x1 ")
        tb.addWidget(self.speed_label)
        tb.addAction(a["faster"])
        tb.addSeparator()
        tb.addAction(a["detail"])
        tb.addAction(a["view"])
        tb.addAction(a["camera"])
        for b in tb.findChildren(QtWidgets.QToolButton):
            b.setFocusPolicy(Qt.NoFocus)

    # ---- the dock panel on the left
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
        hint.setStyleSheet("color: #999;")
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
        self.budget = ParamControl("budget", 2000, "white")
        self.budget.committed.connect(lambda: self.send(("budget", None, self.budget.value)))
        bl.addWidget(self.budget)
        lay.addWidget(budget_box)
        lay.addStretch(1)

        dock = QtWidgets.QDockWidget("Parameters", self)
        dock.setWidget(panel)
        dock.setFeatures(QtWidgets.QDockWidget.DockWidgetMovable
                         | QtWidgets.QDockWidget.DockWidgetFloatable)
        dock.setMinimumWidth(300)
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
        self.acts["play"].setText("Pause" if s.playing else "Play")
        self.acts["play"].setIcon(self.style().standardIcon(
            QtWidgets.QStyle.SP_MediaPause if s.playing else QtWidgets.QStyle.SP_MediaPlay))
        self.acts["detail"].setChecked(s.explain)
        self.acts["detail"].setEnabled(s.mode == "explain")
        self.mode_btns[s.mode].setChecked(True)
        self.speed_label.setText(f" x{s.speed:g} ")
        parts = ["playing" if s.playing else "paused", f"{s.mode} mode",
                 f"evaluations {s.ev} / {s.budget}"]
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

    def __init__(self, win, **kwargs):
        self.win = win
        self.next_frame = time.time()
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


def dark_palette():
    p = QtGui.QPalette()
    for role, c in [(QtGui.QPalette.Window, "#1e1e1e"), (QtGui.QPalette.WindowText, "#e6e6e6"),
                    (QtGui.QPalette.Base, "#141414"), (QtGui.QPalette.AlternateBase, "#262626"),
                    (QtGui.QPalette.Text, "#e6e6e6"), (QtGui.QPalette.Button, "#2b2b2b"),
                    (QtGui.QPalette.ButtonText, "#e6e6e6"), (QtGui.QPalette.Highlight, "#3b8ed0"),
                    (QtGui.QPalette.HighlightedText, "#ffffff"), (QtGui.QPalette.ToolTipBase, "#2b2b2b"),
                    (QtGui.QPalette.ToolTipText, "#e6e6e6")]:
        p.setColor(role, QtGui.QColor(c))
    p.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Text, QtGui.QColor("#777"))
    p.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.ButtonText, QtGui.QColor("#777"))
    return p


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(dark_palette())
    app.setStyleSheet("QPushButton:checked { background: #3b6ea5; color: white; font-weight: bold; }")
    win = MainWindow()
    win.show()
    app.processEvents()
    scene = QtHarmonySearch(win, camera_config=dict(resolution=win.view.render_size(), fps=30))
    win.scene = win.view.scene = scene
    scene.run()          # returns when the window is closed


if __name__ == "__main__":
    main()
