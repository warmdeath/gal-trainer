"""Capitolo 5 — Spazi euclidei e forme quadratiche."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import flin, fm, fparam, fs, fv, fvs, hcat, indent, named, named_many
from ..core.gauss import det, inverse, kernel_basis, rank, span_rank
from ..core.geom import (cartesian_from_param, cross, gram_inner, gram_schmidt, norm,
                         orth_complement, projection, projection_matrix, ratio)
from ..core.matrix import Matrix, clear_denominators, dot, vadd, vec, vscale, vsub
from ..core.surd import Surd
from ..exercise import (ChoiceAns, MatrixAns, RealAns, RealVectorAns, ScalarAns,
                        ScaledVectorsAns, SpanAns, VectorAns, YesNoAns, mk)
from .base import Gen, Topic
from .rand import imat, ivec, nz, unimodular

XY = ["x", "y"]
XYZ = ["x", "y", "z"]


# ================================================================== bilinear forms
BIL_LESSON = [
    ("Intuizione", """\
Una forma bilineare prende due vettori e restituisce un numero, in modo lineare in ciascun posto —
come il prodotto scalare standard, ma con dei "pesi". Fissata una base è semplicemente una matrice:
f(v,w) = (v)^T A (w)."""),
    ("Definizioni (§5.1)", """\
• Forma bilineare (bilinear form) f: V × V → K, lineare in ciascun argomento (B1–B4). Bil(V) è uno
  spazio vettoriale. f(0, w) = f(v, 0) = 0.  Ogni A ∈ M_K(n) dà f(v,w) = v^T A w su K^n.
• Matrice di Gram (Gram matrix) rispetto a B = {b1..bn}: M_B(f) = (f(bi, bj))_{i,j};  f(v,w) = (v)_B^T M_B(f) (w)_B.
  Cambio di base: M_C(f) = P^T M_B(f) P con P = M^C_B(id). A e P^T A P sono congruenti (congruent).
• f è simmetrica (symmetric) se f(v,w) = f(w,v) ∀v,w ⇔ la sua matrice di Gram è simmetrica (in ogni base).
Leggere una forma dalla sua formula su R²: f((x1,y1),(x2,y2)) = a x1x2 + b x1y2 + c y1x2 + d y1y2
ha matrice di Gram (a b; c d): il coefficiente di x_i y_j va nella riga i, colonna j."""),
]


def _bil_formula(A: Matrix) -> str:
    n = A.n
    first = ["x1", "y1", "z1"][:n]
    second = ["x2", "y2", "z2"][:n]
    terms, names = [], []
    for i in range(n):
        for j in range(n):
            terms.append(A[i, j])
            names.append(f"{first[i]}{second[j]}")
    return flin(terms, names)


def ex_gram(rng, data=None):
    A = data or imat(rng, *(2 * [rng.choice([2, 2, 3])]), -3, 3)
    n = A.n
    v1 = "(x1, y1)" if n == 2 else "(x1, y1, z1)"
    v2 = "(x2, y2)" if n == 2 else "(x2, y2, z2)"
    prompt = (f"f: R^{n} × R^{n} → R,  f({v1}, {v2}) = {_bil_formula(A)}.\n"
              "Scrivi la matrice di Gram di f rispetto alla base canonica, e di' se f è simmetrica.")
    steps = ["a_ij = f(e_i, e_j) = coefficiente di (i-esima coordinata di v)·(j-esima coordinata di w):", fm(A),
             "Simmetrica ⇔ A = A^T: " + ("sì." if A.is_symmetric() else "no.")]
    return mk("bilinear", "gram", prompt,
              [("matrice di Gram", MatrixAns(A, mistakes=[(A.T, "Trasposta: riga i = coordinata del primo vettore, colonna j = del secondo.")])),
               ("simmetrica?", YesNoAns(A.is_symmetric(), steps[-1]))], steps, A=A)


def ex_eval_form(rng, data=None):
    n = rng.choice([2, 3])
    A = imat(rng, n, n, -3, 3)
    v, w = ivec(rng, n, -3, 3), ivec(rng, n, -3, 3)
    val = dot(v, A.apply(w))
    prompt = named("A", A) + f"\n\nf(v, w) = v^T A w. Calcola f(v, w) per v = {fv(v)}, w = {fv(w)}."
    steps = [f"A w = {fv(A.apply(w))}", f"v^T (A w) = {fs(val)}"]
    wrong = dot(w, A.apply(v))
    return mk("bilinear", "eval", prompt,
              ScalarAns(val, mistakes=[(wrong, "Hai calcolato f(w, v) = w^T A v; A non è simmetrica, quindi l'ordine conta.")] if wrong != val else []),
              steps, A=A, v=v, w=w)


def ex_congruent(rng, data=None):
    S = data or _sym(rng, 2)
    P = unimodular(rng, 2, bound=2)
    B = [list(c) for c in P.cols()]
    R = P.T * S * P
    prompt = (named("A", S) + f"\n\nA è la matrice di Gram di una forma bilineare simmetrica f rispetto alla base canonica di R².\n"
              f"Calcola la matrice di Gram di f rispetto a B = {{{fv(B[0])}, {fv(B[1])}}}.")
    steps = [hcat("P = M^B_E(id) = ", fm(P)), "M_B(f) = P^T A P (elementi f(bi, bj)):", fm(R)]
    return mk("bilinear", "congruent", prompt,
              MatrixAns(R, mistakes=[(inverse(P) * S * P, "Per le forme bilineari è P^T A P (congruenza), non P^-1 A P (similitudine).")]),
              steps, S=S, P=P)


def _sym(rng, n, lo=-3, hi=3) -> Matrix:
    rows = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            rows[i][j] = rows[j][i] = rng.randint(lo, hi)
    return Matrix(rows)


BILINEAR = Topic(
    "bilinear", "§5.1", "Bilinear forms and Gram matrices", "Forme bilineari, matrice di Gram",
    "5 Spazi euclidei", ["rep_matrix"], BIL_LESSON,
    [lambda: ex_gram(None, Matrix([[1, -1], [0, 1]]))],
    [Gen("gram", "matrice di Gram da una formula", ex_gram, weight=2),
     Gen("eval", "valuta v^T A w", ex_eval_form),
     Gen("congruent", "cambio di base P^T A P", ex_congruent)],
)

# ================================================================== scalar products
SP_LESSON = [
    ("Intuizione", """\
