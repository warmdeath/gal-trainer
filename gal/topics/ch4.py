"""Capitolo 4 — Endomorfismi e diagonalizzazione."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import fm, fs, fv, fvs, hcat, indent, named
from ..core.gauss import det_steps, inverse, kernel_basis, rank, row_reduce, solve
from ..core.matrix import Matrix, vscale
from ..core.poly import Poly, charpoly, factored
from ..exercise import (ChoiceAns, DiagonalizerAns, IntAns, MatrixAns, PolyAns, ScalarAns,
                        ScalarSetAns, SpanAns, YesNoAns, mk)
from .base import Gen, Topic
from .rand import imat, ivec, nz, unimodular

EIGEN_LESSON = [
    ("Intuizione", """\
Un autovettore è una direzione che f non ruota: f la allunga soltanto di un fattore λ,
l'autovalore. Se troviamo un'intera base di direzioni così, in quella base f è semplicemente
"allunga l'asse i di λi": una matrice diagonale. Esempio: la riflessione rispetto a una retta l ha
autovalore 1 su l e -1 sulla direzione perpendicolare."""),
    ("Definizioni (§4.1)", """\
• λ ∈ K è un autovalore (eigenvalue) di f ∈ End(V) se f(v) = λv per qualche v ≠ 0; un tale v ≠ 0 è un
  autovettore (eigenvector) relativo a λ. Spettro (spectrum) S(f) = insieme degli autovalori.
• 0 è un autovalore ⇔ ker f ≠ {0} ⇔ f non è iniettiva.
• λ autovalore ⇔ ker(λ·id - f) ≠ {0} ⇔ rg(λI - A) < n ⇔ det(λI - A) = 0  (A = M^B_B(f)).
  Gli autovettori di λ sono le soluzioni non nulle di (λI - A)x = 0."""),
    ("Polinomio caratteristico (§4.2)", """\
• Polinomio caratteristico (characteristic polynomial) p_A(t) = det(t·I_n - A): monico di grado n,
     p_A(t) = t^n - tr(A) t^{n-1} + ... + (-1)^n det(A);   2×2: t² - (a+d)t + (ad - bc).
  Matrici simili hanno lo stesso p_A (Lemma 4.6), quindi p_f è ben definito.
