"""Rastrigin function: the test problem both algorithms will try to minimise.

    f(x) = 10*n + sum( x_i^2 - 10*cos(2*pi*x_i) )

It is a "bumpy bowl": one global minimum f(0,...,0) = 0, surrounded by a
grid of local minima that trap simple optimisers.
"""
import numpy as np

LOW, HIGH = -5.12, 5.12  # usual search domain


def rastrigin(x):
    """Works for one point (shape [n]) or many points (shape [m, n])."""
    x = np.asarray(x, dtype=float)
    return 10 * x.shape[-1] + np.sum(x**2 - 10 * np.cos(2 * np.pi * x), axis=-1)