Un prodotto scalare è una forma bilineare simmetrica che è positiva su ogni vettore non nullo:
esattamente ciò che serve per definire lunghezze e angoli. Quello standard è il prodotto puntino."""),
    ("Definizioni (§5.2)", """\
D'ora in poi K = R.
• Prodotto scalare (scalar product, inner product) ⟨·,·⟩: forma bilineare simmetrica, definita positiva
  (positive definite): ⟨v,v⟩ ≥ 0 e ⟨v,v⟩ = 0 ⇔ v = 0. (V, ⟨·,·⟩) è uno spazio euclideo (Euclidean space).
  Prodotto standard su R^n: ⟨v,w⟩ = v1w1 + ... + vnwn (matrice di Gram I_n). Altri: ⟨A,B⟩ = tr(A^T B) su M_R(m,n).
• Norma (norm) ||v|| = √⟨v,v⟩; versore (unit vector) se ||v|| = 1; v/||v|| è un versore.
  ||λv|| = |λ|·||v||;  polarizzazione ⟨v,w⟩ = (||v+w||² - ||v||² - ||w||²)/2.
• Cauchy-Schwarz |⟨v,w⟩| ≤ ||v||·||w|| (uguaglianza ⇔ dipendenti); triangolare ||v+w|| ≤ ||v|| + ||w||.
• Distanza (distance) d(v,w) = ||v - w||.  Angolo (angle) θ ∈ [0,π] con cos θ = ⟨v,w⟩/(||v||·||w||).
• Carnot: ||v+w||² = ||v||² + ||w||² + 2||v||·||w|| cos θ; Pitagora se ⟨v,w⟩ = 0."""),
    ("Una matrice simmetrica è un prodotto scalare? Completa i quadrati", """\