• Autovalori = radici di p_A IN K. Attenzione al campo: t² + 1 non ha radici reali, t² - 2 non ha
  radici razionali. (Alcuni autori usano det(A - tI) = (-1)^n p_A(t).)"""),
]


def _small(A: Matrix, bound: int = 7) -> bool:
    """Small integer entries and not diagonal (diagonal matrices make trivial exercises)."""
    off = any(A[i, j] != 0 for i in range(A.n) for j in range(A.n) if i != j)
    return off and all(abs(x) <= bound and x.denominator == 1 for r in A.rows for x in r)


def lamI(lam) -> str:
    """'I', '-I', '3I', '(1/2)I' — λ·I written nicely."""
    lam = Fraction(lam)
    if lam == 1:
        return "I"
    if lam == -1:
        return "-I"
    return f"({fs(lam)})I" if lam.denominator != 1 else f"{fs(lam)}I"


def tfactor(lam) -> str:
    lam = Fraction(lam)
    return "t" if lam == 0 else f"(t {'-' if lam > 0 else '+'} {fs(abs(lam))})"


def _nice_char_matrix(rng, n):
    """Small integer matrix with integer eigenvalues (A = P T P^-1, T triangular)."""
    for _ in range(500):
        P = unimodular(rng, n, steps=n + 1, bound=2)
        T = [[0] * n for _ in range(n)]
        for i in range(n):
            T[i][i] = rng.randint(-3, 3)
            for j in range(i + 1, n):
                T[i][j] = rng.choice([0, 0, 1, -1])
        A = P * Matrix(T) * inverse(P)
        if _small(A):
            return A
    return A


def ex_charpoly(rng, data=None):
    A = data or (_nice_char_matrix(rng, rng.choice([2, 3, 3])) if rng.random() < 0.8 else imat(rng, 3, 3, -2, 2))
    p = charpoly(A)
    n = A.n
    tI_A = "tI - A"
    steps = [f"p_A(t) = det(tI - A), sviluppando il determinante {n}×{n} con t - a_ii sulla diagonale:"]
    if n == 2:
        steps.append(f"= {tfactor(A[0, 0])}{tfactor(A[1, 1])} - ({fs(A[0, 1])})({fs(A[1, 0])}) "
                     f"= t² - tr(A)t + det(A) = t² - ({fs(A.trace())})t + ({fs(A[0, 0] * A[1, 1] - A[0, 1] * A[1, 0])})")
    steps.append(f"p_A(t) = {p}  =  {factored(p)}")
    steps.append(f"Verifica: il coefficiente di t^{n - 1} è -tr(A) = {fs(-A.trace())}, il termine noto (-1)^n det(A) = {fs(p.c[0])}.")
    mistakes = [(-p, "Hai calcolato det(A - tI) = (-1)^n p_A(t); le dispense usano det(tI - A).")] if n % 2 else []
    return mk("eigen", "charpoly", named("A", A) + "\n\nCalcola il polinomio caratteristico p_A(t).",
              PolyAns(p, mistakes=mistakes), steps, A=A)


def ex_eigenvalues(rng, data=None):
    if data:
        A = data
    elif rng.random() < 0.25:
        # a real root plus an irreducible quadratic: (t - a)(t² + b)
        a, b = rng.randint(-3, 3), rng.randint(1, 4)
        p = Poly([-a, 1]) * Poly([b, 0, 1])
        A = _companion(p)
        P = unimodular(rng, 3, bound=2)
        A = P * A * inverse(P)
    else:
        A = _nice_char_matrix(rng, rng.choice([2, 3]))
    p = charpoly(A)
    roots, rest = p.rational_roots()
    prompt = named("A", A) + "\n\nTrova lo spettro S(A) su R (gli autovalori reali; ogni valore una volta)."
    steps = [f"p_A(t) = det(tI - A) = {p} = {factored(p)}",
             "Radici reali: " + (", ".join(f"{fs(r)} (ma = {k})" for r, k in sorted(roots.items())) or "nessuna")]
    if rest.degree >= 1:
        steps.append(f"Il fattore {rest} non ha radici reali (il discriminante è negativo): nessun altro autovalore reale.")
    return mk("eigen", "eigenvalues", prompt, ScalarSetAns(list(roots), "S(A)"), steps, A=A)


def ex_eigenspace(rng, data=None):
    if data:
        A, lam = data
    else:
        A = _nice_char_matrix(rng, rng.choice([2, 3, 3]))
        roots, _ = charpoly(A).rational_roots()
        lam = rng.choice(sorted(roots))
    M = Matrix.identity(A.n).scale(lam) - A
    K = kernel_basis(M)
    sol = solve(M, [0] * A.n)
    prompt = named("A", A) + f"\n\nλ = {fs(lam)} è un autovalore di A. Trova una base dell'autospazio (eigenspace) V_λ."
    steps = [hcat(f"V_{fs(lam)} = ker({lamI(lam)} - A),   {lamI(lam)} - A = ", fm(M))] + sol.steps + [
        f"V_{fs(lam)} = Span({fvs(K)}),  mg({fs(lam)}) = {len(K)}"]
    return mk("eigen", "eigenspace", prompt, SpanAns(K, A.n, f"V_{fs(lam)}"), steps, A=A, lam=lam)


def ex_is_eigenvector(rng, data=None):
    A = _nice_char_matrix(rng, 3)
    roots, _ = charpoly(A).rational_roots()
    if rng.random() < 0.6:
        lam = rng.choice(sorted(roots))
        v = kernel_basis(Matrix.identity(3).scale(lam) - A)[0]
    else:
        v = ivec(rng, 3, -2, 2)
    Av = A.apply(v)
    is_eig = rank(Matrix([Av, v])) == 1
    lam = next((a / b for a, b in zip(Av, v) if b != 0), None) if is_eig else None
    prompt = named("A", A) + f"\n\nv = {fv(v)} è un autovettore di A? Se sì, relativo a quale autovalore?"
    steps = [f"Av = {fv(Av)}"]
    if is_eig:
        steps.append(f"Av = {fs(lam)}·v ⇒ autovettore relativo all'autovalore {fs(lam)}.")
        parts = [("autovettore?", YesNoAns(True, steps[-1])), ("autovalore", ScalarAns(lam))]
    else:
        steps.append("Av non è un multiplo di v ⇒ non è un autovettore.")
        parts = [("autovettore?", YesNoAns(False, steps[-1]))]
    return mk("eigen", "is_eigvec", prompt, parts, steps, A=A, v=v)


EIGEN = Topic(
    "eigen", "§4.1–4.2", "Eigenvalues and eigenvectors, characteristic polynomial",
    "Autovettori ed autovalori, polinomio caratteristico", "4 Endomorfismi e diagonalizzazione",
    ["rep_matrix", "determinant"], EIGEN_LESSON,
    [lambda: ex_charpoly(None, Matrix([[3, -2, -1], [0, 0, 1], [2, -2, -1]])),
     lambda: ex_eigenspace(None, (Matrix([[4, -3, -3], [1, 0, -1], [1, -1, 0]]), 1))],
    [Gen("charpoly", "polinomio caratteristico", ex_charpoly, weight=2),
     Gen("eigenvalues", "spettro su R", ex_eigenvalues, exam=True, weight=2),
     Gen("eigenspace", "base di un autospazio", ex_eigenspace, exam=True, weight=2),
     Gen("is_eigvec", "v è un autovettore?", ex_is_eigenvector)],
)

# ================================================================== diagonalization
DIAG_LESSON = [
    ("Intuizione", """\
