"""Visual demo: two Harmony Search settings on the 2-D Rastrigin function.

"Classic" HS (random notes + pitch adjustment) vs a "stuck" HS (small memory, never plays a
random note, tiny pitch steps): the second one converges fast -- to a local minimum.

    python demo.py              animated window
    python demo.py --static     no animation, just saves result.png
    python demo.py --benchmark  also compares both settings on 10-D over 20 seeds

Both runs get the same budget of function evaluations, so the comparison is fair.
"""
import argparse
from bisect import bisect_right

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

from rastrigin import rastrigin, LOW, HIGH
from harmony_search import harmony_search

SETTINGS = {
    "HS classic": dict(hms=20, hmcr=0.9, par=0.3, bw=0.2),
    "HS stuck": dict(hms=5, hmcr=1.0, par=0.3, bw=0.02),
}
COLORS = {"HS classic": "tab:orange", "HS stuck": "tab:blue"}


def state_at(history, evals):
    """Latest snapshot recorded with at most `evals` evaluations."""
    i = bisect_right([h["evals"] for h in history], evals) - 1
    return history[max(i, 0)]


def draw_landscape(ax, title):
    g = np.linspace(LOW, HIGH, 300)
    X, Y = np.meshgrid(g, g)
    Z = rastrigin(np.stack([X, Y], axis=-1))
    ax.contourf(X, Y, Z, levels=30, cmap="viridis_r", alpha=0.85)
    ax.plot(0, 0, "x", color="red", ms=10, mew=2, label="true minimum (0,0)")
    ax.set_title(title)
    ax.set_xlim(LOW, HIGH); ax.set_ylim(LOW, HIGH); ax.set_aspect("equal")


def run_2d(max_evals, seed):
    args = dict(f=rastrigin, dim=2, low=LOW, high=HIGH, max_evals=max_evals, seed=seed)
    return {name: harmony_search(**args, **params) for name, params in SETTINGS.items()}


def make_figure(results, max_evals, static):
    fig = plt.figure(figsize=(11, 8))
    gs = fig.add_gridspec(2, 2, height_ratios=[3, 2])
    axes = {}
    pts, new_pts, texts = {}, {}, {}

    for col, name in enumerate(results):
        ax = fig.add_subplot(gs[0, col])
        draw_landscape(ax, name)
        pts[name], = ax.plot([], [], "o", color="white", mec="black", ms=6, label="population / memory")
        new_pts[name], = ax.plot([], [], "D", color="yellow", mec="black", ms=7, label="newest candidate")
        axes[name] = ax
        texts[name] = ax.text(0.02, 0.97, "", transform=ax.transAxes, va="top",
                              bbox=dict(fc="white", alpha=0.8))
    axes["HS classic"].legend(loc="lower left", fontsize=8)

    # convergence plot: best value found vs. number of function evaluations
    axc = fig.add_subplot(gs[1, :])
    axc.set_yscale("log"); axc.set_xlim(0, max_evals); axc.set_ylim(1e-6, 1e2)
    axc.set_xlabel("function evaluations"); axc.set_ylabel("best f(x) so far (log)")
    axc.set_title("Convergence: lower is better"); axc.grid(alpha=0.3)
    lines = {n: axc.plot([], [], color=COLORS[n], lw=2, label=n)[0] for n in results}
    axc.legend()
    fig.tight_layout()

    def update(evals):
        for name, (_, _, hist) in results.items():
            s = state_at(hist, evals)
            pts[name].set_data(s["points"][:, 0], s["points"][:, 1])
            if s["new"] is not None:
                new_pts[name].set_data([s["new"][0]], [s["new"][1]])
            texts[name].set_text(f"evals: {s['evals']}\nbest f: {s['best']:.4f}")
            done = [h for h in hist if h["evals"] <= evals]
            lines[name].set_data([h["evals"] for h in done],
                                 [max(h["best"], 1e-6) for h in done])
        return []

    if static:
        update(max_evals)
        return fig, None
    frames = list(range(0, max_evals + 1, max(1, max_evals // 100)))
    anim = FuncAnimation(fig, update, frames=frames, interval=80, repeat=False, blit=False)
    return fig, anim


def benchmark(dim=10, runs=20, max_evals=20000):
    print(f"\nBenchmark: {dim}-D Rastrigin, {runs} runs, {max_evals} evaluations each")
    print(f"{'setting':<24}{'mean best':>12}{'median':>12}{'worst':>12}")
    for name, params in SETTINGS.items():
        best = [harmony_search(rastrigin, dim, LOW, HIGH, max_evals=max_evals, seed=s, **params)[1]
                for s in range(runs)]
        print(f"{name:<24}{np.mean(best):>12.4f}{np.median(best):>12.4f}{np.max(best):>12.4f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--evals", type=int, default=2000, help="evaluation budget per run")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--static", action="store_true", help="skip animation, save result.png")
    p.add_argument("--benchmark", action="store_true", help="also run a 10-D comparison")
    a = p.parse_args()

    results = run_2d(a.evals, a.seed)
    for name, (x, fx, _) in results.items():
        print(f"{name:<24} best x = {np.round(x, 4)}  f(x) = {fx:.6f}")

    fig, anim = make_figure(results, a.evals, a.static)
    if a.static:
        fig.savefig("result.png", dpi=120)
        print("saved result.png")
    if a.benchmark:
        benchmark()
    if not a.static:
        plt.show()