Esempio delle dispense: (1 1 0; 1 2 0; 0 0 3) dà v1² + 2v1v2 + 2v2² + 3v3² = (v1+v2)² + v2² + 3v3²,
una somma di quadrati con coefficienti positivi che si annulla solo in 0 ⇒ definita positiva.
Se qualche coefficiente è ≤ 0 (o un elemento diagonale a_ii ≤ 0: f(e_i,e_i) = a_ii) NON lo è."""),
]


def complete_squares(S: Matrix):
    """Symmetric elimination without swaps: f(v,v) = Σ d_k (v_k + ...)². Returns (d list, steps).
    Stops at the first d_k ≤ 0 (then f is not positive definite)."""
    n = S.n
    A = S.tolist()
    names = ["v1", "v2", "v3", "v4"][:n]
    ds, steps = [], []
    for k in range(n):
        d = A[k][k]
        ds.append(d)
        if d <= 0:
            steps.append(f"Dopo aver completato i primi {k} quadrati il coefficiente di {names[k]}² è {fs(d)} ≤ 0.")
            return ds, steps
        lin = [Fraction(0)] * k + [Fraction(1)] + [A[k][j] / d for j in range(k + 1, n)]
        steps.append(f"{fs(d)}·({flin(lin, names)})²")
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                A[i][j] -= A[i][k] * A[k][j] / d
    return ds, steps


def ex_pos_def(rng, data=None):
    if data:
        S = data
    elif rng.random() < 0.5:
        n = rng.choice([2, 3])
        while True:
            L = unimodular(rng, n, steps=n, bound=2)
            S = L.T * Matrix.diag([rng.randint(1, 3) for _ in range(n)]) * L
            if all(abs(x) <= 6 for r in S.rows for x in r):
                break
    else:
        S = _sym(rng, rng.choice([2, 3]), -3, 3)
    ds, sq = complete_squares(S)
    ok = len(ds) == S.n and all(d > 0 for d in ds)
    q = _quadratic_text(S)
    prompt = named("S", S) + "\n\n⟨v, w⟩ = v^T S w è un prodotto scalare su R^" + f"{S.n} (cioè S è definita positiva)?"
    steps = [f"f(v,v) = {q}"]
    if ok:
        steps.append("= " + " + ".join(sq) + "  — tutti i coefficienti > 0 ⇒ definita positiva: un prodotto scalare.")
    else:
        steps += sq + ["⇒ NON definita positiva (qualche v non nullo ha f(v,v) ≤ 0): non è un prodotto scalare."]
    return mk("scalar_products", "posdef", prompt, YesNoAns(ok, steps[-1]), steps, S=S)


def _quadratic_text(S: Matrix) -> str:
    n = S.n
    names = ["v1", "v2", "v3", "v4"][:n]
    coeffs, mons = [], []
    for i in range(n):
        for j in range(i, n):
            coeffs.append(S[i, j] if i == j else 2 * S[i, j])
            mons.append(f"{names[i]}²" if i == j else f"{names[i]}{names[j]}")
    return flin(coeffs, mons)


def _maybe_gram(rng):
    if rng.random() < 0.6:
        return None
    L = unimodular(rng, 2, bound=2)
    return L.T * Matrix.diag([1, rng.randint(1, 2)]) * L


def ex_norm(rng, data=None):
    if data:
        S, v = None, data
    else:
        S = _maybe_gram(rng)
        v = ivec(rng, 2 if S is not None else rng.choice([2, 3, 4]), -4, 4)
    n = len(v)
    ip = gram_inner(S)
    nv = ip(v, v)
    val = Surd.sqrt(nv)
    where = "con il prodotto scalare standard" if S is None else "con ⟨v,w⟩ = v^T S w,\n" + named("S", S)
    prompt = f"In R^{n} {where}\ncalcola ||v|| per v = {fv(v)}."
    steps = [f"||v||² = ⟨v,v⟩ = {fs(nv)}" + ("" if S is not None else " = " + " + ".join(f"({fs(x)})²" for x in v)),
             f"||v|| = √{fs(nv)} = {val.pretty()}"]
    mistakes = [(Surd(nv), "Questo è ||v||²; estrai la radice quadrata.")]
    if S is not None:
        mistakes.append((Surd.sqrt(dot(v, v)), "Hai usato il prodotto standard; questo spazio ha matrice di Gram S."))
    return mk("scalar_products", "norm", prompt, RealAns(val, mistakes=mistakes), steps, v=v, S=S)


def ex_distance(rng, data=None):
    n = rng.choice([2, 3, 4])
    v, w = ivec(rng, n, -4, 4), ivec(rng, n, -4, 4)
    d = vsub(v, w)
    val = Surd.sqrt(dot(d, d))
    prompt = f"In R^{n} (prodotto scalare standard) calcola d(v, w) per v = {fv(v)}, w = {fv(w)}."
    steps = [f"v - w = {fv(d)}", f"d(v,w) = ||v - w|| = √{fs(dot(d, d))} = {val.pretty()}"]
    return mk("scalar_products", "distance", prompt, RealAns(val), steps, v=v, w=w)


def ex_angle(rng, data=None):
    if data:
        v, w = data
    else:
        n = 3
        while True:
            v, w = ivec(rng, n, -3, 3), ivec(rng, n, -3, 3)
            if rank(Matrix([v, w])) == 2 or rng.random() < 0.1:
                break
    n = len(v)
    c = Surd(dot(v, w)) / (norm(v) * norm(w))
    prompt = f"In R^{n} (prodotto standard) calcola cos θ, dove θ = angolo fra v = {fv(v)} e w = {fv(w)}."
    steps = [f"⟨v,w⟩ = {fs(dot(v, w))},  ||v|| = {norm(v).pretty()},  ||w|| = {norm(w).pretty()}",
             f"cos θ = ⟨v,w⟩ / (||v||·||w||) = {c.pretty()}"]
    return mk("scalar_products", "angle", prompt, RealAns(c), steps, v=v, w=w)


SCALAR_PRODUCTS = Topic(
    "scalar_products", "§5.2", "Scalar products, norm, distance, angle",
    "Prodotti scalari, norma, distanza, angolo", "5 Spazi euclidei", ["bilinear"], SP_LESSON,
    [lambda: ex_angle(None, ([1, 2, 3], [0, 1, -1])),
     lambda: ex_pos_def(None, Matrix([[1, 1, 0], [1, 2, 0], [0, 0, 3]]))],
    [Gen("posdef", "è un prodotto scalare?", ex_pos_def, exam=True),
     Gen("norm", "norma di un vettore", ex_norm, weight=2),
     Gen("distance", "distanza di due vettori", ex_distance),
     Gen("angle", "coseno dell'angolo", ex_angle)],
)

# ================================================================== orthogonality, Fourier
ORTH_LESSON = [
    ("Intuizione", """\
Ortogonale = "ad angolo retto": ⟨v,w⟩ = 0. Con una base ortogonale le coordinate sono gratis —
nessun sistema da risolvere, solo un prodotto scalare per ogni coordinata."""),
    ("Definizioni (§5.3, §5.3.1)", """\
• v ⊥ w se ⟨v,w⟩ = 0. 0 è ortogonale a tutto ed è l'unico vettore ortogonale a se stesso.
  U, W sono sottospazi ortogonali se ⟨u,w⟩ = 0 ∀u, w; sottospazi affini sono ortogonali se lo sono le
  loro giaciture. In R³ il vettore (α,β,γ) è normale al piano αx + βy + γz = δ.
• Base ortogonale (orthogonal basis): ⟨bi,bj⟩ = 0 per i ≠ j; base ortonormale (orthonormal): inoltre ||bi|| = 1.
  Vettori non nulli a due a due ortogonali sono linearmente indipendenti.