Diagonalizzabile = ci sono abbastanza autodirezioni indipendenti per fare una base. Ogni
autovalore λ "promette" ma(λ) direzioni (la sua molteplicità come radice) ma ne consegna solo
mg(λ) = dim V_λ. Diagonalizzabile ⇔ ogni promessa è mantenuta e le radici stanno tutte in K."""),
    ("Definizioni (§4.3)", """\
• f è diagonalizzabile (diagonalisable) se V ha una base di autovettori di f; equivalentemente
  (1° criterio, Teorema 4.4) A = M^B_B(f) è simile a una matrice diagonale: D = P^-1 A P.
• Autospazio V_λ = ker(λ·id - f).  Molteplicità geometrica (geometric multiplicity) mg(λ) = dim V_λ = n - rg(λI - A).
  Molteplicità algebrica (algebraic multiplicity) ma(λ) = esponente di (t - λ) in p_f(t).
• Dominazione (Teorema 4.10): 1 ≤ mg(λ) ≤ ma(λ) ≤ n.  λ regolare se ma = mg, semplice se ma = 1
  (semplice ⇒ regolare).
• Autovettori di autovalori distinti sono indipendenti (Prop. 4.13).
• 2° criterio (Teorema 4.14): f diagonalizzabile ⇔ Σ ma(λi) = n e ma(λi) = mg(λi) ∀i ⇔ Σ mg(λi) = n.
  Corollario 4.15: tutte le radici in K e tutte semplici ⇒ diagonalizzabile."""),
    ("Algoritmo (§4.4 Sintesi)", """\
