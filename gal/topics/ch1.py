"""Capitolo 1 — Matrici e sistemi lineari, rango, inversa, determinante."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import fm, fs, fsys, hcat, indent, named, named_many, var_names
from ..core.gauss import (det, det_steps, inverse_steps, rank, row_reduce, solve)
from ..core.matrix import Matrix
from ..exercise import (AffineAns, ChoiceAns, IntAns, MatrixAns, ScalarAns, YesNoAns, mk)
from .base import Gen, Topic
from .rand import imat, invertible, ivec, nz, rank_r, unimodular

# ================================================================== matrices
MATRICES_LESSON = [
    ("Intuizione", """\
Una matrice è una tabella di numeri: m righe (rows) e n colonne (columns). Contiene i
coefficienti di un sistema lineare e — Capitolo 3 — *è* un'applicazione lineare. Il prodotto di
matrici è la composizione di applicazioni: ecco perché il prodotto è "righe per colonne"."""),
    ("Definizioni", """\
• Un campo (field) K: un insieme con + e · che soddisfano C1–C10 (Q, R, C; anche {0,1}).
  I suoi elementi sono gli scalari (scalars). N e Z NON sono campi.
• Una matrice di tipo (m,n) (m×n matrix) su K; l'insieme è M_K(m,n). Elemento a_{i,j}:
  riga i, colonna j. Matrice quadrata (square matrix) di ordine n: M_K(n).
  Vettore riga (row vector) M_K(1,n) ≅ K^n, vettore colonna (column vector) M_K(m,1) ≅ K^m,
  matrice nulla (zero matrix) O, matrice identità (identity) I_n, matrice diagonale (diagonal)."""),
    ("Operazioni fra matrici (matrix operations)", """\
• Somma (sum) A + B: solo per matrici dello STESSO tipo, elemento per elemento.
• Prodotto per scalare (scalar product) kA: moltiplica ogni elemento per k.
• Trasposta (transpose) A^T ∈ M_K(n,m): (A^T)_{i,j} = a_{j,i}. A è simmetrica (symmetric) se A = A^T.
  (A^T)^T = A, (A+B)^T = A^T + B^T, (kA)^T = kA^T, (AB)^T = B^T A^T  ← l'ordine si inverte!
• Prodotto righe per colonne (row-by-column product): A ∈ M_K(m,p), B ∈ M_K(p,n),
     (AB)_{i,j} = a_{i,1}b_{1,j} + ... + a_{i,p}b_{p,j}   (riga i di A · colonna j di B)
  definito solo se #colonne di A = #righe di B; AB ha tante righe quante A e tante colonne quante B.
  Associativo, distributivo, A·I_n = A = I_m·A — ma NON commutativo: in generale AB ≠ BA,
  ed è possibile AB = O con A, B ≠ O. Quindi (A+B)² = A² + AB + BA + B² ≠ A² + 2AB + B².