• Teorema 5.18 (coefficienti di Fourier): se {b1..bp} è una base ortogonale di W, ogni v ∈ W è
     v = (⟨v,b1⟩/||b1||²) b1 + ... + (⟨v,bp⟩/||bp||²) bp;   ortonormale: v = Σ⟨v,bj⟩ bj.
  Con una base ortonormale la matrice di Gram è I_n: ⟨v,w⟩ = (v)_B · (w)_B."""),
]


def _orth_basis(rng, n):
    """Orthogonal integer basis of R^n (Gram-Schmidt of a unimodular basis, denominators cleared)."""
    while True:
        cs, _ = gram_schmidt([list(c) for c in unimodular(rng, n, steps=n, bound=2).cols()])
        cs = [clear_denominators(c) for c in cs]
        if all(abs(x) <= 5 for c in cs for x in c):
            return cs


def ex_fourier(rng, data=None):
    if data:
        B, v = data
    else:
        n = rng.choice([2, 3])
        B = _orth_basis(rng, n)
        v = ivec(rng, n, -4, 4)
    coeffs = [Fraction(dot(v, b)) / dot(b, b) for b in B]
    prompt = ("B = {" + ", ".join(fv(b) for b in B) + "} è una base ortogonale di R^" + f"{len(v)}"
              f" (prodotto standard).\nTrova le coordinate (v)_B di v = {fv(v)} con i coefficienti di Fourier.")
    steps = [f"λ{j + 1} = ⟨v,b{j + 1}⟩/||b{j + 1}||² = {fs(dot(v, b))}/{fs(dot(b, b))} = {fs(c)}" for j, (b, c) in enumerate(zip(B, coeffs))]
    wrong = [Fraction(dot(v, b)) for b in B]
    return mk("orthogonality", "fourier", prompt,
              VectorAns(coeffs, mistakes=[(wrong, "Hai dimenticato di dividere per ||b_j||² (B è ortogonale, non ortonormale).")]),
              steps, B=B, v=v)


def ex_unit(rng, data=None):
    n = rng.choice([2, 3])
    v = data or ivec(rng, n, -3, 3)
    nv = norm(v)
    u = [Surd(x) / nv for x in v]
    prompt = f"Normalizza v = {fv(v)} (prodotto standard): dai il versore v/||v||."
    steps = [f"||v|| = {nv.pretty()}", "v/||v|| = (" + ", ".join(x.pretty() for x in u) + ")"]
    return mk("orthogonality", "unit", prompt, RealVectorAns(u), steps, v=v)


def ex_orthogonal_to(rng, data=None):
    """W = Span(w) in R^3 (standard): W⊥ is a plane, find a basis."""
    w = data or ivec(rng, 3, -3, 3)
    K = orth_complement([w], 3)
    prompt = f"In R³ (prodotto standard) trova una base dei vettori ortogonali a w = {fv(w)}."
    steps = [f"v ⊥ w ⇔ ⟨v,w⟩ = 0 ⇔ {flin(w, XYZ)} = 0: un piano.", f"Base: {fvs(K)}"]
    return mk("orthogonality", "orth_to", prompt, SpanAns(K, 3, "w⊥"), steps, w=w)


ORTHOGONALITY = Topic(
    "orthogonality", "§5.3–5.3.1", "Orthogonality, orthogonal and orthonormal bases",
    "Ortogonalità, basi ortogonali e ortonormali", "5 Spazi euclidei", ["scalar_products"], ORTH_LESSON,
    [lambda: ex_fourier(None, ([[1, -2], [2, 1]], [4, 3]))],
    [Gen("fourier", "coefficienti di Fourier", ex_fourier, weight=2),
     Gen("unit", "normalizza un vettore", ex_unit),
     Gen("orth_to", "vettori ortogonali a w", ex_orthogonal_to)],
)

# ================================================================== Gram-Schmidt
GS_LESSON = [
    ("Intuizione", """\
Prendi i vettori uno alla volta e togli a ciascuno la sua "ombra" (proiezione) sui precedenti:
ciò che resta è perpendicolare a tutti. Lo Span dei primi j vettori non cambia mai."""),
    ("Teorema 5.20 (Ortonormalizzazione di Gram-Schmidt)", """\
Da una base {b1..bp} di W:
   c1 = b1
   c2 = b2 - (⟨b2,c1⟩/||c1||²) c1
   c3 = b3 - (⟨b3,c1⟩/||c1||²) c1 - (⟨b3,c2⟩/||c2||²) c2
   cj = bj - Σ_{k<j} (⟨bj,ck⟩/||ck||²) ck
{c1..cp} è una base ortogonale; dj = cj/||cj|| ne dà una ortonormale, e
Span(b1..bj) = Span(c1..cj) = Span(d1..dj) per ogni j.
Consiglio: puoi riscalare ogni cj (es. togliere i denominatori) prima di usarlo nel passo successivo —
i termini ⟨bj,ck⟩/||ck||² · ck non cambiano. Il trainer accetta i cj riscalati."""),
]


def ex_gram_schmidt(rng, data=None):
    if data:
        B = data
    else:
        n = rng.choice([3, 3, 4])
        p = rng.choice([2, 3]) if n == 3 else 3
        while True:
            B = [ivec(rng, n, -2, 2) for _ in range(p)]
            if span_rank(B) < p:
                continue
            cs, _ = gram_schmidt(B)
            if all(abs(x.numerator) <= 12 and x.denominator <= 6 for c in cs for x in c):
                break
    cs, steps = gram_schmidt(B)
    prompt = ("Applica Gram-Schmidt (prodotto standard) a\n   " +
              ",  ".join(f"b{i + 1} = {fv(b)}" for i, b in enumerate(B)) +
              "\ne dai la base ortogonale c1, c2, ... (ogni cj si può riscalare).")
    return mk("gram_schmidt", "gs", prompt, ScaledVectorsAns(cs), steps, B=B)


def ex_gs_orthonormal(rng, data=None):
    while True:
        B = [ivec(rng, 3, -2, 2) for _ in range(2)]
        if span_rank(B) == 2:
            break
    cs, steps = gram_schmidt(B)
    d2 = [Surd(x) / norm(cs[1]) for x in cs[1]]
    prompt = (f"Gram-Schmidt su b1 = {fv(B[0])}, b2 = {fv(B[1])} (prodotto standard).\n"
              "Dai il secondo vettore d2 della base ORTONORMALE.")
    steps = steps + [f"||c2|| = {norm(cs[1]).pretty()}", "d2 = c2/||c2|| = (" + ", ".join(x.pretty() for x in d2) + ")"]
    return mk("gram_schmidt", "gs_on", prompt, RealVectorAns(d2), steps, B=B)


GRAM_SCHMIDT = Topic(
    "gram_schmidt", "§5.3.2", "Gram-Schmidt orthonormalisation", "Ortonormalizzazione di Gram-Schmidt",
    "5 Spazi euclidei", ["orthogonality"], GS_LESSON,
    [lambda: ex_gram_schmidt(None, [[0, 1, 0, 1], [2, 1, 0, 1], [-1, 0, 0, 1], [0, 0, 1, 0]])],
    [Gen("gs", "base ortogonale con Gram-Schmidt", ex_gram_schmidt, exam=True, weight=2),
     Gen("gs_on", "vettore ortonormale", ex_gs_orthonormal)],
)

# ================================================================== complement & projections
PROJ_LESSON = [
    ("Intuizione", """\
