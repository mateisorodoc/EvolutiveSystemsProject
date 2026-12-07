"""Runs the Harmony Search lab and saves window screenshots for the slides (shots/)."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from PySide6 import QtCore, QtWidgets
from manimlib.event_keys import Keys
import qt_app

OUT = os.path.join(HERE, "shots")
os.makedirs(OUT, exist_ok=True)
log = open(os.path.join(HERE, "capture_log.txt"), "w")

T0 = time.time()
state = {"hud": None, "done": set(), "n": 0}

# (seconds after the HUD appears, event)
PLAN = [(1, Keys.RIGHT), (14, Keys.RIGHT), (27, Keys.RIGHT), (40, Keys.RIGHT),
        (53, ord("e")), (54, Keys.SPACE), (64, Keys.SPACE),
        (66, ("mode", None, "compare")), (70, Keys.SPACE), (85, Keys.SPACE),
        (87, ord("b")), (91, ord("v")), (96, ord("v")),
        (99, ("mode", None, "explain")), (103, ord("b")), (107, ord("v")),
        (113, "quit")]


def tick(win):
    s = win.scene
    now = time.time() - T0
    if s is None:
        return
    if state["hud"] is None and hasattr(s, "ev_label"):
        state["hud"] = now
        print(f"hud ready at {now:.1f}", file=log, flush=True)
    # screenshot of the whole window
    state["n"] += 1
    phase = "intro" if state["hud"] is None else "run"
    rel = now if state["hud"] is None else now - state["hud"]
    win.grab().save(os.path.join(OUT, f"{phase}_{rel:06.1f}.png"))
    if state["hud"] is not None:
        for i, (t, ev) in enumerate(PLAN):
            if i not in state["done"] and rel >= t:
                state["done"].add(i)
                print(f"{rel:.1f} send {ev}", file=log, flush=True)
                if ev == "quit":
                    win.close()
                else:
                    s.events.append(ev)


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(qt_app.dark_palette())
    app.setStyleSheet("QPushButton:checked { background: #3b6ea5; color: white; font-weight: bold; }")
    win = qt_app.MainWindow()
    win.resize(1600, 900)
    win.move(20, 20)
    win.show()
    app.processEvents()
    timer = QtCore.QTimer()
    timer.timeout.connect(lambda: tick(win))
    timer.start(800)
    try:
        scene = qt_app.QtHarmonySearch(win, camera_config=dict(resolution=win.view.render_size(), fps=30))
        win.scene = win.view.scene = scene
        scene.run()
    except Exception as e:
        import traceback; traceback.print_exc(file=log)
    print("finished", file=log, flush=True)


if __name__ == "__main__":
    main()