• Potenze di una matrice quadrata: A⁰ = I_n, A^p = A^{p-1}·A."""),
]


def ex_lincomb(rng, data=None):
    m, n = (2, 3) if data else (rng.randint(2, 3), rng.randint(2, 3))
    A, B, a, b = data or (imat(rng, m, n), imat(rng, m, n), nz(rng, -3, 3), nz(rng, -3, 3))
    R = A.scale(a) + B.scale(b)
    prompt = named_many(("A", A), ("B", B)) + f"\n\nCalcola {fs(a)}A {'+' if b > 0 else '-'} {fs(abs(b))}B."
    sol = [hcat(f"{fs(a)}A = ", fm(A.scale(a))), hcat(f"{fs(b)}B = ", fm(B.scale(b))),
           "Somma elemento per elemento:", fm(R)]
    return mk("matrices", "lincomb", prompt,
              MatrixAns(R, mistakes=[(A + B, "Hai dimenticato gli scalari."),
                                     (A.scale(a) - B.scale(b), "Il segno del secondo coefficiente è sbagliato.")]),
              sol, A=A, B=B, a=a, b=b)


def ex_product(rng, data=None):
    if data:
        A, B = data
    else:
        m, p, n = rng.randint(2, 3), rng.randint(2, 3), rng.randint(2, 3)
        A, B = imat(rng, m, p, -3, 3), imat(rng, p, n, -3, 3)
    C = A * B
    prompt = named_many(("A", A), ("B", B)) + f"\n\nA ∈ M(" \
        f"{A.m},{A.n}), B ∈ M({B.m},{B.n}). Calcola il prodotto AB (righe per colonne)."
    sol = [f"AB è definito: A ha {A.n} colonne e B ha {B.m} righe; AB ∈ M({A.m},{B.n}).",
           "(AB)_{i,j} = (riga i di A)·(colonna j di B):"]
    for i in range(A.m):
        for j in range(B.n):
            terms = " + ".join(f"({fs(A[i, k])})({fs(B[k, j])})" for k in range(A.n))
            sol.append(f"  (AB)_{i + 1},{j + 1} = {terms} = {fs(C[i, j])}")
    sol.append(fm(C))
    mistakes = []
    if B.n == A.m and (B * A).shape == C.shape:
        mistakes.append((B * A, "Hai calcolato BA invece di AB: il prodotto non è commutativo."))
    if A.shape == B.shape:
        mistakes.append((Matrix([[A[i, j] * B[i, j] for j in range(A.n)] for i in range(A.m)]),
                         "Hai moltiplicato elemento per elemento: il prodotto è righe per colonne."))
    if C.shape[::-1] == C.shape:
        mistakes.append((C.T, "Hai ottenuto (AB)^T: hai usato le colonne di A con le righe di B."))
    return mk("matrices", "product", prompt, MatrixAns(C, mistakes=mistakes), sol, A=A, B=B)


def ex_product_type(rng, data=None):
    dims = [rng.randint(1, 4) for _ in range(4)]
    m, p, q, n = dims
    if rng.random() < 0.6:
        q = p
    defined = p == q
    opts = [f"AB ∈ M({m},{n})", f"AB ∈ M({n},{m})", f"AB ∈ M({p},{q})", "AB non è definito"]
    # remove duplicates while keeping the right one
    correct_txt = opts[0] if defined else opts[3]
    uniq = []
    for o in opts:
        if o not in uniq:
            uniq.append(o)
    rng.shuffle(uniq)
    c = uniq.index(correct_txt)
    why = {i: ("Il prodotto richiede #colonne(A) = #righe(B)." if o == "AB non è definito" or not defined else
               "AB ha tante righe quante A e tante colonne quante B.") for i, o in enumerate(uniq)}
    ans = ChoiceAns(uniq, c, why)
    prompt = f"A ∈ M_R({m},{p}), B ∈ M_R({q},{n}). Quale affermazione è vera?\n" + ans.render()
    sol = [f"AB è definito se e solo se il numero di colonne di A ({p}) è uguale al numero di righe di B ({q}).",
           (f"Qui {p} = {q}, quindi AB è definito e AB ∈ M({m},{n})." if defined else f"Qui {p} ≠ {q}: AB non è definito.")]
    return mk("matrices", "ptype", prompt, ans, sol, dims=(m, p, q, n))


def ex_square_of_sum(rng, data=None):
    while True:
        A, B = data or (imat(rng, 2, 2, -2, 2), imat(rng, 2, 2, -2, 2))
        if data or A * B != B * A:
            break
    S = (A + B) * (A + B)
    wrong = A * A + (A * B).scale(2) + B * B
    prompt = named_many(("A", A), ("B", B)) + "\n\nCalcola (A + B)²."
    sol = [hcat("A + B = ", fm(A + B)), hcat("(A + B)² = (A + B)(A + B) = ", fm(S)),
           hcat("Nota: A² + 2AB + B² = ", fm(wrong), "  è diverso, perché AB ≠ BA:"),
           hcat("AB = ", fm(A * B), "   BA = ", fm(B * A))]
    return mk("matrices", "sqsum", prompt,
              MatrixAns(S, mistakes=[(wrong, "Hai usato (A+B)² = A² + 2AB + B², che richiede AB = BA. "
                                             "Le matrici non commutano: (A+B)² = A² + AB + BA + B².")]),
              sol, A=A, B=B)


def ex_transpose_product(rng, data=None):
    A, B = data or (imat(rng, 2, 3, -3, 3), imat(rng, 3, 2, -3, 3))
    R = (A * B).T
    prompt = named_many(("A", A), ("B", B)) + "\n\nCalcola (AB)^T."
    sol = ["(AB)^T = B^T A^T (l'ordine si inverte). Direttamente:", hcat("AB = ", fm(A * B)),
           hcat("(AB)^T = ", fm(R))]
    return mk("matrices", "transp", prompt,
              MatrixAns(R, mistakes=[(A * B, "Hai dimenticato di trasporre."),
                                     ((A.T * B.T) if A.T.n == B.T.m and (A.T * B.T).shape == R.shape else A * B,
                                      "(AB)^T = B^T A^T, non A^T B^T.")]),
              sol, A=A, B=B)


MATRICES = Topic(
    "matrices", "§1.1", "Matrices and operations", "Matrici e operazioni fra matrici",
    "1 Matrici e sistemi lineari", ["vectors"], MATRICES_LESSON,
    [lambda: ex_product(None, (Matrix([[1, 3, 2], [0, 2, -4]]), Matrix([[-1, 1], [3, 0], [6, 0]]))),
     lambda: ex_square_of_sum(None, (Matrix([[1, 1], [0, 0]]), Matrix([[1, 0], [1, 0]])))],
    [Gen("lincomb", "aA + bB", ex_lincomb),
     Gen("product", "prodotto AB", ex_product, weight=2),
     Gen("ptype", "quando è definito AB?", ex_product_type),
     Gen("sqsum", "(A+B)² e non commutatività", ex_square_of_sum),
     Gen("transp", "(AB)^T", ex_transpose_product)],
)

# ================================================================== systems
SYSTEMS_LESSON = [
    ("Intuizione", """\