Ogni vettore si spezza in modo unico in "una parte dentro W" più "una parte perpendicolare a W". La
parte in W è la proiezione ortogonale: il punto di W più vicino a v."""),
    ("Definizioni (§5.3.3)", """\
• Complemento ortogonale (orthogonal complement) W⊥ = {v : ⟨v,w⟩ = 0 ∀w ∈ W} ◁ V (basta provare su una base di W).
  V = W ⊕ W⊥, dim W + dim W⊥ = dim V, (W⊥)⊥ = W.
  In R^n (standard): W = Sol(A|0) ⇒ W⊥ = Rig(A) (righe di A);  W = Span(v1..vp) ⇒ W⊥ = Sol(M|0)
  con M che ha v1^T..vp^T come righe.
• Proiezione ortogonale (orthogonal projection) su W, con una base ORTOGONALE {b1..bp} di W:
     π_W(v) = Σ (⟨v,bk⟩/||bk||²) bk;   π_{W⊥} = id - π_W;   ker π_W = W⊥;  π_W∘π_W = π_W.
  Se la base di W non è ortogonale, prima fai Gram-Schmidt! (errore comune)
• Miglior approssimazione: min_{w∈W} d(v,w) = ||v - π_W(v)|| = ||π_{W⊥}(v)||."""),
    ("Matrici delle proiezioni (§5.3.4)", """\
Teorema 5.24: con una base ortonormale {b1..bp} di W e matrice di Gram S = M_C(⟨·,·⟩),
   M^C_C(π_W) = Σ (bi)_C (bi)_C^T S;   prodotto standard, C canonica: Σ bi bi^T.
