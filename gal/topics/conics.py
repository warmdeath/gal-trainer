"""Extra — conics basics. NOT in Note_GAL26.pdf (the notes stop at §5.6 and announce
quadratic forms and quadrics for the next chapter). Kept short and clearly marked."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import flin, fm, fs, fv, hcat, named
from ..core.gauss import det, inverse
from ..core.matrix import Matrix
from ..exercise import ChoiceAns, MatrixAns, VectorAns, mk
from .base import Gen, Topic
from .rand import nz

CONICS_LESSON = [
    ("Non ancora nelle dispense", """\
Note_GAL26.pdf termina con il §5.6 e annuncia forme quadratiche e quadriche per il capitolo
successivo. Questo breve argomento extra ti prepara con il caso piano, usando solo strumenti che
hai già (matrici simmetriche, determinanti, autovalori). Se la notazione è diversa, segui le
dispense ufficiali quando saranno pubblicate."""),
    ("Intuizione", """\
Una conica (conic) è l'insieme dei punti di R² che soddisfano un'equazione di grado 2
   a x² + 2b xy + c y² + 2d x + 2e y + f = 0.
La parte quadratica decide la forma: come una scodella (ellisse), una sella (iperbole), o una
valle piatta in una direzione (parabola)."""),
    ("Matrici e invarianti", """\
Scrivila come (x y 1) Ã (x y 1)^T con la matrice simmetrica 3×3
   Ã = ( a b d ; b c e ; d e f )   e la sua parte quadratica   A = ( a b ; b c ).
• det Ã ≠ 0: conica non degenere.  Allora: det A > 0 ellisse (reale se tr(A)·det Ã < 0,
  altrimenti immaginaria — nessun punto reale), det A < 0 iperbole, det A = 0 parabola.
• det Ã = 0: degenere (coppie di rette, una retta doppia, un punto...).
• Centro di un'ellisse/iperbole: risolvi A·(x0, y0)^T = -(d, e)^T.
• Diagonalizzare A con una matrice ortogonale (teorema spettrale) ruota gli assi in modo che il
  termine in xy sparisca; traslando nel centro spariscono i termini lineari (forma canonica)."""),
]

TYPES = ["ellisse reale", "ellisse immaginaria (nessun punto reale)", "iperbole", "parabola", "degenere"]


def classify(M: Matrix) -> str:
    A = M.submatrix([0, 1], [0, 1])
    D3, D2 = det(M), det(A)
    if D3 == 0:
        return "degenere"
    if D2 > 0:
        return "ellisse reale" if A.trace() * D3 < 0 else "ellisse immaginaria (nessun punto reale)"
    return "iperbole" if D2 < 0 else "parabola"


def _conic_text(M: Matrix) -> str:
    a, b, c, d, e, f = M[0, 0], M[0, 1], M[1, 1], M[0, 2], M[1, 2], M[2, 2]
    s = flin([a, 2 * b, c, 2 * d, 2 * e], ["x²", "xy", "y²", "x", "y"], zero="")
    if f:
        s = (s + (" - " if f < 0 else " + ") + fs(abs(f))) if s else fs(f)
    return f"{s} = 0"


def _random_conic(rng, kind=None):
    for _ in range(1000):
        b = rng.choice([0, 0, 1, -1])
        a, c = rng.randint(-3, 3), rng.randint(-3, 3)
        if kind == "parabola":
            c = Fraction(b * b, a) if a else c
            if a == 0 and b == 0:
                continue
        d, e = rng.randint(-3, 3), rng.randint(-3, 3)
        f = rng.randint(-6, 6)
        M = Matrix([[a, b, d], [b, c, e], [d, e, f]])
        if any(x.denominator != 1 for r in M.rows for x in r) or (a == 0 and b == 0 and c == 0):
            continue
        if kind is None or classify(M) == kind:
            return M
    return M


def ex_classify(rng, data=None):
    M = data or _random_conic(rng, rng.choice(["ellisse reale", "iperbole", "iperbole", "parabola", None]))
    kind = classify(M)
    A = M.submatrix([0, 1], [0, 1])
    ans = ChoiceAns(TYPES, TYPES.index(kind))
    prompt = f"Classifica la conica  {_conic_text(M)}\n" + ans.render()
    steps = [hcat("Ã = ", fm(M), "   A = ", fm(A)),
             f"det Ã = {fs(det(M))},  det A = {fs(det(A))},  tr A = {fs(A.trace())}",
             f"⇒ {kind}."]
    return mk("conics", "classify", prompt,
              [("matrice Ã", MatrixAns(M, mistakes=[(Matrix([[M[0, 0], 2 * M[0, 1], 2 * M[0, 2]], [2 * M[0, 1], M[1, 1], 2 * M[1, 2]],
                                                            [2 * M[0, 2], 2 * M[1, 2], M[2, 2]]]),
                                                    "Gli elementi fuori dalla diagonale sono la METÀ dei coefficienti di xy, x, y.")])),
               ("tipo", ans)], steps, M=M)


def ex_centre(rng, data=None):
    while True:
        M = data or _random_conic(rng, rng.choice(["ellisse reale", "iperbole"]))
        A = M.submatrix([0, 1], [0, 1])
        c = inverse(A).apply([-M[0, 2], -M[1, 2]])
        if data or all(x.denominator <= 3 for x in c):
            break
    prompt = f"Trova il centro della conica  {_conic_text(M)}."
    steps = [hcat("A = ", fm(A)), f"Risolvi A·(x0, y0) = -(d, e) = {fv([-M[0, 2], -M[1, 2]])}:  centro {fv(c)}"]
    return mk("conics", "centre", prompt, VectorAns(c), steps, M=M)


CONICS = Topic(
    "conics", "extra", "Conics (basics) — not yet in the notes", "Coniche (cenni) — extra",
    "Extra", ["diagonalization", "scalar_products"], CONICS_LESSON,
    [lambda: ex_classify(None, Matrix([[1, 0, 0], [0, 4, 0], [0, 0, -4]]))],
    [Gen("classify", "classifica una conica", ex_classify, weight=2),
     Gen("centre", "centro di una conica", ex_centre)],
    extra=True,
)

TOPICS = [CONICS]