Un sistema lineare chiede: quali vettori x soddisfano tutte le equazioni insieme? L'eliminazione
di Gauss lo trasforma in un sistema equivalente (stesse soluzioni) "triangolare", risolubile
per sostituzione all'indietro (back-substitution). Primo obiettivo del corso: decidere se un
sistema ha soluzioni e descriverle tutte."""),
    ("Definizioni", """\
• Sistema lineare (linear system) Ax = b, A ∈ M_K(m,n) matrice dei coefficienti (coefficient
  matrix), b ∈ M_K(m,1) colonna dei termini noti (constants), x le incognite (unknowns).
  Matrice completa (augmented matrix) (A|b).
• Sol(A|b) = {s ∈ M_K(n,1) : As = b}. Risolubile (solvable) se Sol(A|b) ≠ ∅.
• Forma a scala (echelon form): ogni riga non nulla inizia con più zeri della precedente, e le
  righe nulle stanno in fondo. Il primo elemento non nullo di ogni riga è un pivot.
• Operazioni elementari sulle righe (elementary row operations) — non cambiano Sol:
    1. Ri ↔ Rj    2. Ri → kRi (k ≠ 0)    3. Ri → Ri + kRj.
  Scorciatoia usata nelle soluzioni per evitare frazioni: Ri → aRi + kRj (a ≠ 0) = mossa 2 poi mossa 3.
  (Moltiplica det per a — irrilevante per risolvere sistemi e calcolare ranghi.)"""),
    ("Metodo di eliminazione di Gauss (MEG — Gaussian elimination)", """\
Ripulisci le colonne una alla volta, da sinistra a destra:
  Passo 2: prendi la prima colonna non nulla j, porta in cima una riga con a_{i,j} ≠ 0 (pivot p1);
  Passo 3: per ogni riga l sotto, Rl → Rl - (b_{l,j}/p1)·R1, così sotto il pivot la colonna è 0;
  Passo 4: ricomincia sulla sottomatrice senza la prima riga.
