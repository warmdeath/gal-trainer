"""Capitolo 0 — Introduzione: vettori geometrici, rette e piani."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import fparam, fs, fv
from ..core.geom import cartesian_from_param
from ..core.matrix import vadd, vscale, vsub
from ..exercise import AffineAns, EquationsAns, VectorAns, mk
from .base import Gen, Topic
from .rand import ivec, nz

# ------------------------------------------------------------------ vectors
VECTORS_LESSON = [
    ("Intuizione", """\
Un vettore è uno *spostamento*. Il vettore applicato (applied vector) AB va dal punto A
al punto B. Se dimentichiamo da dove parte e teniamo solo lo spostamento, otteniamo un
vettore libero (free vector) v = [AB], determinato da direzione (direction),
verso (orientation) e modulo (length). Il vettore nullo (zero vector) 0 = [AA] ha
modulo 0 e nessuna direzione."""),
    ("Operazioni", """\
• Prodotto per uno scalare (scalar multiple) c·v: stessa direzione, modulo |c|·|v|,
  stesso verso se c > 0, verso opposto se c < 0; 0·v = 0 e (-1)·v = -v.
• Somma (sum) v + w: regola del parallelogramma (parallelogram rule) — applica w nella
  punta di v; oppure la diagonale del parallelogramma di lati v e w.
Proprietà: la somma è associativa e commutativa, ha elemento neutro 0 e gli opposti;
(cd)·v = c·(d·v), 1·v = v, (c+d)·v = c·v + d·v, c·(v+w) = c·v + c·w.
(Queste otto regole diventeranno gli assiomi SV1–SV8 di spazio vettoriale nel Capitolo 2.)"""),
    ("Coordinate", """\
Fissiamo un sistema di riferimento cartesiano (Cartesian reference system) (O, i, j, k).
Un punto P, il vettore applicato OP e il vettore libero [OP] si identificano con le
coordinate (x_P, y_P, z_P): v = x_P·i + y_P·j + z_P·k.
In coordinate le operazioni si fanno componente per componente:
   v = 2i + 3j - 2k, w = 3i - 3j + 3k  ⇒  v + w = 5i + 0j + k,  2v = 4i + 6j - 4k."""),
]


def ex_vec_combo(rng: random.Random, data=None):
    v, w, a, b = data or (ivec(rng, 3), ivec(rng, 3), nz(rng, -3, 3), nz(rng, -3, 3))
    res = vadd(vscale(a, v), vscale(b, w))
    prompt = (f"Siano v = {fv(v)} e w = {fv(w)} (coordinate rispetto a i, j, k).\n"
              f"Calcola {fs(a)}·v {'+' if b > 0 else '-'} {fs(abs(b))}·w.")
    sol = [f"{fs(a)}·v = {fv(vscale(a, v))}",
           f"{fs(b)}·w = {fv(vscale(b, w))}",
           f"somma, componente per componente: {fv(res)}"]
    mistakes = [(vadd(v, w), "Hai sommato v e w senza moltiplicarli per gli scalari."),
                (vadd(vscale(a, v), vscale(-b, w)), "Il segno del secondo scalare è sbagliato.")]
    return mk("vectors", "combo", prompt, VectorAns(res, mistakes=mistakes), sol, v=v, w=w, a=a, b=b)


def ex_vec_AB(rng, data=None):
    A, B = data or (ivec(rng, 3, nonzero=False), ivec(rng, 3, nonzero=False))
    if A == B:
        B = vadd(B, [1, 0, 0])
    res = vsub(B, A)
    prompt = f"A = {fv(A)}, B = {fv(B)}. Scrivi le coordinate del vettore libero [AB]."
    sol = ["[AB] è lo spostamento da A a B: coordinate B - A.", f"B - A = {fv(res)}"]
    return mk("vectors", "AB", prompt,
              VectorAns(res, mistakes=[(vsub(A, B), "Hai calcolato A - B = [BA]: stessa direzione e modulo, verso opposto.")]),
              sol, A=A, B=B)


VECTORS = Topic(
    "vectors", "§0.1", "Geometric vectors in the plane and in space",
    "Vettori geometrici nel piano e nello spazio", "0 Introduzione", [],
    VECTORS_LESSON,
    [lambda: ex_vec_combo(None, ([2, 3, -2], [3, -3, 3], 1, 1))],
    [Gen("combo", "combinazione lineare a·v + b·w", ex_vec_combo),
     Gen("AB", "vettore libero [AB] da due punti", ex_vec_AB)],
)

# ------------------------------------------------------------------ lines and planes
LINES_LESSON = [
    ("Intuizione", """\