Con una base ortogonale (non normalizzata): Σ ci ci^T / ||ci||². π_W è diagonalizzabile con
autovalori 1 (su W) e 0 (su W⊥)."""),
]


def ex_complement(rng, data=None):
    n = 4 if rng.random() < 0.6 else 3
    ws = data or _indep(rng, n, rng.choice([1, 2]))
    K = orth_complement(ws, n)
    prompt = f"In R^{n} (prodotto standard) sia W = Span({', '.join(fv(w) for w in ws)}). Trova una base di W⊥."
    M = Matrix(ws)
    steps = [hcat("W⊥ = Sol(M|0) con i generatori di W come RIGHE: M = ", fm(M)),
             f"dim W⊥ = {n} - {len(ws)} = {len(K)};  base: {fvs(K)}"]
    return mk("projections", "complement", prompt, SpanAns(K, n, "W⊥"), steps, ws=ws)


def _indep(rng, n, k):
    while True:
        vs = [ivec(rng, n, -2, 2) for _ in range(k)]
        if span_rank(vs) == k:
            return vs


def ex_projection(rng, data=None):
    if data:
        v, ws = data
    else:
        n = rng.choice([3, 4])
        while True:
            ws = _indep(rng, n, rng.choice([1, 2]))
            v = ivec(rng, n, -3, 3)
            cs, _ = gram_schmidt(ws)
            p = projection(v, cs)
            if all(x.denominator <= 7 for x in p):
                break
    cs, gs_steps = gram_schmidt(ws)
    p = projection(v, cs)
    prompt = (f"In R^{len(v)} (prodotto standard) sia W = Span({', '.join(fv(w) for w in ws)}).\n"
              f"Calcola la proiezione ortogonale π_W(v) di v = {fv(v)}.")
    steps = []
    orth = len(ws) == 1 or dot(ws[0], ws[1]) == 0
    if not orth:
        steps += ["I generatori di W NON sono ortogonali: prima Gram-Schmidt."] + gs_steps
    steps += [f"π_W(v) = Σ (⟨v,ck⟩/||ck||²)ck = " + " + ".join(f"({ratio(dot(v, c), dot(c, c))})·{fv(c)}" for c in cs) + f" = {fv(p)}",
              f"Verifica: v - π_W(v) = {fv(vsub(v, p))} è ortogonale a W."]
    mistakes = []
    if not orth:
        naive = [Fraction(0)] * len(v)
        for w in ws:
            naive = vadd(naive, vscale(Fraction(dot(v, w)) / dot(w, w), w))
        mistakes.append((naive, "Hai usato la formula di Fourier con una base di W NON ortogonale: prima applica Gram-Schmidt."))
    mistakes.append((vsub(v, p), "Questa è π_{W⊥}(v) = v - π_W(v)."))
    return mk("projections", "projection", prompt, VectorAns(p, mistakes=mistakes), steps, v=v, ws=ws)


def ex_proj_matrix(rng, data=None):
    if data:
        ws = data
    else:
        ws = _indep(rng, 3, rng.choice([1, 1, 2]))
        while len(ws) == 2 and any(x.denominator > 10 for r in projection_matrix(ws).rows for x in r):
            ws = _indep(rng, 3, 2)
    P = projection_matrix(ws)
    cs, gs_steps = gram_schmidt(ws)
    n = len(ws[0])
    prompt = f"In R³ (prodotto standard) sia W = Span({', '.join(fv(w) for w in ws)}).\nScrivi la matrice M^E_E(π_W)."
    steps = (gs_steps if len(ws) > 1 else []) + [
        "M = Σ c c^T / ||c||² su una base ortogonale {c} di W (Teorema 5.24, Cor. 5.25):", fm(P),
        f"Verifica: M² = M, M = M^T, tr(M) = dim W = {len(ws)}."]
    return mk("projections", "proj_matrix", prompt,
              MatrixAns(P, mistakes=[(Matrix.identity(n) - P, "Questa è la proiezione su W⊥ (I - M).")]), steps, ws=ws)


def ex_dist_to_subspace(rng, data=None):
    n = 3
    while True:
        ws = _indep(rng, n, rng.choice([1, 2]))
        v = ivec(rng, n, -3, 3)
        cs, _ = gram_schmidt(ws)
        r = vsub(v, projection(v, cs))
        if any(r):
            break
    val = Surd.sqrt(dot(r, r))
    prompt = f"In R³ sia W = Span({', '.join(fv(w) for w in ws)}). Calcola la distanza di v = {fv(v)} da W."
    steps = [f"π_W(v) = {fv(projection(v, cs))}", f"v - π_W(v) = π_W⊥(v) = {fv(r)}",
             f"d(v, W) = ||π_W⊥(v)|| = {val.pretty()}"]
    return mk("projections", "dist_sub", prompt, RealAns(val), steps, v=v, ws=ws)


PROJECTIONS = Topic(
    "projections", "§5.3.3–5.3.4", "Orthogonal complement and orthogonal projections",
    "Complemento ortogonale e proiezioni ortogonali", "5 Spazi euclidei", ["gram_schmidt"], PROJ_LESSON,
    [lambda: ex_projection(None, ([2, 3, 0], [[1, 0, 1], [0, 1, 0]]))],
    [Gen("complement", "base di W⊥", ex_complement, exam=True),
     Gen("projection", "π_W(v)", ex_projection, exam=True, weight=2),
     Gen("proj_matrix", "matrice di π_W", ex_proj_matrix, exam=True),
     Gen("dist_sub", "distanza da un sottospazio", ex_dist_to_subspace)],
)

# ================================================================== cross product, distances
CROSS_LESSON = [
    ("Intuizione", """\
In R³ due vettori determinano un terzo vettore perpendicolare a entrambi, lungo quanto l'area del
loro parallelogramma: il prodotto vettoriale. Le distanze fra rette e piani sono lunghezze di
"perpendicolari calate" — proiezioni sul complemento ortogonale."""),
    ("Prodotto vettoriale (cross product, §5.4)", """\
v × w = ||v||·||w||·sin θ · n (n versore, regola della mano destra), calcolato come "determinante misto"
   v × w = (v2w3 - v3w2,  -(v1w3 - v3w1),  v1w2 - v2w1).
v × w ⊥ v, w;  ||v × w|| = area del parallelogramma;  v × w = 0 ⇔ v, w dipendenti;
bilineare e alternante (v × w = -w × v); NON associativo."""),
    ("Distanze (§5.5)", """\