La forma a scala ottenuta NON è unica. Gauss-Jordan poi rende ogni pivot uguale a 1 e annulla gli
elementi sopra i pivot (forma a scala ridotta, reduced echelon form).
Le variabili dei pivot sono dipendenti (dependent), le altre sono libere (free variables):
  Sol(A|b) = v_P + t1·w1 + ... (un parametro per ogni variabile libera)."""),
]


def _system_data(rng, kind=None):
    """A, b with integer-friendly elimination. kind ∈ unique / inf / none."""
    kind = kind or rng.choice(["unique", "unique", "inf", "inf", "none"])
    m = rng.choice([2, 3, 3, 4]) if kind != "unique" else rng.choice([2, 3, 3])
    n = m if kind == "unique" else rng.choice([m, m + 1]) if kind == "inf" else m
    if kind == "unique":
        A = unimodular(rng, n) if rng.random() < 0.7 else invertible(rng, n, (1, -1, 2, -2, 3))
        x0 = ivec(rng, n, -3, 3, nonzero=False)
        return A, A.apply(x0), kind
    r = rng.randint(1, min(m, n) - 1) if min(m, n) > 1 else 1
    if kind == "inf" and n > m:
        r = rng.randint(max(1, m - 1), m)
    A = rank_r(rng, m, n, r)
    x0 = ivec(rng, n, -2, 2, nonzero=False)
    b = A.apply(x0)
    if kind == "none":
        while True:
            b2 = list(b)
            i = rng.randrange(m)
            b2[i] += nz(rng, -3, 3)
            if rank(A.hstack(Matrix.col_vector(b2))) > rank(A):
                return A, b2, kind
    return A, b, kind


def ex_solve(rng, data=None):
    if data:
        A, b = data
    else:
        A, b, _ = _system_data(rng)
    sol = solve(A, b)
    names = var_names(A.n)
    prompt = ("Risolvi il sistema lineare con il MEG:\n" + indent(fsys(A, b, names), 3)
              + f"\nIncognite ({', '.join(names)}). Scrivi 'nessuna', un vettore, oppure (v_P) + t(w1) + s(w2)...")
    ans = AffineAns(sol.particular, sol.basis, A.n)
    return mk("systems", "solve", prompt, ans, sol.steps, A=A, b=b)


def ex_echelon(rng, data=None):
    m, n = rng.randint(2, 4), rng.randint(3, 4)
    U = row_reduce(rank_r(rng, m, n, rng.randint(1, min(m, n)))).result
    is_ech = True
    if rng.random() < 0.55:
        rows = [list(r) for r in U.rows]
        choice = rng.choice(["swap", "below", "zerotop"])
        if choice == "swap" and m >= 2:
            i = rng.randrange(m - 1)
            rows[i], rows[i + 1] = rows[i + 1], rows[i]
        elif choice == "below":
            i = rng.randrange(1, m)
            j = next((c for c in range(n) if rows[i - 1][c] != 0), 0)
            rows[i][j] = nz(rng, -3, 3)
        else:
            rows = [[0] * n] + rows[:-1]
        M = Matrix(rows)
        is_ech = _is_echelon(M)
    else:
        M = U
    prompt = named("M", M) + "\n\nM è in forma a scala (echelon form)?"
    sol = (["Sì: ogni riga non nulla inizia con più zeri della precedente e le righe nulle stanno in fondo.",
            "Pivot: " + ", ".join(fs(M[i, j]) for i, j in _pivots(M))]
           if is_ech else [_why_not_echelon(M)])
    return mk("systems", "echelon", prompt, YesNoAns(is_ech, sol[0]), sol, M=M)


def _leading(row):
    return next((j for j, x in enumerate(row) if x != 0), None)


def _is_echelon(M: Matrix) -> bool:
    prev = -1
    seen_zero = False
    for r in M.rows:
        lead = _leading(r)
        if lead is None:
            seen_zero = True
            continue
        if seen_zero or lead <= prev:
            return False
        prev = lead
    return True


def _pivots(M):
    return [(i, _leading(r)) for i, r in enumerate(M.rows) if _leading(r) is not None]


def _why_not_echelon(M: Matrix) -> str:
    prev = -1
    zero_row = None
    for i, r in enumerate(M.rows):
        lead = _leading(r)
        if lead is None:
            zero_row = zero_row if zero_row is not None else i
            continue
        if zero_row is not None:
            return f"No: la riga {zero_row + 1} è nulla ma la riga {i + 1} sotto di essa no (le righe nulle vanno in fondo)."
        if lead <= prev:
            return f"No: la riga {i + 1} non inizia con più zeri della riga {i} (il suo primo elemento non nullo è nella colonna {lead + 1})."
        prev = lead
    return "?"


def ex_free_vars(rng, data=None):
    A, b, _ = _system_data(rng, rng.choice(["inf", "unique"]))
    s = solve(A, b)
    prompt = "Quante variabili libere (free variables) ha questo sistema?\n" + indent(fsys(A, b), 3)
    return mk("systems", "free", prompt,
              IntAns(A.n - s.rank_A, mistakes=[(s.rank_A, "Questo è il numero di pivot (variabili dipendenti) = rg(A); le libere sono n - rg(A).")]),
              s.steps, A=A, b=b)


SYSTEMS = Topic(
    "systems", "§1.2–1.2.2", "Linear systems and Gaussian elimination",
    "Sistemi lineari, matrici a scala, metodo di eliminazione di Gauss (MEG)",
    "1 Matrici e sistemi lineari", ["matrices"], SYSTEMS_LESSON,
    [lambda: ex_solve(None, (Matrix([[0, -3, -5], [2, -4, 2], [1, -1, 3]]), [1, 6, 5])),
     lambda: ex_solve(None, (Matrix([[2, -6, 2, 2], [-3, 9, 0, 3]]), [6, -9]))],
    [Gen("solve", "risolvi Ax = b", ex_solve, exam=True, weight=3),
     Gen("echelon", "è in forma a scala?", ex_echelon),
     Gen("free", "numero di variabili libere", ex_free_vars)],
)

# ================================================================== rank & Rouché-Capelli
RANK_LESSON = [
    ("Intuizione", """\