0) A = M^B_B(f). 1) p_A(t). 2) Fattorizzalo: autovalori e ma. Controllo 1: Σ ma < n ⇒ NON diag.
3) Per ogni λ: base di V_λ, mg(λ). Controllo 2: mg < ma per qualche λ ⇒ NON diag.
Risultato: P = (autovettori come COLONNE, raggruppati per autovalore), D = diag(λ1, ..., λn) nello
stesso ordine, e D = P^-1 A P.
Complementi (§4.5): la matrice compagna (companion matrix) di p(t) = t^n + a_{n-1}t^{n-1} + ... + a0 è
C(p) con gli 1 sotto la diagonale e ultima colonna (-a0, -a1, ..., -a_{n-1})^T; p_{C(p)} = p."""),
]


def _diag_matrix(rng, n, diagonalizable=True):
    for _ in range(500):
        P = unimodular(rng, n, steps=n + 1, bound=2)
        vals = [rng.randint(-3, 3) for _ in range(n)]
        if (rng.random() < 0.5 or not diagonalizable) and n >= 2:
            vals[1] = vals[0]  # repeated eigenvalue
        T = Matrix.diag(vals).tolist()
        if not diagonalizable:
            T[0][1] = 1
        A = P * Matrix(T) * inverse(P)
        if _small(A):
            return A, P, vals
    return A, P, vals


def _companion(p: Poly) -> Matrix:
    n = p.degree
    rows = [[Fraction(0)] * n for _ in range(n)]
    for i in range(1, n):
        rows[i][i - 1] = Fraction(1)
    for i in range(n):
        rows[i][n - 1] = -p.c[i]
    return Matrix(rows)


def multiplicities(A: Matrix):
    p = charpoly(A)
    roots, rest = p.rational_roots()
    mg = {lam: len(kernel_basis(Matrix.identity(A.n).scale(lam) - A)) for lam in roots}
    return p, roots, rest, mg


def _diag_analysis(A: Matrix) -> tuple[bool, list[str]]:
    p, roots, rest, mg = multiplicities(A)
    n = A.n
    steps = [f"p_A(t) = {p} = {factored(p)}"]
    steps.append("Autovalori: " + (", ".join(f"{fs(l)} (ma = {k})" for l, k in sorted(roots.items())) or "nessuno in R"))
    if sum(roots.values()) < n:
        steps.append(f"Il controllo 1 fallisce: Σ ma = {sum(roots.values())} < {n} (p_A ha radici non reali) ⇒ NON diagonalizzabile su R.")
        return False, steps
    steps.append(f"Controllo 1 superato: Σ ma = {n}.")
    for lam in sorted(roots):
        M = Matrix.identity(n).scale(lam) - A
        steps.append(f"mg({fs(lam)}) = {n} - rg({lamI(lam)} - A) = {n} - {rank(M)} = {mg[lam]}")
    bad = [l for l in roots if mg[l] < roots[l]]
    if bad:
        steps.append(f"Il controllo 2 fallisce: mg({fs(bad[0])}) = {mg[bad[0]]} < ma = {roots[bad[0]]} ⇒ NON diagonalizzabile.")
        return False, steps
    steps.append("Ogni autovalore è regolare ⇒ diagonalizzabile (2° criterio).")
    return True, steps


def ex_diagonalizable(rng, data=None):
    if data:
        A = data
    else:
        n = 3
        kind = rng.choice(["yes", "yes", "no", "complex"])
        if kind == "complex":
            p = Poly([-rng.randint(-2, 2), 1]) * Poly([rng.randint(1, 4), rng.choice([0, 0, 1]) , 1])
            if p.rational_roots()[1].degree < 2:
                p = Poly([-1, 1]) * Poly([1, 0, 1])
            P = unimodular(rng, 3, bound=2)
            A = P * _companion(p) * inverse(P)
        else:
            A, _, _ = _diag_matrix(rng, n, kind == "yes")
    ok, steps = _diag_analysis(A)
    return mk("diagonalization", "diagonalizable", named("A", A) + "\n\nA è diagonalizzabile su R?",
              YesNoAns(ok, steps[-1]), steps, A=A)


def ex_multiplicities(rng, data=None):
    A = data or _diag_matrix(rng, 3, rng.random() < 0.5)[0]
    p, roots, rest, mg = multiplicities(A)
    lam = max(roots, key=lambda l: (roots[l], l))
    M = Matrix.identity(A.n).scale(lam) - A
    prompt = named("A", A) + f"\n\np_A(t) = {factored(p)}. Per λ = {fs(lam)} calcola ma(λ) e mg(λ)."
    red = row_reduce(M)
    steps = [f"ma({fs(lam)}) = esponente di {tfactor(lam)} = {roots[lam]}.",
             hcat(f"{lamI(lam)} - A = ", fm(M))] + red.steps + [
        f"rg = {red.rank} ⇒ mg = {A.n} - {red.rank} = {mg[lam]}."]
    return mk("diagonalization", "mult", prompt,
              [("ma", IntAns(roots[lam])),
               ("mg", IntAns(mg[lam], mistakes=[(red.rank, "Questo è rg(λI - A); mg = n - rg(λI - A).")]))],
              steps, A=A, lam=lam)


def ex_find_P(rng, data=None):
    if data:
        A = data
    else:
        while True:
            A, _, vals = _diag_matrix(rng, rng.choice([2, 3, 3]), True)
            if len(set(vals)) >= 2:
                break
    p, roots, rest, mg = multiplicities(A)
    cols, diag = [], []
    steps = [f"p_A(t) = {factored(p)}"]
    for lam in sorted(roots):
        K = kernel_basis(Matrix.identity(A.n).scale(lam) - A)
        steps.append(f"V_{fs(lam)} = ker({lamI(lam)} - A) = Span({fvs(K)})")
        cols += K
        diag += [lam] * len(K)
    P = Matrix.from_cols(cols)
    steps.append(hcat("P = ", fm(P), "   D = P^-1 A P = ", fm(Matrix.diag(diag))))
    return mk("diagonalization", "find_P", named("A", A) +
              "\n\nA è diagonalizzabile. Trova una P invertibile tale che P^-1 A P sia diagonale.",
              DiagonalizerAns(A, P), steps, A=A)


def ex_param_diag(rng, data=None):
    a, b = rng.sample(range(-3, 4), 2)
    # A_k = [[a, 1, 0], [0, k, 0], [0, 0, b]], conjugated by a permutation for variety
    perm = rng.choice([(0, 1, 2), (2, 0, 1), (1, 2, 0)])
    base = [[a, 1, 0], [0, None, 0], [0, 0, b]]
    rows = [[base[perm[i]][perm[j]] for j in range(3)] for i in range(3)]
    txt = Matrix([[0 if x is None else x for x in r] for r in rows])
    shown = "\n".join("   [ " + "  ".join(("k" if x is None else fs(x)).rjust(2) for x in r) + " ]" for r in rows)
    prompt = (f"Per k ∈ R sia\nA_k =\n{shown}\n"
              "A_k è diagonalizzabile per ogni k tranne un valore. Quale?")
    steps = [f"La matrice è (a meno di riordinare la base) triangolare: autovalori {a}, k, {b}.",
             f"k ∉ {{{a}, {b}}}: tre autovalori distinti ⇒ diagonalizzabile (Cor. 4.15).",
             f"k = {b}: λ = {b} ha ma = 2 e rg({b}I - A) = 1 ⇒ mg = 2: diagonalizzabile.",
             f"k = {a}: λ = {a} ha ma = 2 ma rg({a}I - A) = 2 ⇒ mg = 1 < 2: NON diagonalizzabile.",
             f"Risposta: k = {a}."]
    return mk("diagonalization", "param", prompt,
              ScalarAns(a, mistakes=[(b, f"Per k = {b} l'autovalore doppio {b} è regolare (mg = 2).")]),
              steps, rows=rows, a=a, b=b)


def ex_companion(rng, data=None):
    n = rng.choice([2, 3, 3])
    p = data or Poly(ivec(rng, n, -4, 4, nonzero=False) + [1])
    C = _companion(p)
    prompt = f"Scrivi la matrice compagna (companion matrix) C(p) di p(t) = {p}."
    steps = ["C(p): gli 1 subito sotto la diagonale, ultima colonna = (-a0, -a1, ..., -a_{n-1})^T:",
             fm(C), f"Verifica: p_C(t) = {charpoly(C)}."]
    return mk("diagonalization", "companion", prompt,
              MatrixAns(C, mistakes=[(C.T, "Trasposta: le dispense mettono gli 1 sotto la diagonale e i coefficienti nell'ultima COLONNA.")]),
              steps, p=p)


DIAGONALIZATION = Topic(
    "diagonalization", "§4.3–4.5", "Multiplicities and diagonalisation",
    "Molteplicità e diagonalizzazione", "4 Endomorfismi e diagonalizzazione", ["eigen"], DIAG_LESSON,
    [lambda: ex_find_P(None, Matrix([[4, -3, -3], [1, 0, -1], [1, -1, 0]])),
     lambda: ex_diagonalizable(None, Matrix([[3, -1, -2], [1, 0, -1], [0, 1, 1]]))],
    [Gen("diagonalizable", "A è diagonalizzabile?", ex_diagonalizable, exam=True, weight=2),
     Gen("mult", "ma e mg", ex_multiplicities, weight=2),
     Gen("find_P", "trova P con P^-1AP diagonale", ex_find_P, exam=True, weight=2),
     Gen("param", "diagonalizzabile per quale k?", ex_param_diag, exam=True),
     Gen("companion", "matrice compagna", ex_companion)],
)

TOPICS = [EIGEN, DIAGONALIZATION]