d(S1, S2) = min d(P,Q) = ||π_{W⊥}(P2 - P1)|| con W = S1,0 + S2,0 (Prop. 5.28).
• Punto–iperpiano (Cor. 5.29): d(P, {a·x = b}) = |a·P - b| / ||a||.
• Punto–retta P0 + vR:  ||P - P0 - (⟨P-P0,v⟩/||v||²) v||.  Rette parallele: punto–retta.
• Rette sghembe Pi + viR: d = |⟨P2 - P1, n⟩| / ||n||, n ⊥ v1, v2 (es. n = v1 × v2)."""),
]


def ex_cross(rng, data=None):
    v, w = data or (ivec(rng, 3, -3, 3), ivec(rng, 3, -3, 3))
    c = cross(v, w)
    prompt = f"Calcola v × w per v = {fv(v)}, w = {fv(w)}."
    steps = ["v × w = (v2w3 - v3w2, -(v1w3 - v3w1), v1w2 - v2w1)",
             f"= ({fs(v[1])}·{fs(w[2])} - {fs(v[2])}·{fs(w[1])}, -({fs(v[0])}·{fs(w[2])} - {fs(v[2])}·{fs(w[0])}), "
             f"{fs(v[0])}·{fs(w[1])} - {fs(v[1])}·{fs(w[0])}) = {fv(c)}",
             f"Verifica: ⟨v×w, v⟩ = {fs(dot(c, v))}, ⟨v×w, w⟩ = {fs(dot(c, w))}."]
    return mk("cross_distances", "cross", prompt,
              VectorAns(c, mistakes=[(cross(w, v), "Questo è w × v = -(v × w): l'ordine conta."),
                                     ([c[0], -c[1], c[2]], "Segno della componente centrale: è -(v1w3 - v3w1).")]),
              steps, v=v, w=w)


def ex_area(rng, data=None):
    while True:
        v, w = ivec(rng, 3, -3, 3), ivec(rng, 3, -3, 3)
        if any(cross(v, w)):
            break
    c = cross(v, w)
    val = norm(c)
    prompt = f"Area del parallelogramma di lati v = {fv(v)} e w = {fv(w)}."
    steps = [f"v × w = {fv(c)}", f"Area = ||v × w|| = {val.pretty()}"]
    return mk("cross_distances", "area", prompt, RealAns(val), steps, v=v, w=w)


def ex_dist_point_plane(rng, data=None):
    if data:
        P, a, b = data
    else:
        P, a, b = ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -3, 3), rng.randint(-8, 8)
    num = abs(dot(a, P) - b)
    val = Surd(num) / norm(a)
    prompt = f"Distanza di P = {fv(P)} dal piano π: {flin(a, XYZ)} = {b}."
    steps = [f"d(P,π) = |a·P - b| / ||a|| = |{fs(dot(a, P))} - ({b})| / {norm(a).pretty()} = {ratio(num, norm(a))} = {val.pretty()}"]
    return mk("cross_distances", "pt_plane", prompt,
              RealAns(val, mistakes=[(Surd(num), "Dividi per ||(a,b,c)||, la norma del vettore normale.")]), steps, P=P, a=a, b=b)


def ex_dist_point_line(rng, data=None):
    P, Q, v = ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -2, 2)
    d = vsub(P, Q)
    perp = vsub(d, vscale(Fraction(dot(d, v)) / dot(v, v), v))
    val = Surd.sqrt(dot(perp, perp))
    prompt = f"Distanza di P = {fv(P)} dalla retta r = {fparam(Q, [v])}."
    steps = [f"P - Q = {fv(d)}",
             f"Togli la componente lungo v: P - Q - (⟨P-Q,v⟩/||v||²)v = {fv(d)} - ({fs(dot(d, v))}/{fs(dot(v, v))}){fv(v)} = {fv(perp)}",
             f"d(P, r) = ||{fv(perp)}|| = {val.pretty()}"]
    return mk("cross_distances", "pt_line", prompt, RealAns(val), steps, P=P, Q=Q, v=v)


def ex_dist_skew(rng, data=None):
    while True:
        P1, v1 = ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -2, 2)
        P2, v2 = ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -2, 2)
        n = cross(v1, v2)
        if any(n) and dot(vsub(P2, P1), n) != 0:
            break
    val = Surd(abs(dot(vsub(P2, P1), n))) / norm(n)
    prompt = f"Le rette r1 = {fparam(P1, [v1])} e r2 = {fparam(P2, [v2])} sono sghembe. Calcola d(r1, r2)."
    steps = [f"n = v1 × v2 = {fv(n)} è ortogonale a entrambe le direzioni.",
             f"P2 - P1 = {fv(vsub(P2, P1))};  d = |⟨P2 - P1, n⟩| / ||n|| = {ratio(abs(dot(vsub(P2, P1), n)), norm(n))} = {val.pretty()}"]
    return mk("cross_distances", "skew", prompt, RealAns(val), steps, P1=P1, v1=v1, P2=P2, v2=v2)


CROSS_DISTANCES = Topic(
    "cross_distances", "§5.4–5.5", "Cross product and distances", "Prodotto vettoriale, sottospazi affini e distanze",
    "5 Spazi euclidei", ["projections", "affine"], CROSS_LESSON,
    [lambda: ex_dist_point_plane(None, ([1, 2, 3], [1, -3, 1], 10)),
     lambda: ex_cross(None, ([1, 2, 3], [4, 5, 6]))],
    [Gen("cross", "v × w", ex_cross),
     Gen("area", "area di un parallelogramma", ex_area),
     Gen("pt_plane", "distanza punto–piano", ex_dist_point_plane, exam=True),
     Gen("pt_line", "distanza punto–retta", ex_dist_point_line, exam=True),
     Gen("skew", "distanza fra rette sghembe", ex_dist_skew, exam=True)],
)

# ================================================================== orthogonal matrices & isometries
ISO_LESSON = [
    ("Intuizione", """\
Le isometrie sono i movimenti rigidi: conservano lunghezze e angoli. Quelle lineari sono
rotazioni e riflessioni; aggiungendo una traslazione si ottengono tutti i movimenti rigidi."""),
    ("Matrici ortogonali (§5.6.1)", """\
• A ∈ M_R(n) è ortogonale (orthogonal) se A^T = A^-1 (cioè A^T A = I); O(n) è chiuso rispetto a
  prodotti, inverse e trasposte; det A = ±1.
• A ortogonale ⇔ le sue colonne sono una base ortonormale di R^n (Lemma 5.31).
  Il cambio di base fra due basi ortonormali è ortogonale.
• O(2) (Teorema 5.33): (cos θ  sin θ; sin θ  -cos θ) — riflessione rispetto alla retta di
  inclinazione θ/2 (det -1); (cos θ  -sin θ; sin θ  cos θ) — rotazione di θ (det +1)."""),
    ("Isometrie (§5.6.2)", """\