Il rango conta quante equazioni sono "davvero diverse" — quanti pivot sopravvivono
all'eliminazione. Decide tutto di un sistema."""),
    ("Definizioni e teoremi", """\
• Rango (rank) rg(A): numero di pivot di una forma a scala di A (= numero di righe non nulle).
  Non dipende dalla riduzione; 0 ≤ rg(A) ≤ min{m, n}; le operazioni di riga lo conservano.
• Teorema di Rouché-Capelli (1.12): Ax = b è risolubile ⇔ rg(A) = rg(A|b). Se rg(A) = rg(A|b) = r
  le soluzioni dipendono da n - r parametri; soluzione unica ⇔ rg(A) = rg(A|b) = n.
• Sistema omogeneo (homogeneous system) Ax = 0: ha sempre la soluzione banale (trivial solution) 0.
• Teorema di struttura (1.14): Sol(A|b) = v_P + Sol(A|0) per qualsiasi soluzione particolare v_P.
• Lemma 1.15: se m < n la soluzione non è mai unica.  Teorema di Cramer (1.16): A quadrata,
  rg(A) = n ⇔ Ax = b ha un'unica soluzione per un (quindi per ogni) b.
• Teorema degli orlati (1.29, bordered minors): rg(A) = r ⇔ esiste un minore r×r ≠ 0 e ogni
  minore (r+1)×(r+1) che lo "orla" è 0."""),
    ("Sistemi con un parametro", """\
Riduci (A|b) trattando il parametro come un numero, e tieni d'occhio gli elementi che ne dipendono.
Esempio delle dispense: l'ultima riga diventa (0 0 0 0 | 5 + α): risolubile se e solo se α = -5."""),
]


def ex_rank(rng, data=None):
    A = data or rank_r(rng, rng.randint(3, 4), rng.randint(3, 4), rng.randint(1, 3))
    red = row_reduce(A)
    r = red.rank
    prompt = named("A", A) + "\n\nCalcola rg(A)."
    sol = ["Eliminazione di Gauss (MEG):"] + red.steps + [f"{r} pivot ⇒ rg(A) = {r}."]
    mistakes = [(r - 1, "Un pivot in meno: una riga si è annullata per un errore di calcolo? Una riga si annulla solo se è "
                         "combinazione delle altre."),
                (r + 1, "Un pivot in più: una delle tue righe doveva annullarsi (è combinazione delle altre)."),
                (A.m, "Questo è il numero di righe; le righe dipendenti si annullano nella forma a scala.")]
    return mk("rank", "rank", prompt, IntAns(r, mistakes=[m for m in mistakes if m[0] != r]), sol, A=A)


def ex_rouche_b(rng, data=None):
    """b depends on α (notes p.18): solvable iff α = α0."""
    m, n = 3, rng.choice([3, 4])
    A = rank_r(rng, m, n, 2)
    x0 = ivec(rng, n, -2, 2, nonzero=False)
    b = A.apply(x0)
    a0 = nz(rng, -6, 6)
    # find a row i such that removing it keeps rank 2; put α there: b_i = b_i - a0 + α
    for i in range(m):
        rest = Matrix([A.row(k) for k in range(m) if k != i])
        if rank(rest) == 2:
            break
    names = var_names(n)
    shown_b = [fs(b[k]) if k != i else (f"{fs(b[k] - a0)} + α" if b[k] - a0 else "α") for k in range(m)]
    lines = [f"{_lhs(A, k, names)} = {shown_b[k]}" for k in range(m)]
    prompt = ("Per quale valore del parametro α ∈ R il sistema è risolubile?\n"
              + "\n".join("   " + s for s in lines))
    sol_steps = [f"La riga {i + 1} è combinazione delle altre righe (rg(A) = 2). Riducendo (A|b), "
                 f"quella riga diventa (0 ... 0 | α - ({fs(a0)})).",
                 f"Rouché-Capelli: risolubile ⇔ rg(A|b) = rg(A) = 2 ⇔ α - ({fs(a0)}) = 0, cioè α = {fs(a0)}.",
                 f"Per α = {fs(a0)} le soluzioni dipendono da n - rg(A) = {n} - 2 = {n - 2} parametri."]
    red = row_reduce(A.hstack(Matrix.col_vector(b)), ncols=n, aug=n)
    sol_steps += ["Verifica con α = " + fs(a0) + ":"] + red.steps
    return mk("rank", "rouche_b", prompt,
              [("α", ScalarAns(a0, mistakes=[(-a0, "Segno: l'ultimo elemento è α - α0, si annulla per α = α0.")])),
               ("numero di parametri liberi per quel valore di α", IntAns(n - 2))],
              sol_steps, A=A, b=b, row=i, alpha0=a0)