Una retta è "un punto più tutti i multipli di una direzione"; un piano è "un punto più tutte
le combinazioni di due direzioni diverse". Facendo variare un parametro t ∈ R percorriamo la retta."""),
    ("Equazioni parametriche (parametric equations)", """\
Retta per P = (x_P, y_P, z_P) con direzione v = (v_x, v_y, v_z) ≠ 0:
   x = x_P + t v_x,   y = y_P + t v_y,   z = z_P + t v_z      (t ∈ R)
Per due punti distinti A, B: usa la direzione [AB] = B - A.
Piano per P con direzioni v, w (nessuna multipla dell'altra):
   (x, y, z) = P + t·v + s·w   (t, s ∈ R)
Per tre punti non collineari (non-collinear) A, B, C: direzioni B - A e C - A.
Attenzione! Le equazioni parametriche NON sono uniche (qualsiasi punto, qualsiasi direzione non nulla)."""),
    ("Equazioni cartesiane (Cartesian equations)", """\
Elimina i parametri ("esplicitare il parametro e sostituire"):
   x = 1 + 2t, y = 2 - 5t, z = 1 + t   →  t = z - 1  →  x - 2z = -1,  y + 5z = 7.
• una retta in R² è ax + by = c;  una retta in R³ richiede DUE equazioni
     a1 x + b1 y + c1 z = d1,  a2 x + b2 y + c2 z = d2;
• un piano in R³ è UNA equazione lineare (linear equation)  ax + by + cz = d.
Nemmeno le equazioni cartesiane sono uniche. In questo trainer puoi scrivere le equazioni in
qualsiasi forma equivalente: vengono confrontate con il vero insieme dei punti."""),
]


def ex_line_two_points(rng, data=None):
    A, B = data or (ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -3, 3, nonzero=False))
    if A == B:
        B = vadd(B, [1, 1, 0])
    d = vsub(B, A)
    prompt = (f"Scrivi equazioni parametriche della retta r ⊂ R³ per A = {fv(A)} e B = {fv(B)}.\n"
              f"Rispondi nella forma (punto) + t(direzione).")
    sol = [f"Direzione [AB] = B - A = {fv(d)}", f"r: {fparam(A, [d])}   (t ∈ R)",
           "Qualsiasi punto di r e qualsiasi multiplo non nullo della direzione danno una risposta ugualmente corretta."]
    return mk("lines_planes", "line2pts", prompt, AffineAns(A, [d], 3, "r"), sol, A=A, B=B)


def _coord(name, p, v, par="t"):
    out = f"{name} = "
    if p or not v:
        out += fs(p)
    if v:
        a = abs(v)
        coef = "" if a == 1 else fs(a)
        if p:
            out += (" - " if v < 0 else " + ") + coef + par
        else:
            out += ("-" if v < 0 else "") + coef + par
    return out


def ex_line_cartesian(rng, data=None):
    P, v = data or (ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -3, 3))
    eqs, steps = cartesian_from_param(P, [v], ["x", "y", "z"])
    prompt = (f"La retta r ha equazioni parametriche {fparam(P, [v])} (t ∈ R), cioè\n"
              "   " + ",  ".join(_coord(nm, P[i], v[i]) for i, nm in enumerate("xyz")) + ".\n"
              f"Trova equazioni cartesiane di r (due equazioni, separate da ';').")
    return mk("lines_planes", "line_cart", prompt,
              EquationsAns(P, [v], ["x", "y", "z"], eqs), steps + [
                  "Risposta equivalente: esplicita t da un'equazione e sostituisci nelle altre."],
              P=P, v=v)


def _three_points(rng):
    while True:
        A, B, C = (ivec(rng, 3, -3, 3, nonzero=False) for _ in range(3))
        u, w = vsub(B, A), vsub(C, A)
        from ..core.gauss import span_rank
        if span_rank([u, w]) == 2:
            return A, B, C


def ex_plane_three_points(rng, data=None):
    A, B, C = data or _three_points(rng)
    u, w = vsub(B, A), vsub(C, A)
    eqs, steps = cartesian_from_param(A, [u, w], ["x", "y", "z"])
    prompt = (f"Trova un'equazione cartesiana del piano π passante per\n"
              f"   P = {fv(A)},  Q = {fv(B)},  R = {fv(C)}.")
    sol = [f"Direzioni: Q - P = {fv(u)},  R - P = {fv(w)}  (indipendenti: i punti non sono allineati).",
           f"Forma parametrica: π = {fparam(A, [u, w])}"] + steps
    return mk("lines_planes", "plane3pts", prompt, EquationsAns(A, [u, w], ["x", "y", "z"], eqs),
              sol, A=A, B=B, C=C)


LINES_PLANES = Topic(
    "lines_planes", "§0.2", "Lines and planes (first look)", "Rette e piani", "0 Introduzione",
    ["vectors"], LINES_LESSON,
    [lambda: ex_line_cartesian(None, ([1, 2, 1], [2, -5, 1])),
     lambda: ex_plane_three_points(None, ([1, 1, 0], [1, -2, 1], [2, -1, 3]))],
    [Gen("line2pts", "retta per due punti", ex_line_two_points),
     Gen("line_cart", "retta: da parametriche a cartesiane", ex_line_cartesian),
     Gen("plane3pts", "piano per tre punti", ex_plane_three_points, exam=True)],
)

TOPICS = [VECTORS, LINES_PLANES]