• Isometria lineare (linear isometry): ⟨f(v),f(w)⟩ = ⟨v,w⟩; conserva norme e angoli, è biiettiva, e
  S(f) ⊂ {-1, 1}. Con una base ORTONORMALE B: f isometria ⇔ M^B_B(f) ortogonale.
• Trasformazione affine (affine transformation) T(v) = f(v) + v0 (f isomorfismo); è un'isometria se e
  solo se f è un'isometria lineare ("isometria = isometria lineare + traslazione").
• Riflessione (reflection) rispetto a S = P0 + W:  σ_S(v) = v - 2π_{W⊥}(v - P0); per un punto P0: σ(v) = 2P0 - v.
• Rotazione (rotation): ρ(v) = f(v - P0) + P0 con f un'isometria che fissa W⊥ (asse P0 + W⊥)."""),
]


def _householder(v) -> Matrix:
    v = vec(v)
    n = len(v)
    vv = dot(v, v)
    return Matrix([[Fraction(int(i == j)) - 2 * v[i] * v[j] / vv for j in range(n)] for i in range(n)])


def _rational_orthogonal(rng, n, det_sign=None):
    H = _householder(ivec(rng, n, -2, 2))
    if det_sign == 1 or (det_sign is None and rng.random() < 0.5):
        H = H * _householder(ivec(rng, n, -2, 2))
    return H


def ex_is_orthogonal(rng, data=None):
    n = rng.choice([2, 3])
    A = _rational_orthogonal(rng, n)
    ok = True
    if rng.random() < 0.5:
        rows = A.tolist()
        i, j = rng.randrange(n), rng.randrange(n)
        rows[i][j] += rng.choice([1, -1, Fraction(1, 2)])
        A = Matrix(rows)
        ok = A.T * A == Matrix.identity(n)
    prompt = named("A", A) + "\n\nA è ortogonale?"
    steps = [hcat("A^T A = ", fm(A.T * A)), ("= I ⇒ ortogonale (colonne ortonormali)." if ok else "≠ I ⇒ non ortogonale.")]
    return mk("isometries", "is_orth", prompt, YesNoAns(ok, steps[-1]), steps, A=A)


TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (0, 1, 1), (1, 0, 1)]


def ex_rot_or_refl(rng, data=None):
    a, b, c = rng.choice(TRIPLES)
    co, si = Fraction(a, c) * rng.choice([1, -1]), Fraction(b, c) * rng.choice([1, -1])
    rot = rng.random() < 0.5
    A = Matrix([[co, -si], [si, co]]) if rot else Matrix([[co, si], [si, -co]])
    ans = ChoiceAns(["una rotazione (rotation)", "una riflessione rispetto a una retta (reflection)"], 0 if rot else 1)
    prompt = named("A", A) + "\n\nA ∈ O(2). L_A descrive una rotazione o una riflessione?\n" + ans.render()
    steps = [f"det A = {fs(det(A))}: " + ("+1 ⇒ rotazione (cos θ -sin θ; sin θ cos θ)." if rot else
                                         "-1 ⇒ riflessione (cos θ sin θ; sin θ -cos θ), rispetto alla retta di inclinazione θ/2.")]
    return mk("isometries", "rot_refl", prompt, ans, steps, A=A)


def ex_reflection_line(rng, data=None):
    P0, d = ivec(rng, 2, -3, 3, nonzero=False), rng.choice([[1, 1], [1, -1], [1, 0], [0, 1], [1, 2], [2, 1]])
    Q = ivec(rng, 2, -4, 4, nonzero=False)
    nrm = [-d[1], d[0]]
    diff = vsub(Q, P0)
    pperp = vscale(Fraction(dot(diff, nrm)) / dot(nrm, nrm), nrm)
    img = vsub(Q, vscale(2, pperp))
    prompt = f"r = {fparam(P0, [d])} ⊂ R². Calcola la riflessione σ_r(Q) di Q = {fv(Q)} rispetto a r."
    steps = [f"W = giacitura = Span({fv(d)}), W⊥ = Span({fv(nrm)}).",
             f"Q - P0 = {fv(diff)};  π_W⊥(Q - P0) = ({fs(dot(diff, nrm))}/{fs(dot(nrm, nrm))}){fv(nrm)} = {fv(pperp)}",
             f"σ_r(Q) = Q - 2π_W⊥(Q - P0) = {fv(img)}"]
    return mk("isometries", "reflect", prompt,
              VectorAns(img, mistakes=[(vsub(Q, pperp), "Questa è la proiezione di Q su r: la riflessione sottrae DUE volte π_W⊥.")]),
              steps, P0=P0, d=d, Q=Q)


ISOMETRIES = Topic(
    "isometries", "§5.6", "Orthogonal matrices and isometries", "Matrici ortogonali, isometrie e trasformazioni affini",
    "5 Spazi euclidei", ["projections"], ISO_LESSON,
    [lambda: ex_rot_or_refl(random.Random(0))],
    [Gen("is_orth", "A è ortogonale?", ex_is_orthogonal),
     Gen("rot_refl", "rotazione o riflessione?", ex_rot_or_refl),
     Gen("reflect", "riflessione rispetto a una retta", ex_reflection_line, exam=True)],
)

TOPICS = [BILINEAR, SCALAR_PRODUCTS, ORTHOGONALITY, GRAM_SCHMIDT, PROJECTIONS, CROSS_DISTANCES, ISOMETRIES]
