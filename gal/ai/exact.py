"""The hand-made ReLU network of the AI lesson, evaluated EXACTLY with Matrix (no UI imports,
so the browser version can use it too)."""
from __future__ import annotations

from fractions import Fraction

from ..core.matrix import Matrix


def exact_xor_network():
    W1 = Matrix([[1, 1], [1, 1]])
    b1 = [Fraction(0), Fraction(-1)]
    w2 = Matrix([[1, -2]])
    out = []
    for x in ([0, 0], [1, 0], [0, 1], [1, 1]):
        z = [a + b for a, b in zip(W1.apply(x), b1)]
        h = [max(v, Fraction(0)) for v in z]
        y = w2.apply(h)[0]
        out.append((x, z, h, y))
    return out