def _lhs(A, k, names):
    from ..core.fmt import flin
    return flin(A.row(k), names)


def ex_rouche_k(rng, data=None):
    """A_k = A0 + k·E_ij: unique solution iff k ≠ k0; at k0 none or infinitely many."""
    for _ in range(4000):
        A0 = imat(rng, 3, 3, -3, 3)
        i, j = rng.randrange(3), rng.randrange(3)
        C = (-1) ** (i + j) * det(A0.minor(i, j))
        if C == 0:
            continue
        d0 = det(A0)
        if d0 % C:
            continue
        k0 = -d0 / C
        if abs(k0) > 5 or k0 == 0:
            continue
        Ak0 = Matrix([[A0[r, c] + (k0 if (r, c) == (i, j) else 0) for c in range(3)] for r in range(3)])
        if rank(Ak0) != 2:
            continue
        b = ivec(rng, 3, -4, 4)
        if rng.random() < 0.5:  # make it solvable at k0
            b = Ak0.apply(ivec(rng, 3, -2, 2))
        break
    rA = rank(Ak0)
    rAb = rank(Ak0.hstack(Matrix.col_vector(b)))
    names = ["x", "y", "z"]
    rows = []
    for r in range(3):
        s = ""
        for c in range(3):
            if (r, c) == (i, j):
                base = A0[r, c]
                term = f"(k {'+' if base >= 0 else '-'} {fs(abs(base))}){names[c]}" if base else f"k{names[c]}"
                s += (" + " if s else "") + term
            elif A0[r, c]:
                a = A0[r, c]
                coef = "" if abs(a) == 1 else fs(abs(a))
                if s:
                    s += (" - " if a < 0 else " + ") + coef + names[c]
                else:
                    s = ("-" if a < 0 else "") + coef + names[c]
        rows.append(f"{s} = {fs(b[r])}")
    prompt = ("Considera il sistema dipendente da k ∈ R:\n" + "\n".join("   " + s for s in rows) +
              "\n(1) Per quale k NON ha un'unica soluzione?\n(2) Per quel k, che cosa succede?")
    opts = ["nessuna soluzione", "infinite soluzioni (∞^1)", "infinite soluzioni (∞^2)"]
    correct = 0 if rAb > rA else 1
    sol = [f"Sistema quadrato: soluzione unica ⇔ det(A_k) ≠ 0 (Cramer + Teorema 1.28).",
           f"Sviluppando lungo l'elemento ({i + 1},{j + 1}) che contiene k: det(A_k) = {fs(d0)} + k·({fs(C)}).",
           f"det(A_k) = 0 ⇔ k = {fs(k0)}.",
           f"Per k = {fs(k0)}: rg(A) = {rA}, rg(A|b) = {rAb} ⇒ " +
           ("nessuna soluzione (Rouché-Capelli)." if rAb > rA else f"∞^{3 - rA} soluzioni.")]
    red = row_reduce(Ak0.hstack(Matrix.col_vector(b)), ncols=3, aug=3)
    sol += red.steps
    return mk("rank", "rouche_k", prompt,
              [("(1) k", ScalarAns(k0)), ("(2)", ChoiceAns(opts, correct))],
              sol, A0=A0, ij=(i, j), b=b, k0=k0)


RANK = Topic(
    "rank", "§1.2.3", "Rank and the Rouché-Capelli theorem",
    "Rango, Teorema di Rouché-Capelli e Teorema di struttura", "1 Matrici e sistemi lineari",
    ["systems"], RANK_LESSON,
    [lambda: ex_rank(None, Matrix([[1, 2, 3], [4, 5, 6], [7, 8, 9]]))],
    [Gen("rank", "rango di una matrice", ex_rank, weight=2),
     Gen("rouche_b", "parametro nei termini noti", ex_rouche_b, exam=True),
     Gen("rouche_k", "parametro nei coefficienti", ex_rouche_k, exam=True)],
)

