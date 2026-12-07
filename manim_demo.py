"""Harmony Search lab: the 3Blue1Brown-style animation (ManimGL, github.com/3b1b/manim).

The app window (parameter panel, menus, toolbar) is qt_app.py:

    .venv\\Scripts\\python qt_app.py

This file is the animation itself. Two modes:
  * Explain  - one Harmony Search run, every improvisation animated in detail
               next to the live Harmony Memory table.
  * Compare  - two Harmony Search runs with different parameters, side by side, with
               a convergence graph. Try the "Stuck" preset: it converges quickly...
               into a local minimum.

It also runs on its own in a plain Manim window (keyboard only, default parameters):

    .venv\\Scripts\\manimgl manim_demo.py HarmonySearchApp

Keys:
    SPACE  play / pause        RIGHT  one step          LEFT  one step back
    R      reset to the start  UP/DOWN faster / slower  E     detailed / fast animation
    M      Explain / Compare   V      3-D / top view    B     jump to the end
    C      reset the camera    N      skip the intro    hold D + move mouse: rotate
"""
import os
import sys
import tempfile
from bisect import bisect_right

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manimlib import *  # noqa: E402,F403
from manimlib.event_keys import Keys  # noqa: E402

from rastrigin import rastrigin, LOW, HIGH  # noqa: E402
from harmony_search import harmony_search  # noqa: E402

# "basic" LaTeX template: needs no extra fonts; keep LaTeX temp files out of the project
manim_config.tex.template = "basic"
manim_config.directories.latex_cache = os.path.join(tempfile.gettempdir(), "manim_latex")

# 3Blue1Brown look: text in CMU Serif (the font of his videos, bundled in fonts/),
# a dark background, BLUE_E surfaces with a thin white mesh.
FONT = "CMU Serif"
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
try:
    import manimpango
    for _f in sorted(os.listdir(FONT_DIR)):
        if _f.lower().endswith((".ttf", ".otf")):
            manimpango.register_font(os.path.join(FONT_DIR, _f))
    manim_config.text.font = FONT
except Exception as _e:              # keep working with the default font
    print("could not load CMU Serif, using the default font:", _e)

BACKGROUND = "#0b0b0b"
SURFACE_COLOR, SURFACE_OPACITY = BLUE_E, 0.85
MAX_SPEED = 4096                     # UP doubles the speed up to this (x0.25 ... x4096)

PRESETS = {
    "Classic": dict(hms=20, hmcr=0.9, par=0.3, bw=0.2),   # the textbook setting
    "Stuck": dict(hms=5, hmcr=1.0, par=0.3, bw=0.02),     # no random notes, tiny steps
    "No memory": dict(hms=20, hmcr=0.0, par=0.3, bw=0.2),  # only random notes
    # "Random" (in the app) draws new random values for every parameter on each click
}
# allowed values of every parameter (sliders snap to these)
CHOICES = {
    "hms": list(range(2, 51)),
    "hmcr": [round(float(v), 2) for v in np.arange(0, 1.0001, 0.05)],
    "par": [round(float(v), 2) for v in np.arange(0, 1.0001, 0.05)],
    "bw": [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0],
    "seed": list(range(0, 100)),
    "budget": list(range(500, 5001, 250)),
}
LABELS = {"hms": "HMS", "hmcr": "HMCR", "par": "PAR", "bw": "bw", "seed": "seed",
          "budget": "evaluations"}
RUN_COLORS = [YELLOW, TEAL]
RUN_NAMES = ["Run A", "Run B"]

VIEW_TOP = (0, 0, 0)  # camera angles (theta, phi, gamma), degrees: straight down
VIEWS = {             # per mode: 3-D angles, camera centre, frame height
    "explain": ((-20, 60, 0), (1.6, -0.5, 0), 8.8),
    "compare": ((0, 58, 0), (0, -0.9, 0), 9.4),
}
# where things sit on screen (fixed-frame coordinates; the screen is 14.2 x 8)
CAPTION_POS, CAPTION_WIDTH = np.array([-6.8, 3.65, 0]), 10.2
HUD_X, HUD_Y = -6.8, -2.85           # evaluation counter and best f, bottom left
TITLE_X = (-3.55, 3.55)               # Compare mode: centre of each run's titles


def txt(text, font_size=24, color=WHITE):
    """Text that really takes the colour (this ManimGL version ignores Text(color=...))."""
    return Text(text, font_size=font_size).set_color(color)


def set_text(mob, text, font_size, color=WHITE):
    """Re-render a Text mobject, but only when its content really changed (it is slow)."""
    key = (text, font_size, color)
    if getattr(mob, "text_key", None) == key:
        return False
    mob.become(txt(text, font_size, color))
    mob.text_key = key
    return True