# ================================================================== inverse
INVERSE_LESSON = [
    ("Intuizione", """\
A^-1 "disfa" A, come 1/k disfa k. Non ogni matrice non nulla si può disfare: se A schiaccia
qualche vettore su 0, niente può riportarlo indietro."""),
    ("Definizione e teorema", """\
• A ∈ M_K(n) è invertibile (invertible) se ∃B con AB = BA = I_n; B = A^-1 (matrice inversa, inverse) è unica.
  Le matrici non quadrate non sono mai invertibili.
• Teorema 1.18/1.28: A invertibile ⇔ rg(A) = n ⇔ Ax = b ha un'unica soluzione ∀b ⇔ det(A) ≠ 0.
• (AB)^-1 = B^-1 A^-1,   (A^T)^-1 = (A^-1)^T."""),
    ("Come calcolarla", """\
Risolvi gli n sistemi AX = I_n tutti insieme con Gauss-Jordan su (A | I_n):
   (A | I_n) → (I_n | B)  ⇒ A^-1 = B;   se a sinistra compare una riga nulla, A NON è invertibile.
Per 2×2: (a b; c d)^-1 = 1/(ad - bc) · (d -b; -c a). Verifica sempre che AB = I."""),
]


def ex_inverse(rng, data=None):
    A = data or invertible(rng, rng.choice([2, 3, 3]))
    inv, steps = inverse_steps(A)
    n = A.n
    mistakes = [(inv.T, "Hai ottenuto la trasposta di A^-1."),
                (inv.scale(det(A)), "Hai dimenticato di dividere per det(A).")]
    prompt = named("A", A) + "\n\nCalcola A^-1."
    return mk("inverse", "inverse", prompt, MatrixAns(inv, mistakes=mistakes),
              steps + ["Verifica: A·A^-1 = I."], A=A)


def ex_invertible(rng, data=None):
    n = rng.choice([2, 3])
    if rng.random() < 0.5:
        A = rank_r(rng, n, n, n - 1, bound=6)
    else:
        A = invertible(rng, n, (1, -1, 2, -2, 3, -3, 4, 5))
    d = det(A)
    prompt = named("A", A) + "\n\nA è invertibile?"
    sol = det_steps(A) + [f"det(A) = {fs(d)} " + ("≠ 0 ⇒ A è invertibile." if d else "= 0 ⇒ A NON è invertibile (rg(A) < n).")]
    return mk("inverse", "invertible", prompt, YesNoAns(d != 0, sol[-1]), sol, A=A)


INVERSE = Topic(
    "inverse", "§1.2.4", "Inverse matrix", "Matrice inversa", "1 Matrici e sistemi lineari",
    ["rank"], INVERSE_LESSON,
    [lambda: ex_inverse(None, Matrix([[1, 2], [3, 4]])),
     lambda: ex_inverse(None, Matrix([[1, 0, 1], [2, 1, 6], [3, 0, 2]]))],
    [Gen("inverse", "calcola A^-1", ex_inverse, exam=True, weight=2),
     Gen("invertible", "A è invertibile?", ex_invertible)],
)

# ================================================================== determinant
DET_LESSON = [
    ("Intuizione", """\
det(A) è l'area con segno (n = 2) o il volume con segno (n = 3) del parallelogramma /
parallelepipedo generato dalle colonne di A. Volume 0 significa che le colonne sono "piatte"
(dipendenti): esattamente il caso non invertibile."""),
    ("Definizione (Definizione 1.20)", """\
det: M_K(n) → K, ricorsivamente: det(a) = a;  per n ≥ 2, espansione di Laplace (Laplace expansion)
lungo una riga i:   det(A) = Σ_j (-1)^{i+j} a_{i,j} det(Â_{i,j}),
Â_{i,j} = A senza la riga i e la colonna j. Non dipende dalla riga scelta, e
det(A) = det(A^T), quindi si può sviluppare anche lungo una colonna. Scegli la linea con più zeri!
  2×2: det(a b; c d) = ad - bc.     A triangolare (triangular): det = a11·a22···ann."""),
    ("Proprietà", """\
• Operazioni di riga: Ri ↔ Rj cambia il segno; Ri → kRi moltiplica det per k;
  Ri → Ri + kRj non cambia det.  Quindi det(λA) = λ^n det(A).
• Multilineare (multilinear) e alternante (alternating) nelle colonne.
• Formula di Binet: det(AB) = det(A)·det(B);  det(A^-1) = 1/det(A).
• A invertibile ⇔ det(A) ≠ 0 (Teorema 1.28)."""),
]


def _sparse_matrix(rng, n):
    while True:
        A = imat(rng, n, n, -3, 3)
        rows = [list(r) for r in A.rows]
        z = n * n // 3
        for _ in range(z):
            rows[rng.randrange(n)][rng.randrange(n)] = 0
        M = Matrix(rows)
        if det(M) != 0 or rng.random() < 0.15:
            return M