def fmt(key, v):
    return f"{v:.2f}" if key in ("hmcr", "par", "bw") else f"{int(v)}"


# ---------------------------------------------------------------------------------
#  Landscape: axes + Rastrigin surface + the map (x, y) -> point on the surface
# ---------------------------------------------------------------------------------
class Landscape:
    def __init__(self, size=6.0, center=ORIGIN):
        self.axes = ThreeDAxes(
            x_range=(LOW, HIGH, 1), y_range=(LOW, HIGH, 1), z_range=(0, 90, 30),
            width=size, height=size, depth=size * 0.3,
            axis_config=dict(include_ticks=False, stroke_color=GREY_B, stroke_width=1),
        )
        self.axes.shift(np.array(center) - self.axes.c2p(0, 0, 0))
        # the axes map (x, y, z) linearly to the scene: origin + x*ex + y*ey + z*ez
        o = self.axes.c2p(0, 0, 0)
        self.basis = np.array([self.axes.c2p(1, 0, 0) - o, self.axes.c2p(0, 1, 0) - o,
                               self.axes.c2p(0, 0, 1) - o])
        self.origin = o

        def graph(func):
            return self.axes.get_graph(func, color=SURFACE_COLOR, opacity=SURFACE_OPACITY,
                                       resolution=(121, 121))

        self.surface = graph(lambda u, v: rastrigin([u, v]))
        self.flat = graph(lambda u, v: 0.0)  # the surface on screen (the intro bends it)
        for s in (self.surface, self.flat):
            s.set_shading(0.35, 0.3, 0.5)
        self.mesh = SurfaceMesh(self.surface, resolution=(21, 21), stroke_width=0.5,
                                stroke_color=WHITE)
        self.mesh.set_stroke(opacity=0.22)

    def park(self, hidden):
        """An invisible surface still hides what is behind it, so move hidden ones far away."""
        if hidden != getattr(self, "parked", False):
            self.flat.shift(60 * (IN if hidden else OUT))
            self.parked = hidden

    def lift(self, xy, dz=0.08):
        """(x, y) points -> 3-D points sitting just above the surface."""
        xy = np.atleast_2d(xy)
        xyz = np.column_stack([xy, rastrigin(xy)])
        return self.origin + xyz @ self.basis + dz * OUT

    def path(self, xy0, xy1, n=24):
        """Points following the surface from xy0 to xy1."""
        t = np.linspace(0, 1, n)[:, None]
        return self.lift((1 - t) * np.asarray(xy0) + t * np.asarray(xy1))

    def curve(self, xy0, xy1, color, width=3, n=60):
        line = VMobject().set_points_as_corners(self.path(xy0, xy1, n))
        line.set_stroke(color, width).deactivate_depth_test()
        return line

    def x_line(self, x, color):
        """All points with this x: a curve across the surface (used to build new points)."""
        return self.curve([x, LOW], [x, HIGH], color)

    def y_line(self, y, color):
        return self.curve([LOW, y], [HIGH, y], color)


# ---------------------------------------------------------------------------------
#  Track: one Harmony Search run drawn on a landscape (dots, best point, best path)
# ---------------------------------------------------------------------------------
class Track:
    def __init__(self, name, color, history, land):
        self.name, self.color, self.hist, self.land = name, color, history, land
        self.start = history[0]["evals"]            # = HMS (initial memory evaluations)
        self.dots = Group(*(GlowDot(p, color=color, radius=0.16)
                            for p in land.lift(history[0]["points"])))
        self.best = GlowDot(color=WHITE, radius=0.32)
        self.trace = VMobject().set_stroke(WHITE, 3, opacity=0.9)
        for m in (self.dots, self.best, self.trace):
            m.deactivate_depth_test()

        # best point after every step, and where it changed (for the traced path)
        self.best_xy = np.array([h["points"][h["scores"].argmin()] for h in history])
        moved = [0] + [k for k in range(1, len(history))
                       if not np.allclose(self.best_xy[k], self.best_xy[k - 1])]
        self.change_steps = moved
        self.segments = [land.lift(self.best_xy[0])] + [
            land.path(self.best_xy[moved[i - 1]], self.best_xy[moved[i]])
            for i in range(1, len(moved))]

    def mobjects(self):
        return [self.trace, self.dots, self.best]

    def index(self, ev):
        """History index at `ev` evaluations."""
        return int(np.clip(ev - self.start, 0, len(self.hist) - 1))

    def show(self, ev):
        """Put everything in the state after `ev` evaluations (instantly)."""
        k = self.index(ev)
        for dot, p in zip(self.dots, self.land.lift(self.hist[k]["points"])):
            dot.move_to(p)
        self.best.move_to(self.land.lift(self.best_xy[k])[0])
        pts = np.vstack(self.segments[:bisect_right(self.change_steps, k)])
        if len(pts) < 2:
            pts = np.vstack([pts, pts])
        self.trace.set_points_as_corners(pts)

    def stuck_info(self, ev, budget):
        """(stuck?, best xy, best f): best f > 0.5 and it improved by less than 0.05
        during the last 30% of the budget."""
        k = self.index(ev)
        best = self.hist[k]["best"]
        window = 0.3 * budget
        if self.hist[k]["evals"] - self.hist[0]["evals"] < window:
            return False, self.best_xy[k], best
        before = self.hist[self.index(self.hist[k]["evals"] - window)]["best"]
        return best > 0.5 and before - best < 0.05, self.best_xy[k], best