def ex_det(rng, data=None):
    A = data or _sparse_matrix(rng, rng.choice([3, 3, 4]))
    d = det(A)
    no_sign = sum(A[0, j] * det(A.minor(0, j)) for j in range(A.n)) if A.n > 1 else d
    mistakes = [(no_sign, "Hai dimenticato i segni (-1)^(i+j) nello sviluppo di Laplace (schema + - + ...).")] if no_sign != d else []
    prompt = named("A", A) + "\n\nCalcola det(A)."
    return mk("determinant", "det", prompt, ScalarAns(d, mistakes=mistakes), det_steps(A), A=A)


def ex_det_rowops(rng, data=None):
    n = rng.choice([3, 4])
    d = nz(rng, -6, 6)
    ops, factor, texts = [], Fraction(1), []
    for _ in range(rng.randint(2, 3)):
        kind = rng.choice(["swap", "scale", "add"])
        i, j = rng.sample(range(1, n + 1), 2)
        if kind == "swap":
            factor *= -1
            texts.append(f"R{i} ↔ R{j}")
        elif kind == "scale":
            k = nz(rng, -3, 3)
            factor *= k
            texts.append(f"R{i} → {fs(k)}R{i}")
        else:
            k = nz(rng, -3, 3)
            texts.append(f"R{i} → R{i} {'+' if k > 0 else '-'} {'' if abs(k) == 1 else fs(abs(k))}R{j}")
    res = factor * d
    prompt = (f"A ∈ M_R({n}) ha det(A) = {fs(d)}. La matrice B si ottiene da A con le operazioni di riga\n"
              f"   {',  '.join(texts)}   (in quest'ordine). Calcola det(B).")
    sol = ["Ri ↔ Rj: det cambia segno;  Ri → kRi: det viene moltiplicato per k;  Ri → Ri + kRj: det invariato."]
    sol.append(f"det(B) = {fs(factor)}·det(A) = {fs(res)}")
    return mk("determinant", "rowops", prompt, ScalarAns(res), sol, d=d, factor=factor, texts=texts)


def ex_det_binet(rng, data=None):
    n = rng.choice([2, 3, 4])
    dA, dB = (data or (nz(rng, -3, 3), nz(rng, -3, 3)))
    lam = rng.choice([2, -1, 3, Fraction(1, 2), -2])
    p, q = rng.randint(1, 3), rng.choice([-2, -1, 1, 2])
    tr = rng.random() < 0.5
    val = Fraction(lam) ** n * Fraction(dA) ** p * Fraction(dB) ** q * (Fraction(dA) if tr else 1)
    pw = lambda X, e: X if e == 1 else f"{X}^{e}" if e > 0 else f"{X}^({e})"
    expr = f"{fs(lam) if Fraction(lam).denominator == 1 else '(' + fs(lam) + ')'}·{pw('A', p)}·{pw('B', q)}" + ("·A^T" if tr else "")
    prompt = (f"A, B ∈ M_R({n}) sono invertibili con det(A) = {dA}, det(B) = {dB}.\n"
              f"Calcola det({expr}).")
    wrong = Fraction(lam) * Fraction(dA) ** p * Fraction(dB) ** q * (Fraction(dA) if tr else 1)
    sol = ["Binet: det(XY) = det(X)det(Y);  det(B^q) = det(B)^q (anche per q < 0);  det(A^T) = det(A);",
           f"det(λX) = λ^n det(X) con n = {n}.",
           f"= ({fs(lam)})^{n} · ({dA})^{p} · ({dB})^{q}" + (f" · ({dA})" if tr else "") + f" = {fs(val)}"]
    return mk("determinant", "binet", prompt,
              ScalarAns(val, mistakes=[(wrong, f"det(λA) = λ^n det(A): lo scalare va elevato alla n = {n}.")]),
              sol, dA=dA, dB=dB, lam=Fraction(lam), p=p, q=q, tr=tr, n=n)


DETERMINANT = Topic(
    "determinant", "§1.3", "Determinant", "Determinante", "1 Matrici e sistemi lineari",
    ["inverse"], DET_LESSON,
    [lambda: ex_det(None, Matrix([[4, 0, 3], [1, 2, 0], [7, 3, 0]])),
     lambda: ex_det(None, Matrix([[0, 0, -3, 5], [1, 8, 6, 7], [2, 0, 4, 7], [3, 0, 6, 9]]))],
    [Gen("det", "det con lo sviluppo di Laplace", ex_det, exam=True, weight=3),
     Gen("rowops", "det e operazioni di riga", ex_det_rowops),
     Gen("binet", "Binet e det(λA)", ex_det_binet)],
)

TOPICS = [MATRICES, SYSTEMS, RANK, INVERSE, DETERMINANT]