# ---------------------------------------------------------------------------------
#  Harmony Memory table (fixed on screen, right side); row height adapts to HMS
# ---------------------------------------------------------------------------------
class MemoryTable(VGroup):
    COLS = (0.0, 0.75, 1.75, 2.75)   # x position of the columns #, x, y, f

    def __init__(self, n, corner=np.array([3.75, 3.4, 0])):
        super().__init__()
        self.corner = corner
        self.row_h = min(0.27, 6.0 / (n + 2))
        fs = max(9, int(18 * self.row_h / 0.27))
        self.title = txt("Harmony Memory", font_size=24).move_to(corner + [1.35, 0.25, 0])
        heads = VGroup(*(txt(t, font_size=20, color=GREY_B).move_to(self.at(-1.2, c))
                         for c, t in enumerate(["#", "x", "y", "f(x,y)"])))
        self.rows = VGroup()
        for i in range(n):
            row = VGroup(
                Integer(i, font_size=fs),
                *(DecimalNumber(0, num_decimal_places=2, include_sign=True, font_size=fs)
                  for _ in range(2)),
                DecimalNumber(0, num_decimal_places=2, font_size=fs),
            )
            for c, m in enumerate(row):
                m.move_to(self.at(i, c))
            self.rows.add(row)
        self.extra = VGroup(   # one more row under the table: the new harmony
            txt("new", font_size=fs),
            *(DecimalNumber(0, num_decimal_places=2, include_sign=True, font_size=fs)
              for _ in range(2)),
            DecimalNumber(0, num_decimal_places=2, font_size=fs),
        )
        for c, m in enumerate(self.extra):
            m.move_to(self.at(n + 0.4, c))
        self.extra.fix_in_frame()      # not part of the table: shown only while explaining
        self.add(self.title, heads, self.rows)
        self.fix_in_frame()
        self.shown = {}

    def at(self, i, c):
        return self.corner + np.array([self.COLS[c], -(i + 1.6) * self.row_h, 0])

    def cell(self, i, c):
        return self.rows[i][c]

    def update_from(self, snap):
        pts, scores = snap["points"], snap["scores"]
        best, worst = scores.argmin(), scores.argmax()
        for i, row in enumerate(self.rows):
            vals = (pts[i, 0], pts[i, 1], scores[i])
            if self.shown.get(i) != vals:
                for c, v in enumerate(vals, start=1):
                    row[c].set_value(v)
                    row[c].move_to(self.at(i, c)).fix_in_frame()
                self.shown[i] = vals
            row.set_color(GREEN if i == best else RED if i == worst else GREY_A)

    def put_extra(self, c, value):
        self.extra[c].set_value(value)
        self.extra[c].move_to(self.at(len(self.rows) + 0.4, c)).fix_in_frame()


# ---------------------------------------------------------------------------------
#  The app
# ---------------------------------------------------------------------------------
class HarmonySearchApp(Scene):
    def setup(self):
        super().setup()
        self.camera.background_rgba = list(color_to_rgba(BACKGROUND))
        # keys (int codes) and commands from the app window: (kind, run, value) tuples.
        # They are handled one at a time by the main loop, between animations.
        self.events = []
        self.playing = False
        self.explain = True         # detailed animation of every step
        self.speed = 1.0
        self.view3d = True
        self.mode = "explain"
        self.caption = VMobject()
        self.params = [dict(PRESETS["Classic"], seed=1), dict(PRESETS["Stuck"], seed=1)]
        self.budget = 2000

    # ========================== building ==========================
    def construct(self):
        self.ex_land = Landscape(size=5.6)
        self.cmp_lands = [Landscape(size=5.0, center=[-3.3, 0, 0]),
                          Landscape(size=5.0, center=[3.3, 0, 0])]
        # The surfaces must be the first things drawn (a quirk of ManimGL's GPU
        # renderer), so add all three now, invisible.
        self.add(self.ex_land.flat.set_opacity(0))
        for land in self.cmp_lands:
            land.flat.become(land.surface)
            self.add(land.flat.set_opacity(0))
            land.park(True)
        self.ex_track = None
        self.cmp_tracks = [None, None]
        for r in (0, 1):
            self.run_search(r, add=False)
        self.ev = self.start_ev()

        self.intro()
        self.build_hud()
        self.refresh()
        self.loop()

    @property
    def tracks(self):
        return [self.ex_track] if self.mode == "explain" else self.cmp_tracks

    def start_ev(self):
        return min(t.start for t in self.tracks)

    def run_search(self, r, add=True):
        """(Re)run Harmony Search number r with its current parameters."""
        p = self.params[r]
        hist = harmony_search(rastrigin, 2, LOW, HIGH, self.budget, seed=p["seed"],
                              hms=p["hms"], hmcr=p["hmcr"], par=p["par"], bw=p["bw"])[2]
        pairs = [(1, self.cmp_lands[r])]
        if r == 0:
            pairs.append((0, self.ex_land))
        for kind, land in pairs:
            old = self.ex_track if kind == 0 else self.cmp_tracks[r]
            if old is not None:
                self.remove(*old.mobjects())
            track = Track(RUN_NAMES[r], RUN_COLORS[r], hist, land)
            if kind == 0:
                self.ex_track = track
            else:
                self.cmp_tracks[r] = track
            visible = (kind == 0) == (self.mode == "explain")
            if add and visible:
                self.add(*track.mobjects())

    # ========================== intro (N skips it) ==========================
    def iplay(self, *anims, **kw):
        if ord("n") in self.events:
            self.skip_animations = True
        self.play(*anims, **kw)

    def intro(self):
        frame, land = self.frame, self.ex_land
        frame.reorient(*VIEW_TOP, ORIGIN, 8)

        title = txt("Harmony Search", font_size=56)
        sub = txt("looking for the minimum of the Rastrigin function", font_size=30,
                  color=GREY_B).next_to(title, DOWN)
        VGroup(title, sub).fix_in_frame()
        self.iplay(Write(title), run_time=1.5)
        self.iplay(FadeIn(sub, shift=0.3 * UP))
        self.iplay(FadeOut(title), FadeOut(sub), run_time=1.5)

        formula = Tex(r"f(x,y) = 20 + x^2 + y^2 - 10\cos(2\pi x) - 10\cos(2\pi y)",
                      font_size=40)
        formula.to_edge(UP).fix_in_frame()
        bowl = formula["x^2 + y^2"]
        ripples = VGroup(formula[r"10\cos(2\pi x)"], formula[r"10\cos(2\pi y)"])
        self.iplay(Write(formula), run_time=2)

        self.iplay(land.flat.animate.set_opacity(SURFACE_OPACITY), ShowCreation(land.axes))
        angles, center, height = VIEWS["explain"]
        self.iplay(frame.animate.reorient(*angles, center, height), run_time=2)

        b_lab = txt("a bowl...", font_size=30, color=YELLOW).fix_in_frame()
        b_lab.next_to(formula, DOWN).align_to(bowl, LEFT)
        self.iplay(bowl.animate.set_color(YELLOW), FadeIn(b_lab))
        bowl_surface = land.axes.get_graph(lambda u, v: u * u + v * v, color=SURFACE_COLOR,
                                           opacity=SURFACE_OPACITY, resolution=(121, 121))
        self.iplay(Transform(land.flat, bowl_surface), run_time=2)

        r_lab = txt("...plus ripples", font_size=30, color=TEAL).fix_in_frame()
        r_lab.next_to(formula, DOWN).align_to(ripples, LEFT)
        self.iplay(ripples.animate.set_color(TEAL), FadeIn(r_lab))
        self.iplay(Transform(land.flat, land.surface), run_time=2.5)
        self.iplay(ShowCreation(land.mesh), run_time=1.5)

        mini = GlowDot(land.lift([0, 0])[0], color=GREEN, radius=0.3)
        traps = GlowDots(land.lift([(i, j) for i in range(-4, 5) for j in range(-4, 5)
                                    if (i, j) != (0, 0)]), color=TEAL, radius=0.12)
        note = Tex(r"\text{global minimum: } f(0,0) = 0", font_size=34).set_color(GREEN)
        note.fix_in_frame().to_corner(DL)
        self.iplay(FadeOut(b_lab), FadeOut(r_lab), FadeIn(mini, scale=3), Write(note))
        note2 = txt("...hidden among many local minima (traps)", font_size=28,
                    color=TEAL).fix_in_frame().next_to(note, UP, aligned_edge=LEFT)
        self.iplay(FadeIn(traps), FadeIn(note2))
        self.iplay(FadeOut(traps), FadeOut(note2), FadeOut(note), FadeOut(formula), run_time=1.5)
        self.ex_land.minimum = mini

        t = self.ex_track
        t.show(self.ev)
        text = txt(f"Harmony Memory: {self.params[0]['hms']} random harmonies (points)",
                   font_size=30, color=t.color).fix_in_frame().to_edge(UP)
        self.iplay(LaggedStartMap(FadeIn, t.dots, scale=4, lag_ratio=0.05), FadeIn(text))
        self.iplay(FadeOut(text))
        self.add(t.trace, t.best)

        self.skip_animations = False
        self.events = [e for e in self.events if e != ord("n")]

    def params_changed(self, r):
        self.run_search(r)
        self.after_rerun(f"{RUN_NAMES[r]} re-run with the new parameters")

    def budget_changed(self):
        for r in (0, 1):
            self.run_search(r)
        self.build_graph()
        self.after_rerun(f"budget set to {self.budget} evaluations")

    def after_rerun(self, message):
        self.playing = False
        self.build_table()
        self.reset(message)

    # ========================== HUD: table, numbers, graph ==========================
    def build_hud(self):
        # texts are only re-rendered when they change; numbers use fast DecimalNumbers
        self.ev_label = txt("evaluations:", 20, GREY_A)
        self.ev_num = Integer(0, font_size=20)
        self.ev_total = txt("", 20, GREY_A)
        self.best_labels = [txt("", 20), txt("", 20)]
        self.best_nums = [DecimalNumber(0, num_decimal_places=4, font_size=20) for _ in range(2)]
        self.stuck_lines = [txt("", 17), txt("", 17)]
        self.rings = [VMobject(), VMobject()]
        self.titles = VGroup()
        self.table = None
        self.graph = VGroup()
        self.add(self.ev_label, self.ev_num, self.ev_total, *self.best_labels,
                 *self.best_nums, *self.stuck_lines)
        self.build_table()
        self.build_graph()

    def build_table(self):
        if self.table is not None:
            self.remove(self.table)
        self.table = MemoryTable(self.params[0]["hms"])
        if self.mode == "explain":
            self.add(self.table)

    def build_graph(self):
        """Convergence graph for Compare mode: y = log10(best f) + 6, x = evaluations."""
        self.remove(self.graph)
        step = 250 if self.budget <= 1000 else 500 if self.budget <= 2500 else 1000
        ax = Axes(x_range=(0, self.budget, step), y_range=(0, 8, 2), width=4.2,
                  height=1.6, axis_config=dict(stroke_color=GREY_B, stroke_width=1.5))
        ax.x_axis.add_numbers(font_size=13, num_decimal_places=0)
        ax.move_to([4.6, -2.65, 0])
        ax.add(VGroup(*(Tex(f"10^{{{v - 6}}}", font_size=15).next_to(ax.c2p(0, v), LEFT, buff=0.1)
                        for v in (0, 2, 4, 6, 8))))
        lab = txt("best f (log scale) vs. evaluations", 13, GREY_B).next_to(ax, UP, buff=0.08)
        self.curves = [VMobject().set_stroke(c, 2.5) for c in RUN_COLORS]
        self.graph_axes = ax
        self.graph = VGroup(ax, lab, *self.curves).fix_in_frame()
        if self.mode == "compare":
            self.add(self.graph)

    def refresh(self):
        """Update every number/label on screen for the current state."""
        def place(m, row):
            m.move_to([HUD_X, HUD_Y - 0.36 * row, 0], aligned_edge=LEFT).fix_in_frame()

        place(self.ev_label, 0)
        self.ev_num.set_value(self.ev).next_to(self.ev_label, RIGHT).fix_in_frame()
        set_text(self.ev_total, f"/ {self.budget}", 20, GREY_A)
        self.ev_total.next_to(self.ev_num, RIGHT).fix_in_frame()
        for r in range(2):
            label, num = self.best_labels[r], self.best_nums[r]
            if r < len(self.tracks):
                t = self.tracks[r]
                if set_text(label, f"{t.name}   best f =", 20, t.color):
                    place(label, 1 + r)
                num.set_value(t.hist[t.index(self.ev)]["best"]).set_opacity(1)
                num.next_to(label, RIGHT).fix_in_frame()
            else:
                set_text(label, "", 20)
                num.set_opacity(0)
        if self.mode == "explain":
            self.table.update_from(self.ex_track.hist[self.ex_track.index(self.ev)])
            for line in self.stuck_lines:
                set_text(line, "", 16)
        else:
            self.refresh_compare()

    def refresh_compare(self):
        sig = str(self.params)
        if getattr(self, "titles_sig", None) != sig:     # rebuild titles only when needed
            self.remove(self.titles)
            self.titles = VGroup()
            for r, t in enumerate(self.cmp_tracks):
                p = self.params[r]
                title = txt(f"{t.name}:  HMS {p['hms']}  HMCR {p['hmcr']:.2f}  PAR {p['par']:.2f}"
                            f"  bw {p['bw']:.2f}  seed {p['seed']}", 16, t.color)
                self.titles.add(title.set_max_width(6.6).move_to([TITLE_X[r], 3.7, 0]))
            self.titles_sig = sig
            self.add(self.titles.fix_in_frame())
        for r, t in enumerate(self.cmp_tracks):
            stuck, xy, best = t.stuck_info(self.ev, self.budget)
            self.remove(self.rings[r])
            if stuck:
                msg = f"stuck in a local minimum at ({xy[0]:+.2f}, {xy[1]:+.2f}),  f = {best:.3f}"
                set_text(self.stuck_lines[r], msg, 16, RED)
                self.rings[r] = Circle(radius=0.28).set_stroke(RED, 3)
                self.rings[r].move_to(t.land.lift(xy)[0]).deactivate_depth_test()
                self.add(self.rings[r])
            elif best < 0.01:
                set_text(self.stuck_lines[r], "reached the global minimum region  (f < 0.01)", 16, GREEN)
            else:
                set_text(self.stuck_lines[r], "", 16)
            self.stuck_lines[r].set_max_width(6.6).move_to([TITLE_X[r], 3.3, 0]).fix_in_frame()
            # convergence curve up to now
            last = t.index(self.ev)
            ks = np.unique(np.linspace(0, last, min(last + 1, 300)).astype(int))
            ax = self.graph_axes
            o = ax.c2p(0, 0)
            ex, ey = ax.c2p(1, 0) - o, ax.c2p(0, 1) - o
            xs = np.array([t.hist[k]["evals"] for k in ks], dtype=float)
            ys = np.log10(np.maximum([t.hist[k]["best"] for k in ks], 1e-6)) + 6
            pts = o + xs[:, None] * ex + ys[:, None] * ey
            if len(pts) < 2:
                pts = np.vstack([pts, pts])
            self.curves[r].set_points_as_corners(pts).fix_in_frame()

    def say(self, text, color=WHITE, run_time=0.4, key=None):
        """Replace the caption at the top of the animation area. With `key`, the text
        is white and only that phrase gets `color` (the way 3b1b colours terms)."""
        new = txt(text, font_size=28, color=WHITE if key else color)
        if key:
            try:
                new[key].set_color(color)
            except Exception:
                new.set_color(color)
        new.set_max_width(CAPTION_WIDTH)
        new.move_to(CAPTION_POS, aligned_edge=LEFT).fix_in_frame()
        self.play(FadeTransform(self.caption, new), run_time=run_time / self.speed)
        self.caption = new

    def clear_caption(self, run_time=0.2):
        if len(self.caption.get_points()) or len(self.caption.submobjects):
            self.play(FadeOut(self.caption), run_time=run_time / self.speed)
        self.caption = VMobject()

    # ========================== modes and camera ==========================
    def view(self):
        angles, center, height = VIEWS[self.mode]
        return (*(angles if self.view3d else VIEW_TOP), center, height)

    def set_mode(self, mode):
        if mode == self.mode:
            return
        self.playing = False
        self.clear_caption()
        old_lands = [self.ex_land] if self.mode == "explain" else self.cmp_lands
        old_tracks = self.tracks
        self.mode = mode
        new_lands = [self.ex_land] if mode == "explain" else self.cmp_lands
        out = [FadeOut(m) for t in old_tracks for m in t.mobjects()]
        out += [FadeOut(VGroup(l.axes, l.mesh)) for l in old_lands]
        out += [l.flat.animate.set_opacity(0) for l in old_lands]
        out += [FadeOut(m) for m in (self.table, self.graph, self.titles, *self.rings,
                                     *self.stuck_lines) if m in self.mobjects]
        if hasattr(self.ex_land, "minimum"):
            out.append(FadeOut(self.ex_land.minimum))
        self.play(*out, run_time=0.6)
        self.remove(self.titles, *self.rings)
        self.titles_sig = None
        for land in old_lands:
            land.park(True)
        for land in new_lands:
            land.park(False)
        self.speed = 4.0 if mode == "compare" else 1.0
        self.ev = max(self.ev, self.start_ev())
        for t in self.tracks:
            t.show(self.ev)
        anims = [l.flat.animate.set_opacity(SURFACE_OPACITY) for l in new_lands]
        anims += [FadeIn(VGroup(l.axes, l.mesh)) for l in new_lands]
        anims += [FadeIn(m) for t in self.tracks for m in t.mobjects()]
        anims += [FadeIn(self.table if mode == "explain" else self.graph)]
        anims += [self.frame.animate.reorient(*self.view())]
        if mode == "explain" and hasattr(self.ex_land, "minimum"):
            anims.append(FadeIn(self.ex_land.minimum))
        self.add(*self.stuck_lines)
        self.play(*anims, run_time=1.2)
        self.refresh()

    # ========================== the player ==========================
    def on_key_press(self, symbol, modifiers):
        ours = {Keys.SPACE, Keys.LEFT, Keys.RIGHT, Keys.UP, Keys.DOWN,
                *map(ord, "rembvcn")}
        self.events.append(symbol)
        if symbol not in ours:          # leave the rest (quit, etc.) to Manim
            super().on_key_press(symbol, modifiers)

    interactive = False   # True when something other than a Manim window drives the scene

    def loop(self):
        if self.window is None and not self.interactive:
            return
        while not self.is_window_closing():
            if self.events:
                self.handle_event(self.events.pop(0))
            elif self.playing and self.ev < self.budget:
                self.step_forward()
            else:
                if self.playing:                      # reached the end
                    self.playing = False
                    self.refresh()
                self.wait(1 / 30)

    def handle_event(self, ev):
        if not isinstance(ev, tuple):
            return self.handle_key(ev)
        if any(isinstance(e, tuple) and e[:2] == ev[:2] for e in self.events):
            return                      # a newer request of the same kind is waiting: skip this one
        kind, r, value = ev
        if kind == "params" and value != self.params[r]:
            self.params[r] = dict(value)
            self.params_changed(r)
        elif kind == "budget" and value != self.budget:
            self.budget = value
            self.budget_changed()
        elif kind == "mode":
            self.set_mode(value)
        elif kind == "speed":
            self.speed = float(np.clip(value, 0.25, MAX_SPEED))
        elif kind == "camera":           # smooth move to (theta, phi, gamma) in degrees
            _, center, height = VIEWS[self.mode]
            self.play(self.frame.animate.reorient(*value, center, height), run_time=0.8)
        self.refresh()

    def handle_key(self, key):
        if key == Keys.SPACE:
            self.playing = not self.playing
            if self.playing and self.ev >= self.budget:
                self.reset()
                self.playing = True
        elif key == Keys.RIGHT:
            self.playing = False
            if self.ev < self.budget:
                self.step_forward(single=True)
        elif key == Keys.LEFT:
            self.playing = False
            self.jump_to(max(self.ev - 1, self.start_ev()))
        elif key == ord("r"):
            self.reset()
        elif key == Keys.UP:
            self.speed = min(self.speed * 2, MAX_SPEED)
        elif key == Keys.DOWN:
            self.speed = max(self.speed / 2, 0.25)
        elif key == ord("e"):
            self.explain = not self.explain
        elif key == ord("m"):
            self.set_mode("compare" if self.mode == "explain" else "explain")
        elif key == ord("b"):
            self.playing = False
            self.jump_to(self.budget)
        elif key in (ord("v"), ord("c")):
            self.view3d = key == ord("c") or not self.view3d
            self.play(self.frame.animate.reorient(*self.view()), run_time=1.2)
        self.refresh()

    def reset(self, message="reset: back to the initial memory"):
        self.playing = False
        self.clear_caption()
        self.jump_to(self.start_ev())
        note = txt(message, 22, GREY_A).move_to(CAPTION_POS, aligned_edge=LEFT).fix_in_frame()
        self.play(FadeIn(note, shift=0.2 * DOWN), run_time=0.3)
        self.play(FadeOut(note), run_time=0.8)

    def jump_to(self, ev):
        self.ev = int(ev)
        self.clear_trails()
        for t in self.tracks:
            t.show(self.ev)
        self.refresh()

    def step_forward(self, single=False):
        # detailed animation, unless playing faster than x16 (then it would only crawl)
        if self.explain and self.mode == "explain" and (single or self.speed <= 16):
            self.explain_step()
            self.clear_caption()
        else:
            self.fast_step(1 if single else max(1, int(self.speed)))

    def fast_step(self, n):
        old = self.ev
        self.ev = min(self.ev + n, self.budget)
        for t in self.tracks:
            a, b = t.hist[t.index(old)]["points"], t.hist[t.index(self.ev)]["points"]
            for i in np.where(np.any(a != b, axis=1))[0]:
                self.add_trail(t, a[i], b[i])
            t.show(self.ev)
        self.refresh()
        self.wait(1 / 30 / min(self.speed, 1))

    def add_trail(self, track, xy0, xy1):
        """A short line from a point's old position to its new one that fades away."""
        trail = track.land.curve(xy0, xy1, track.color, width=1.5, n=20)
        trail.is_trail = True

        def fade(m, dt):
            op = m.get_stroke_opacity() - 1.2 * dt
            if op <= 0:
                m.clear_updaters()
                self.remove(m)
            else:
                m.set_stroke(opacity=op)
        trail.add_updater(fade)
        self.add(trail)

    def clear_trails(self):
        self.remove(*(m for m in self.mobjects if getattr(m, "is_trail", False)))

    # ========================== one improvisation, explained ==========================
    def explain_step(self):
        t, tab, land, hm = self.ex_track, self.table, self.ex_land, self.params[0]
        k = t.index(self.ev)
        if k + 1 >= len(t.hist):
            self.ev = self.budget
            return
        prev, cur = t.hist[k], t.hist[k + 1]
        d, new = cur["detail"], cur["new"]
        rt = 0.7 / self.speed
        n = len(tab.rows)

        self.say("Improvise a new harmony, one note (variable) at a time")
        tab.extra[0].move_to(tab.at(n + 0.4, 0)).fix_in_frame()
        self.play(FadeIn(tab.extra[0]), run_time=rt / 2)
        lines, marks = [], []
        for j, axis in enumerate("xy"):
            src = d["source"][j]
            make_line = land.x_line if j == 0 else land.y_line
            if src is not None:
                raw = prev["points"][src, j]
                rect = SurroundingRectangle(tab.cell(src, 1 + j), color=YELLOW, buff=0.03)
                rect.fix_in_frame()
                line = make_line(raw, YELLOW)
                self.say(f"Memory consideration (p = HMCR = {hm['hmcr']:.2f}): "
                         f"copy {axis} from harmony #{src}", YELLOW, key="Memory consideration")
                tab.put_extra(1 + j, raw)
                self.play(ShowCreation(rect), Flash(t.dots[src].get_center(), color=YELLOW),
                          t.dots[src].animate.scale(1.6), run_time=rt)
                self.play(TransformFromCopy(tab.cell(src, 1 + j), tab.extra[1 + j]),
                          ShowCreation(line), t.dots[src].animate.scale(1 / 1.6), run_time=rt)
                marks.append(rect)
                if d["adjust"][j] != 0:
                    self.say(f"Pitch adjustment (p = PAR = {hm['par']:.2f}): nudge {axis} by "
                             f"{d['adjust'][j]:+.3f}  (at most bw = {hm['bw']:.2f})", ORANGE,
                             key="Pitch adjustment")
                    self.play(Transform(line, make_line(new[j], ORANGE)),
                              ChangeDecimalToValue(tab.extra[1 + j], new[j]), run_time=rt)
            else:
                self.say(f"Random note (p = 1 - HMCR = {1 - hm['hmcr']:.2f}): "
                         f"{axis} chosen at random", TEAL, key="Random note")
                line = make_line(new[j], TEAL)
                tab.put_extra(1 + j, new[j])
                self.play(FadeIn(tab.extra[1 + j], scale=2), ShowCreation(line), run_time=rt)
            lines.append(line)

        # the new harmony is where the two lines cross
        dot = GlowDot(land.lift(new)[0], color=WHITE, radius=0.3).deactivate_depth_test()
        self.say(f"New harmony = where the lines cross.   f = {d['new_score']:.3f}",
                 BLUE_B, key="New harmony")
        tab.put_extra(3, d["new_score"])
        self.play(FadeIn(dot, scale=4), FadeIn(tab.extra[3]), run_time=rt)

        w = d["worst"]
        w_rect = SurroundingRectangle(tab.rows[w], color=RED, buff=0.03).fix_in_frame()
        verdict = "yes → it replaces the worst" if d["accepted"] else "no → discard it"
        self.say(f"Better than the worst harmony #{w} (f = {prev['scores'][w]:.3f})?  {verdict}",
                 GREEN if d["accepted"] else RED, key=verdict)
        self.play(ShowCreation(w_rect), Flash(t.dots[w].get_center(), color=RED), run_time=rt)
        if d["accepted"]:
            self.add_trail(t, prev["points"][w], new)
            self.play(t.dots[w].animate.move_to(dot.get_center()), FadeOut(dot),
                      Transform(tab.extra[1:].copy(), tab.rows[w][1:], remover=True),
                      run_time=rt)
            self.play(Flash(t.dots[w].get_center(), color=YELLOW), run_time=rt)
        else:
            self.play(dot.animate.set_color(GREY).set_opacity(0.3), run_time=rt)
            self.play(FadeOut(dot), run_time=rt / 2)

        self.ev = cur["evals"]
        t.show(self.ev)
        self.refresh()
        self.play(*(FadeOut(m) for m in lines + marks + [w_rect]), FadeOut(tab.extra),
                  run_time=rt)
        tab.extra.set_opacity(1)
