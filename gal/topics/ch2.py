"""Capitolo 2 — Spazi vettoriali."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import flin, fm, fparam, fs, fsys, fv, fvs, hcat, indent, named, var_names
from ..core.gauss import (column_space_basis, det, in_span, kernel_basis, rank, row_reduce,
                          same_span, solve, span_rank)
from ..core.geom import (cartesian_from_param, line_line_position, line_plane_position,
                         plane_plane_position)
from ..core.matrix import Matrix, vadd, vec, vscale, vsub
from ..core.parse import ParseError, parse_vector
from ..core.poly import Poly
from ..exercise import (Answer, Check, ChoiceAns, EquationsAns, IntAns, ScalarAns, SpanAns,
                        VectorAns, YesNoAns, mk)
from .base import Gen, Topic
from .rand import imat, invertible, ivec, nz, rank_r, unimodular

XYZ = ["x", "y", "z"]
XYZW = ["x", "y", "z", "w"]


def _cols(vs) -> str:
    return fm(Matrix.from_cols(vs))


# ================================================================== spaces & subspaces
SPACES_LESSON = [
    ("Intuizione", """\
Uno spazio vettoriale è un qualsiasi insieme in cui si possono sommare gli elementi e
moltiplicarli per scalari con le regole solite: frecce, n-uple, matrici, polinomi, funzioni...
Un sottospazio è un sottoinsieme "piatto" che passa per l'origine ed è chiuso rispetto a queste
operazioni — in R³: {0}, le rette per 0, i piani per 0, R³ stesso."""),
    ("Definizioni", """\
• Spazio vettoriale (vector space) su K (Definizione 2.1): un insieme V con somma e prodotto per
  scalari che soddisfano SV1–SV8 (associatività, commutatività, elemento neutro 0, opposto,
  (cd)v = c(dv), 1·v = v, due proprietà distributive). Elementi: vettori. Esempi: K^n, M_K(m,n),
  K[t], C⁰(R), Sol(A|0). Conseguenze: 0 è unico, 0·v = 0, λ·0 = 0, λv = 0 ⇒ λ = 0 oppure v = 0.
• Sottospazio vettoriale (subspace) W ⊂ V (si scrive W ◁ V, Definizione 2.2):
    S1) 0 ∈ W;   S2) w1 + w2 ∈ W (chiuso rispetto alla somma);   S3) λw ∈ W.
• Esempi: {0}, V, K[t]≤d ◁ K[t], C¹(R) ◁ C⁰(R), Sol(A|0) ◁ K^n.
  NON sono sottospazi: Sol(A|b) con b ≠ 0 (0 ∉, è un sottospazio affine), {x ≥ 0, y ≥ 0},
  {xy ≥ 0} (non chiuso rispetto alla somma)."""),
    ("Test rapido", """\
1) 0 sta in W? Se no → non è un sottospazio.  2) Le condizioni sono lineari e omogenee
(ogni termine ha grado esattamente 1, niente costanti)? Allora sì. Prodotti di coordinate,
quadrati, disuguaglianze, det(A) = 0 di solito violano S2 o S3: trova un controesempio."""),
]


def _subspace_case(rng):
    a, b, c = nz(rng, -4, 4), nz(rng, -4, 4), nz(rng, -4, 4)
    d = nz(rng, -5, 5)
    lin = flin([a, b, c], XYZ)
    cases = [
        (f"W = {{(x,y,z)^T ∈ R³ | {lin} = 0}}", True,
         "Sì: è Sol(A|0) di un sistema lineare omogeneo, sempre un sottospazio."),
        (f"W = {{(x,y,z)^T ∈ R³ | {lin} = {d}}}", False,
         f"No: 0 ∉ W perché {a}·0 + {b}·0 + {c}·0 = 0 ≠ {d} (S1 non vale). È un sottospazio affine."),
        ("W = {(x,y,z)^T ∈ R³ | xy = 0}", False,
         "No: (1,0,0) e (0,1,0) stanno in W ma la loro somma (1,1,0) no (S2 non vale)."),
        ("W = {(x,y,z)^T ∈ R³ | x ≥ 0}", False,
         "No: (1,0,0) ∈ W ma (-1)·(1,0,0) ∉ W (S3 non vale)."),
        (f"W = {{(x,y,z)^T ∈ R³ | x = {fs(a)}y², z = 0}}" if a else "", False,
         "No: la condizione non è lineare; es. (a,1,0) ∈ W ma 2·(a,1,0) = (2a,2,0) ∉ W."),
        (f"W = Span({fv(ivec(rng, 3))}, {fv(ivec(rng, 3))})", True,
         "Sì: uno Span è sempre un sottospazio (Proposizione 2.4)."),
        ("W = {p(t) ∈ R[t]≤2 | p(1) = 0}", True,
         "Sì: p(1) = 0 e q(1) = 0 ⇒ (p+q)(1) = 0 e (λp)(1) = 0; il polinomio nullo sta in W."),
        ("W = {p(t) ∈ R[t]≤2 | p(0) = 1}", False,
         "No: il polinomio nullo ha p(0) = 0 ≠ 1."),
        ("W = {A ∈ M_R(2) | A = A^T} (matrici simmetriche)", True,
         "Sì: O è simmetrica, (A+B)^T = A^T + B^T = A + B, (λA)^T = λA."),
        ("W = {A ∈ M_R(2) | det(A) = 0}", False,
         "No: diag(1,0) e diag(0,1) hanno det 0, la loro somma I₂ ha det 1 (S2 non vale)."),
        ("W = {A ∈ M_R(2) | tr(A) = 0}", True,
         "Sì: la traccia è lineare, quindi W = ker(tr) è un sottospazio."),
        (f"W = {{(x,y)^T ∈ R² | {flin([a, b], ['x', 'y'])} = 0}} ∪ {{(x,y)^T | x = y}}", False,
         "No: l'unione di due rette diverse non è chiusa rispetto alla somma (Osservazione p.41)."),
    ]
    return rng.choice([c for c in cases if c[0]])


def ex_subspace(rng, data=None):
    text, ok, why = data or _subspace_case(rng)
    prompt = f"{text}\nW è un sottospazio vettoriale (vector subspace)?"
    return mk("vector_spaces", "subspace", prompt, YesNoAns(ok, why), [why], text=text, ok=ok)


VECTOR_SPACES = Topic(
    "vector_spaces", "§2.1–2.2", "Vector spaces and subspaces", "Spazi vettoriali e sottospazi vettoriali",
    "2 Spazi vettoriali", ["matrices"], SPACES_LESSON,
    [lambda: ex_subspace(None, ("W = {(x,y,z)^T ∈ R³ | x + 2y - z = 1}", False,
                                "No: 0 ∉ W, perché 0 + 0 - 0 ≠ 1. È un sottospazio affine (§2.7)."))],
    [Gen("subspace", "W è un sottospazio?", ex_subspace)],
)

# ================================================================== span & independence
SPAN_LESSON = [
    ("Intuizione", """\
Span = tutto ciò che puoi raggiungere con i vettori dati. Linearmente indipendenti = nessuno è
superfluo: nessun vettore si può ottenere usando gli altri."""),
    ("Definizioni", """\
• Combinazione lineare (linear combination) di v1..vn: λ1v1 + ... + λnvn.  Span(v1,...,vn) =
  l'insieme di tutte le combinazioni; è un sottospazio (Prop. 2.4).
• {v1..vn} genera V (insieme di generatori, spanning set) se Span(v1..vn) = V.
• Linearmente indipendenti (linearly independent): λ1v1 + ... + λnvn = 0 ⇒ λ1 = ... = λn = 0.
  Altrimenti linearmente dipendenti (linearly dependent).
• Lemma di scarto/aggiunta (2.7): dipendenti ⇔ un vettore è combinazione degli altri;
  se v1..vn sono indipendenti, v1..vn,v_{n+1} sono dipendenti ⇔ v_{n+1} ∈ Span(v1..vn).
• Lemma di Steinitz (2.8): #vettori indipendenti ≤ #generatori."""),
    ("Tutto è un sistema lineare", """\
In K^m metti i vettori come COLONNE di A = (c1|...|cp): allora λ1c1 + ... + λpcp = A·λ.
• b ∈ Span(c1..cp) ⇔ Ax = b è risolubile ⇔ rg(A) = rg(A|b).
• c1..cp indipendenti ⇔ Aλ = 0 ha solo λ = 0 ⇔ rg(A) = p.
• c1..cp generano K^m ⇔ rg(A) = m.  (Quindi servono almeno m generatori, al più m indipendenti.)
Per polinomi o matrici usa le loro coordinate rispetto alla base canonica."""),
]


def _indep(rng, n, k):
    while True:
        vs = [ivec(rng, n, -3, 3) for _ in range(k)]
        if span_rank(vs) == k:
            return vs


def ex_combination(rng, data=None):
    if data:
        vs, b = data
        lam = None
    else:
        n, k = rng.choice([(3, 2), (3, 3), (4, 2), (4, 3)])
        vs = _indep(rng, n, k) if k < n else [list(c) for c in unimodular(rng, n).cols()][:k]
        lam = ivec(rng, k, -3, 3)
        b = [sum(l * v[i] for l, v in zip(lam, vs)) for i in range(n)]
    A = Matrix.from_cols(vs)
    sol = solve(A, b, [f"λ{i + 1}" for i in range(len(vs))])
    lam = sol.particular
    prompt = (f"Scrivi b = {fv(b)} come combinazione lineare λ1v1 + ... di\n   "
              + ",  ".join(f"v{i + 1} = {fv(v)}" for i, v in enumerate(vs))
              + "\nRispondi con il vettore dei coefficienti (λ1, ..., λk).")
    steps = ["Metti v1, ..., vk come colonne di A e risolvi A·λ = b:"] + sol.steps
    return mk("span_independence", "combination", prompt, VectorAns(lam), steps, vs=vs, b=b)


def ex_in_span(rng, data=None):
    n = rng.choice([3, 4])
    vs = _indep(rng, n, 2)
    if rng.random() < 0.5:
        b = vadd(vscale(nz(rng, -2, 2), vs[0]), vscale(nz(rng, -2, 2), vs[1]))
    else:
        b = ivec(rng, n, -4, 4)
    inside = in_span(b, vs)
    A = Matrix.from_cols(vs)
    sol = solve(A, b, ["λ1", "λ2"])
    prompt = f"b = {fv(b)} appartiene a Span({fv(vs[0])}, {fv(vs[1])})?"
    steps = ["b ∈ Span(c1, c2) ⇔ il sistema (c1|c2)·λ = b è risolubile:"] + sol.steps
    return mk("span_independence", "in_span", prompt, YesNoAns(inside, steps[-1]), steps, vs=vs, b=b)


def ex_independent(rng, data=None):
    n = rng.choice([3, 4])
    k = rng.choice([2, 3, 3]) if n == 3 else rng.choice([3, 4])
    if rng.random() < 0.5:
        vs = _indep(rng, n, k)
    else:
        base = _indep(rng, n, k - 1)
        coeffs = [nz(rng, -2, 2) for _ in base]
        extra = [sum(c * v[i] for c, v in zip(coeffs, base)) for i in range(n)]
        vs = base + [extra]
        rng.shuffle(vs)
    A = Matrix.from_cols(vs)
    red = row_reduce(A)
    r = red.rank
    prompt = "Questi vettori sono linearmente indipendenti?\n   " + ",  ".join(f"v{i + 1} = {fv(v)}" for i, v in enumerate(vs))
    steps = ["Sono indipendenti ⇔ rg(v1|...|vk) = k. Riduci la matrice che ha i vettori come colonne:",
             indent(_cols(vs))] + red.steps + [
        f"rg = {r} {'=' if r == k else '<'} k = {k} ⇒ " + ("indipendenti." if r == k else "dipendenti.")]
    return mk("span_independence", "independent", prompt, YesNoAns(r == k, steps[-1]), steps, vs=vs)


def ex_dependence(rng, data=None):
    n = rng.choice([3, 4])
    base = _indep(rng, n, 2)
    a, b = nz(rng, -3, 3), nz(rng, -3, 3)
    third = vadd(vscale(a, base[0]), vscale(b, base[1]))
    vs = base + [third]
    rng.shuffle(vs)
    A = Matrix.from_cols(vs)
    K = kernel_basis(A)
    sol = solve(A, [0] * n, ["λ1", "λ2", "λ3"])
    prompt = ("I vettori\n   " + ",  ".join(f"v{i + 1} = {fv(v)}" for i, v in enumerate(vs)) +
              "\nsono linearmente dipendenti. Trova (λ1, λ2, λ3) ≠ 0 con λ1v1 + λ2v2 + λ3v3 = 0.")
    steps = ["Risolvi il sistema omogeneo (v1|v2|v3)·λ = 0:"] + sol.steps + [
        f"Per esempio λ = {fv(K[0])}: " + " + ".join(f"({fs(l)})v{i + 1}" for i, l in enumerate(K[0])) + " = 0."]
    return mk("span_independence", "dependence", prompt, VectorAns(K[0], up_to_scalar=True), steps, vs=vs)


def ex_generators(rng, data=None):
    k = rng.choice([3, 4])
    if rng.random() < 0.5:
        vs = [list(c) for c in unimodular(rng, 3).cols()]
        if k == 4:
            vs.append(ivec(rng, 3, -2, 2))
    else:
        vs = [list(c) for c in rank_r(rng, 3, k, 2).cols()]
    rng.shuffle(vs)
    r = span_rank(vs)
    prompt = "Questi vettori generano R³?\n   " + ",  ".join(fv(v) for v in vs)
    red = row_reduce(Matrix.from_cols(vs))
    steps = ["Generano R³ ⇔ (v1|...|vk)x = b è risolubile per ogni b ⇔ rg = 3."] + red.steps + [
        f"rg = {r} ⇒ " + ("generano R³." if r == 3 else "NON generano R³.")]
    return mk("span_independence", "generators", prompt, YesNoAns(r == 3, steps[-1]), steps, vs=vs)


def ex_poly_indep(rng, data=None):
    if data:
        ps = data
    else:
        while True:
            ps = [Poly(ivec(rng, 3, -2, 2)) for _ in range(3)]
            if all(p.degree >= 0 for p in ps):
                break
    coords = [list(p.c) + [Fraction(0)] * (3 - len(p.c)) for p in ps]
    A = Matrix.from_cols(coords)
    d = det(A)
    prompt = ("In R[t]≤2, i polinomi\n   " + ",  ".join(f"p{i + 1} = {p}" for i, p in enumerate(ps)) +
              "\nsono linearmente indipendenti (equivalentemente: una base di R[t]≤2, perché dim = 3)?")
    steps = ["Prendi le coordinate rispetto alla base canonica {1, t, t²} e mettile come colonne:",
             indent(fm(A)), f"Indipendenti ⇔ det ≠ 0. det = {fs(d)} ⇒ " +
             ("indipendenti (una base, Corollario 2.18)." if d else "dipendenti.")]
    return mk("span_independence", "poly_indep", prompt, YesNoAns(d != 0, steps[-1]), steps, coords=coords)


SPAN_INDEP = Topic(
    "span_independence", "§2.3", "Linear combinations, span, linear independence",
    "Combinazioni lineari, generatori, indipendenza lineare", "2 Spazi vettoriali",
    ["vector_spaces", "rank"], SPAN_LESSON,
    [lambda: ex_combination(None, ([[2, 0, 2], [1, -1, 0]], [1, 1, 2])),
     lambda: ex_poly_indep(None, [Poly([1, 1]), Poly([0, 1, 1]), Poly([1, 0, 1])])],
    [Gen("combination", "scrivi b come combinazione", ex_combination),
     Gen("in_span", "b sta nello Span?", ex_in_span),
     Gen("independent", "sono indipendenti?", ex_independent, weight=2),
     Gen("dependence", "trova una relazione di dipendenza", ex_dependence),
     Gen("generators", "generano R³?", ex_generators),
     Gen("poly_indep", "polinomi: indipendenti?", ex_poly_indep)],
)

# ================================================================== bases & dimension
BASES_LESSON = [
    ("Intuizione", """\
Una base è un "sistema di coordinate": abbastanza vettori per raggiungere tutto (generatori), e
nessun vettore superfluo (indipendenti), così ogni vettore ha UNA sola lista di coordinate. Tutte
le basi di V hanno lo stesso numero di vettori: la dimensione (dimension)."""),
    ("Definizioni e teoremi", """\
• Base (basis, Def. 2.10): un insieme ORDINATO di generatori indipendenti. Base canonica
  (standard basis) e1..en di K^n; E_{ij} di M_K(m,n); {1, t, ..., t^d} di K[t]≤d.
• Coordinate (coordinates, Def. 2.12): v = λ1b1 + ... + λnbn, (v)_B = (λ1..λn)^T, uniche
  (Prop. 2.11) e lineari: (k1v1 + k2v2)_B = k1(v1)_B + k2(v2)_B.
• Teorema della base: ogni V finitamente generato ha una base. Teorema della dimensione:
  tutte le basi hanno la stessa cardinalità = dim V. dim{0} = 0, dim K^n = n,
  dim M_K(m,n) = mn, dim K[t]≤d = d + 1, dim Sol(A|0) = n - rg(A).
• W ◁ V ⇒ dim W ≤ dim V, con uguaglianza ⇔ W = V.
• Ogni insieme indipendente si può completare a una base; da ogni insieme di generatori si può
  estrarre una base. In dim n, n vettori sono generatori ⇔ sono indipendenti (Cor. 2.18):
  {v1..vn} base di K^n ⇔ det(v1|...|vn) ≠ 0."""),
    ("Spazio delle righe, delle colonne, nucleo (§2.4.1)", """\
Rig(A) = Span(righe), Col(A) = Span(colonne), ker A = Sol(A|0) (nucleo, kernel).
Teorema 2.20: rg(A) = dim Rig(A) = dim Col(A) = rg(A^T).
Prop. 2.21: le colonne di A nelle posizioni dei pivot di una forma a scala U formano una base di
Col(A). Attenzione: in generale Col(A) ≠ Col(U) — prendi le colonne di A, non di U!"""),
]


def ex_dim_span(rng, data=None):
    if data:
        vs = data
    else:
        n, k = rng.choice([(3, 3), (3, 4), (4, 3), (4, 4)])
        r = rng.randint(1, min(n, k) - (0 if rng.random() < 0.3 else 1)) if min(n, k) > 1 else 1
        r = max(r, 2) if min(n, k) >= 2 else r
        vs = [list(c) for c in rank_r(rng, n, k, r).cols()]
    A = Matrix.from_cols(vs)
    red = row_reduce(A)
    basis = column_space_basis(A)
    prompt = "Sia W = Span(" + ", ".join(fv(v) for v in vs) + ").\nTrova dim W e una base di W."
    piv = [j for _, j in red.pivots]
    steps = ["Metti i generatori come colonne e riduci (Prop. 2.21):", indent(_cols(vs))] + red.steps + [
        f"Pivot nelle colonne {', '.join(str(j + 1) for j in piv)} ⇒ dim W = {red.rank};",
        "una base: i vettori ORIGINALI in quelle posizioni: " + fvs(basis)]
    return mk("bases", "dim_span", prompt,
              [("dim W", IntAns(red.rank, mistakes=[(len(vs), "Questo è il numero di generatori; togli quelli dipendenti.")])),
               ("una base di W", SpanAns(basis, len(vs[0])))], steps, vs=vs)


def ex_coordinates(rng, data=None):
    if data:
        B, v = data
    else:
        n = rng.choice([2, 3, 3])
        B = [list(c) for c in unimodular(rng, n).cols()]
        lam = ivec(rng, n, -3, 3)
        v = [sum(l * b[i] for l, b in zip(lam, B)) for i in range(n)]
    A = Matrix.from_cols(B)
    sol = solve(A, v, [f"λ{i + 1}" for i in range(len(B))])
    prompt = ("B = {" + ", ".join(fv(b) for b in B) + f"}} è una base di R^{len(B)}.\n"
              f"Trova le coordinate (v)_B di v = {fv(v)}.")
    steps = ["(v)_B = (λ1..λn) con λ1b1 + ... + λnbn = v: risolvi (b1|...|bn)·λ = v."] + sol.steps
    return mk("bases", "coordinates", prompt, VectorAns(sol.particular,
              mistakes=[(v, "Queste sono le coordinate canoniche di v, non quelle rispetto a B.")]), steps, B=B, v=v)


class CompleteBasisAns(Answer):
    fmt_hint = "un vettore"

    def __init__(self, vs, model):
        super().__init__()
        self.vs, self.model = [vec(v) for v in vs], vec(model)

    def check(self, text):
        x = parse_vector(text, len(self.vs[0]))
        if span_rank(self.vs + [x]) == len(self.vs) + 1:
            return Check.right()
        return Check.wrong(f"{fv(x)} ∈ Span dei vettori dati (det = 0): non aggiunge niente di nuovo.")

    def show(self):
        return fv(self.model) + "  (va bene qualsiasi vettore fuori dallo Span)"

    def typed(self):
        return fv(self.model)


def ex_complete(rng, data=None):
    vs = data or _indep(rng, 3, 2)
    e = next(ei for ei in ([1, 0, 0], [0, 1, 0], [0, 0, 1]) if span_rank(vs + [ei]) == 3)
    prompt = (f"v1 = {fv(vs[0])}, v2 = {fv(vs[1])} sono linearmente indipendenti in R³.\n"
              "Completali a una base di R³: dai un vettore v3.")
    steps = ["Serve v3 ∉ Span(v1, v2), cioè det(v1|v2|v3) ≠ 0 (Lemma 2.7, Prop. 2.17).",
             "Prova i vettori canonici e1, e2, e3: almeno uno funziona."]
    for ei in ([1, 0, 0], [0, 1, 0], [0, 0, 1]):
        d = det(Matrix.from_cols(vs + [ei]))
        steps.append(f"  det(v1|v2|{fv(ei)}) = {fs(d)}")
    steps.append(f"Es. v3 = {fv(e)}.")
    return mk("bases", "complete", prompt, CompleteBasisAns(vs, e), steps, vs=vs)


def ex_col_space(rng, data=None):
    A = data or rank_r(rng, 3, 4, rng.choice([2, 2, 3]))
    red = row_reduce(A)
    basis = column_space_basis(A)
    piv = [j for _, j in red.pivots]
    prompt = named("A", A) + "\n\nTrova una base dello spazio delle colonne Col(A) (column space) e dim Rig(A)."
    steps = red.steps + [f"Colonne dei pivot: {', '.join(str(j + 1) for j in piv)} → base di Col(A): le colonne di A "
                         f"in quelle posizioni: {fvs(basis)}",
                         f"dim Rig(A) = dim Col(A) = rg(A) = {red.rank} (Teorema 2.20)."]
    return mk("bases", "col_space", prompt,
              [("base di Col(A)", SpanAns(basis, A.m, "Col(A)")), ("dim Rig(A)", IntAns(red.rank))], steps, A=A)


BASES = Topic(
    "bases", "§2.4", "Bases, dimension, coordinates", "Basi e dimensione", "2 Spazi vettoriali",
    ["span_independence"], BASES_LESSON,
    [lambda: ex_dim_span(None, [[1, 1, 0, 0], [1, 0, 1, 0], [2, 1, 1, 0]])],
    [Gen("dim_span", "dimensione e base di uno Span", ex_dim_span, exam=True, weight=2),
     Gen("coordinates", "coordinate rispetto a una base", ex_coordinates, weight=2),
     Gen("complete", "completa a una base", ex_complete),
     Gen("col_space", "Col(A) e rango", ex_col_space)],
)

# ================================================================== cartesian / parametric
CARTPAR_LESSON = [
    ("Intuizione", """\
Due modi di descrivere un sottospazio W ◁ K^n: implicitamente con le equazioni che i suoi vettori
soddisfano (cartesiane), oppure esplicitamente con vettori che lo generano (parametriche). Se
dim W = r servono r parametri, oppure n - r equazioni indipendenti."""),
    ("Da cartesiane a parametriche", """\
Risolvi il sistema omogeneo: W = Sol(A|0) = Span(w1..w_{n-r}) — un vettore per ogni variabile libera."""),
    ("Da parametriche a cartesiane", """\
W = Span(w1..wr) = Col(M) con M = (w1|...|wr). Allora x = (x1..xn) ∈ W ⇔ rg(M) = rg(M|x).
Riduci (M|x) con operazioni di riga (l'ultima colonna diventa un'espressione lineare in x1..xn):
gli elementi dell'ultima colonna nelle righe nulle di M devono annullarsi → equazioni cartesiane.
(Alternativa: elimina i parametri come nel Capitolo 0.)"""),
]


def ex_param_to_cart(rng, data=None):
    if data:
        ws = data
    else:
        n = rng.choice([3, 4, 4])
        ws = _indep(rng, n, rng.choice([1, 2]) if n == 3 else 2)
    n = len(ws[0])
    names = var_names(n)
    eqs, steps = cartesian_from_param([0] * n, ws, names)
    prompt = (f"W = Span({', '.join(fv(w) for w in ws)}) ◁ R^{n}.\n"
              f"Trova equazioni cartesiane di W (variabili {', '.join(names)}; separa le equazioni con ';').")
    return mk("cart_param", "param_to_cart", prompt, EquationsAns([0] * n, ws, names, eqs), steps, ws=ws)


def ex_cart_to_basis(rng, data=None):
    if data:
        A = data
    else:
        n = rng.choice([3, 4, 4])
        m = rng.randint(1, n - 1)
        A = rank_r(rng, m, n, m)
    names = var_names(A.n)
    K = kernel_basis(A)
    sol = solve(A, [0] * A.m, names)
    if A.m == 1:
        prompt = f"W = {{x ∈ R^{A.n} : {flin(A.row(0), names)} = 0}}.  Trova dim W e una base di W."
    else:
        prompt = (f"W = Sol(A|0) ◁ R^{A.n}, cioè le soluzioni di\n" + indent(fsys(A, [0] * A.m, names), 3) +
                  "\nTrova dim W e una base di W.")
    steps = sol.steps + [f"dim W = n - rg(A) = {A.n} - {A.n - len(K)} = {len(K)}; base: {fvs(K)}"]
    return mk("cart_param", "cart_to_basis", prompt,
              [("dim W", IntAns(len(K), mistakes=[(A.m, "dim W = n - rg(A), non il numero di equazioni.")])),
               ("una base di W", SpanAns(K, A.n))], steps, A=A)


CART_PARAM = Topic(
    "cart_param", "§2.5", "Cartesian and parametric equations of subspaces",
    "Equazioni cartesiane e parametriche", "2 Spazi vettoriali", ["bases"], CARTPAR_LESSON,
    [lambda: ex_param_to_cart(None, [[2, -2, 1, 0], [1, 0, -1, 1]])],
    [Gen("param_to_cart", "da parametriche a cartesiane", ex_param_to_cart, exam=True),
     Gen("cart_to_basis", "da cartesiane a una base", ex_cart_to_basis, exam=True)],
)

# ================================================================== sum & intersection
SUM_LESSON = [
    ("Intuizione", """\
Due sottospazi si incontrano sempre almeno in 0. U ∩ W è ciò che hanno in comune; U + W è il più
piccolo sottospazio che li contiene entrambi. La formula di Grassmann è l'"inclusione-esclusione"
delle dimensioni."""),
    ("Definizioni", """\
• U ∩ W è un sottospazio (Lemma 2.22); U ∪ W in generale NON lo è.
• Somma (sum) U + W = {u + w : u ∈ U, w ∈ W} (Def. 2.23), generata da una base di U insieme a
  una base di W. Somma diretta (direct sum) U ⊕ W se U ∩ W = {0}: ogni vettore di U + W si scrive
  come u + w in modo unico.
• Formula di Grassmann (2.26): dim U + dim W = dim(U ∩ W) + dim(U + W).
  Corollario: la somma è diretta ⇔ dim(U+W) = dim U + dim W ⇔ B_U ∪ B_W è una base di U + W."""),
    ("Metodo", """\
dim(U+W) = rango della matrice che ha come colonne i generatori di U e di W.
U ∩ W: se W = Span(w1..ws) e U = Sol(A|0), un vettore a1w1 + ... + asws sta in U se e solo se le
sue componenti soddisfano le equazioni di U → un sistema omogeneo in a1..as.
Poi verifica con Grassmann."""),
]


def _nice_U(rng, n=4):
    """U = Sol(A|0) with small sparse integer equations."""
    while True:
        m = rng.choice([1, 2, 2])
        A = Matrix([[rng.choice([0, 0, 1, -1, 1, 2, -2]) for _ in range(n)] for _ in range(m)])
        if rank(A) == m:
            K = kernel_basis(A)
            if all(abs(x) <= 4 for v in K for x in v):
                return A, K


def _sum_data(rng):
    """(A_U, U basis, W generators) with small numbers everywhere."""
    while True:
        A_U, us = _nice_U(rng)
        dw = rng.choice([1, 2, 2])
        ws = [ivec(rng, 4, -2, 2) for _ in range(dw)]
        if any(sum(1 for x in w if x) < 2 for w in ws):
            continue
        if rng.random() < 0.6:  # force a common vector
            c = us[0] if len(us) == 1 else vadd(vscale(rng.choice([1, -1]), us[0]), vscale(rng.choice([0, 1, -1]), us[1]))
            ws[0] = c
        if span_rank(ws) < dw:
            continue
        inter = intersection_basis(A_U, ws)
        if all(abs(x) <= 9 for v in inter for x in v):
            return A_U, us, ws


def intersection_basis(A_U: Matrix, ws) -> list[list[Fraction]]:
    W = Matrix.from_cols(ws)
    K = kernel_basis(A_U * W)
    from ..core.matrix import clear_denominators
    out = [clear_denominators(W.apply(a)) for a in K]
    # remove dependent ones (if ws were dependent)
    basis = []
    for v in out:
        if span_rank(basis + [v]) > len(basis):
            basis.append(v)
    return basis


def ex_grassmann(rng, data=None):
    if data:
        A_U, ws = data
        us = kernel_basis(A_U)
    else:
        A_U, us, ws = _sum_data(rng)
    dU, dW = len(us), span_rank(ws)
    dsum = span_rank(us + ws)
    inter = intersection_basis(A_U, ws)
    dint = len(inter)
    assert dU + dW == dint + dsum
    prompt = ("In R⁴ siano\n   U = {x ∈ R⁴ : " + ";  ".join(f"{flin(A_U.row(i), XYZW)} = 0" for i in range(A_U.m)) + "}\n"
              f"   W = Span({', '.join(fv(w) for w in ws)}).\n"
              "Trova dim U, dim W, dim(U + W), dim(U ∩ W), e di' se la somma è diretta.")
    solU = solve(A_U, [0] * A_U.m, XYZW)
    steps = ["U = Sol(A|0):"] + solU.steps + [f"dim U = {dU}, base {fvs(us)}",
             f"dim W = rango dei suoi generatori = {dW}",
             "U + W è generato dalla base di U insieme ai generatori di W:",
             indent(_cols(us + ws)), f"il rango è {dsum} ⇒ dim(U+W) = {dsum}.",
             f"Grassmann: dim(U∩W) = dim U + dim W - dim(U+W) = {dU} + {dW} - {dsum} = {dint}."]
    if dint:
        steps.append(f"Direttamente: a1w1 + ... ∈ U ⇔ (A·W)a = 0; U ∩ W = Span({fvs(inter)}).")
    steps.append("La somma è diretta." if dint == 0 else "La somma NON è diretta (U ∩ W ≠ {0}).")
    return mk("sum_intersection", "grassmann", prompt,
              [("dim U", IntAns(dU)), ("dim W", IntAns(dW)),
               ("dim(U + W)", IntAns(dsum, mistakes=[(dU + dW, "dim U + dim W solo se la somma è diretta: calcola il rango di tutti i generatori insieme.")])),
               ("dim(U ∩ W)", IntAns(dint)),
               ("la somma è diretta?", YesNoAns(dint == 0, "Diretta ⇔ U ∩ W = {0}."))],
              steps, A_U=A_U, ws=ws)


def ex_intersection(rng, data=None):
    while True:
        A_U, us, ws = _sum_data(rng)
        inter = intersection_basis(A_U, ws)
        if inter or rng.random() < 0.2:
            break
    prompt = ("In R⁴ siano U = {x : " + ";  ".join(f"{flin(A_U.row(i), XYZW)} = 0" for i in range(A_U.m)) + "}\n"
              f"e W = Span({', '.join(fv(w) for w in ws)}). Trova una base di U ∩ W ('nessuno' se U ∩ W = {{0}}).")
    W = Matrix.from_cols(ws)
    AW = A_U * W
    sol = solve(AW, [0] * AW.m, [f"a{i + 1}" for i in range(len(ws))])
    steps = ["Un vettore di W è a1w1 + ... + asws = W·a. Sta in U se e solo se A·(W·a) = 0:",
             hcat("A·W = ", fm(AW))] + sol.steps + [
        ("U ∩ W = Span(" + fvs(inter) + ")") if inter else "Solo a = 0: U ∩ W = {0}."]
    return mk("sum_intersection", "intersection", prompt, SpanAns(inter, 4, "U ∩ W"), steps, A_U=A_U, ws=ws)


SUM_INTERSECTION = Topic(
    "sum_intersection", "§2.6", "Intersection and sum of subspaces, Grassmann",
    "Intersezione e somma di sottospazi, formula di Grassmann", "2 Spazi vettoriali",
    ["cart_param"], SUM_LESSON,
    [lambda: ex_grassmann(None, (Matrix([[1, 1, -1, 0], [1, -1, 0, 1]]), [[1, 1, 0, 0], [1, 0, 1, 0], [2, 1, 1, 0]]))],
    [Gen("grassmann", "dimensioni e Grassmann", ex_grassmann, exam=True, weight=2),
     Gen("intersection", "base di U ∩ W", ex_intersection, exam=True)],
)

# ================================================================== affine subspaces
AFFINE_LESSON = [
    ("Intuizione", """\
Le soluzioni di Ax = b con b ≠ 0 sono un sottospazio "spostato via dall'origine": una retta o un
piano che non passa per 0. La sua direzione (il sottospazio che trasli) è la giacitura (direction)."""),
    ("Definizioni (§2.7)", """\
• Sottospazio affine (affine subspace) S = v + S0 con S0 ◁ V; S0 è la giacitura, dim S := dim S0.
  Gli elementi si chiamano punti. Sol(A|b) = v_P + ker(A) è affine con giacitura ker(A).
  dim 1: retta;  dim 2: piano;  dim n - 1: iperpiano.  P, Q ∈ S ⇒ P - Q ∈ S0.
• Retta per P, Q: P + (Q - P)t.   Piano per P, Q, R non allineati: P + (Q-P)t1 + (R-P)t2.
• Posizioni (Def. 2.30): S1, S2 sono paralleli se S1,0 ⊆ S2,0 oppure S2,0 ⊆ S1,0; incidenti se si
  incontrano e nessuno contiene l'altro; sghembi se non si incontrano e S1,0 ∩ S2,0 = {0}."""),
    ("Posizioni reciproche in R³ (dati parametrici: l_i = P_i + v_i R, π = P2 + w1 R + w2 R)", """\
Retta–retta:  rg(v1|v2) = 1 e rg(v1|v2|P2-P1) = 1 → coincidenti;  1 e 2 → parallele;
              rg(v1|v2) = 2 e rg(v1|v2|P2-P1) = 2 → incidenti;    2 e 3 → sghembe (skew).
Retta–piano:  rg(v1|w1|w2) = 3 → incidenti (un punto);  = 2 → parallele: l ⊂ π se
              P2 - P1 ∈ Span(w1,w2), altrimenti parallela e disgiunta.
Piano–piano:  rg(v1|v2|w1|w2) = 3 → incidenti (in una retta); = 2 → coincidenti o paralleli.
Con equazioni cartesiane mettile insieme: (A|b) e confronta rg(A), rg(A|b) (Rouché-Capelli).
Fascio di piani (pencil of planes) per una retta {α1x+β1y+γ1z=δ1, α2x+β2y+γ2z=δ2}:
   λ(α1x+β1y+γ1z-δ1) + μ(α2x+β2y+γ2z-δ2) = 0."""),
]


def _line_text(P, v, name, cart: bool):
    if cart:
        eqs, _ = cartesian_from_param(P, [v], XYZ)
        return f"{name}: " + ",  ".join(f"{flin(a, XYZ)} = {fs(b)}" for a, b in eqs)
    return f"{name} = {fparam(P, [v])}"


LL_OPTS = ["coincidenti (coincident)", "parallele e distinte (parallel)", "incidenti (incident)", "sghembe (skew)"]
LL_KEYS = ["coincidenti", "parallele", "incidenti", "sghembe"]


def _line_pair(rng, case):
    P1, v1 = ivec(rng, 3, -3, 3, nonzero=False), ivec(rng, 3, -3, 3)
    while True:
        if case in ("coincidenti", "parallele"):
            v2 = vscale(rng.choice([1, -1, 2, -2]), v1)
            P2 = vadd(P1, vscale(nz(rng, -2, 2), v1)) if case == "coincidenti" else vadd(P1, ivec(rng, 3, -3, 3))
        else:
            v2 = ivec(rng, 3, -3, 3)
            if span_rank([v1, v2]) < 2:
                continue
            if case == "incidenti":
                X = vadd(P1, vscale(nz(rng, -2, 2), v1))
                P2 = vsub(X, vscale(nz(rng, -2, 2), v2))
            else:
                P2 = vadd(P1, ivec(rng, 3, -3, 3))
        if line_line_position(P1, v1, P2, v2) == case:
            return P1, v1, P2, v2


def ex_line_line(rng, data=None):
    if data:
        P1, v1, P2, v2 = data
        case = line_line_position(P1, v1, P2, v2)
    else:
        case = rng.choice(LL_KEYS + ["incidenti", "sghembe"])
        P1, v1, P2, v2 = _line_pair(rng, case)
    cart = rng.random() < 0.5 if rng else False
    ans = ChoiceAns(LL_OPTS, LL_KEYS.index(case))
    prompt = ("Posizione reciproca (relative position) delle rette\n   " + _line_text(P1, v1, "l1", cart) +
              "\n   " + _line_text(P2, v2, "l2", False) + "\n" + ans.render())
    d = vsub(P2, P1)
    r12, r3 = span_rank([v1, v2]), span_rank([v1, v2, d])
    steps = []
    if cart:
        steps.append(f"Forma parametrica di l1: {fparam(P1, [v1])}.")
    steps += [f"Direzioni v1 = {fv(v1)}, v2 = {fv(v2)}; P2 - P1 = {fv(d)}.",
              f"rg(v1|v2) = {r12}, rg(v1|v2|P2-P1) = {r3} ⇒ {case}."]
    parts = [("posizione", ans)]
    if case == "incidenti":
        A = Matrix.from_cols([v1, vscale(-1, v2)])
        s = solve(A, d, ["t", "s"])
        X = vadd(P1, vscale(s.particular[0], v1))
        steps.append(f"Intersezione: P1 + t v1 = P2 + s v2 ⇒ t = {fs(s.particular[0])}, s = {fs(s.particular[1])}: punto {fv(X)}.")
        parts.append(("punto di intersezione", VectorAns(X)))
    return mk("affine", "line_line", prompt, parts, steps, P1=P1, v1=v1, P2=P2, v2=v2)


LP_OPTS = ["l è contenuta in π (l ⊂ π)", "parallele, senza punti in comune", "incidenti in un punto"]
LP_KEYS = ["contenuta", "parallele", "incidenti"]


def ex_line_plane(rng, data=None):
    if data:
        P1, v1, P2, w1, w2 = data
    else:
        case = rng.choice(LP_KEYS + ["incidenti"])
        while True:
            P2 = ivec(rng, 3, -3, 3, nonzero=False)
            w1, w2 = _indep(rng, 3, 2)
            if case == "incidenti":
                v1 = ivec(rng, 3, -3, 3)
                X = vadd(P2, vadd(vscale(nz(rng, -2, 2), w1), vscale(nz(rng, -1, 1), w2)))
                P1 = vsub(X, vscale(nz(rng, -2, 2), v1))
            else:
                v1 = vadd(vscale(nz(rng, -1, 1), w1), vscale(rng.randint(-1, 1), w2))
                P1 = vadd(P2, vscale(nz(rng, -1, 1), w2)) if case == "contenuta" else vadd(P2, ivec(rng, 3, -2, 2))
            if line_plane_position(P1, v1, P2, w1, w2) == case:
                break
    case = line_plane_position(P1, v1, P2, w1, w2)
    eqs, _ = cartesian_from_param(P2, [w1, w2], XYZ)
    (nrm, d0), = eqs
    ans = ChoiceAns(LP_OPTS, LP_KEYS.index(case))
    prompt = (f"Retta l = {fparam(P1, [v1])} e piano π: {flin(nrm, XYZ)} = {fs(d0)}.\n"
              "Qual è la loro posizione reciproca?\n" + ans.render())
    # substitute the line into the plane: n·(P1 + t v1) = d0
    a = sum(x * y for x, y in zip(nrm, v1))
    c = sum(x * y for x, y in zip(nrm, P1))
    steps = [f"Sostituisci la retta nell'equazione di π: {fs(c)} + ({fs(a)})t = {fs(d0)}."]
    parts = [("posizione", ans)]
    if a != 0:
        t = (d0 - c) / a
        X = vadd(P1, vscale(t, v1))
        steps.append(f"Soluzione unica t = {fs(t)} ⇒ incidenti in {fv(X)}.")
        parts.append(("punto di intersezione", VectorAns(X)))
    elif c == d0:
        steps.append("0 = 0 per ogni t: tutta la retta sta in π.")
    else:
        steps.append(f"{fs(c)} = {fs(d0)} è impossibile: nessun punto in comune, l è parallela a π.")
    return mk("affine", "line_plane", prompt, parts, steps, P1=P1, v1=v1, nrm=nrm, d0=d0)


PP_OPTS = ["coincidenti", "paralleli (distinti)", "incidenti lungo una retta"]


def ex_plane_plane(rng, data=None):
    n1 = ivec(rng, 3, -3, 3)
    d1 = rng.randint(-5, 5)
    case = rng.choice(["coincidenti", "paralleli", "incidenti", "incidenti"])
    if case == "incidenti":
        while True:
            n2 = ivec(rng, 3, -3, 3)
            if span_rank([n1, n2]) == 2:
                break
        d2 = rng.randint(-5, 5)
    else:
        k = rng.choice([1, -1, 2, -2, 3])
        n2 = vscale(k, n1)
        d2 = k * d1 if case == "coincidenti" else k * d1 + nz(rng, -3, 3)
    A = Matrix([n1, n2])
    Ab = A.hstack(Matrix.col_vector([d1, d2]))
    rA, rAb = rank(A), rank(Ab)
    key = "coincidenti" if (rA, rAb) == (1, 1) else "paralleli" if rA == 1 else "incidenti"
    ans = ChoiceAns(PP_OPTS, ["coincidenti", "paralleli", "incidenti"].index(key))
    prompt = (f"π1: {flin(n1, XYZ)} = {d1},   π2: {flin(n2, XYZ)} = {fs(d2)}.\n"
              "Posizione reciproca?\n" + ans.render())
    steps = [f"Metti insieme le equazioni: rg(A) = {rA}, rg(A|b) = {rAb}.",
             {"coincidenti": "rg(A) = rg(A|b) = 1: è lo stesso piano.",
              "paralleli": "rg(A) = 1 < rg(A|b) = 2: stessa giacitura, nessun punto in comune.",
              "incidenti": "rg(A) = rg(A|b) = 2: si incontrano in una retta."}[key]]
    return mk("affine", "plane_plane", prompt, ans, steps, n1=n1, d1=d1, n2=n2, d2=d2)


def ex_pencil(rng, data=None):
    """Plane through the line l = {eq1, eq2} and a point P ∉ l (fascio di piani, Def. 2.32)."""
    while True:
        Q, v = ivec(rng, 3, -2, 2, nonzero=False), ivec(rng, 3, -2, 2)
        eqs, _ = cartesian_from_param(Q, [v], XYZ)
        P = ivec(rng, 3, -3, 3, nonzero=False)
        if span_rank([v, vsub(P, Q)]) == 2:
            break
    (a1, d1), (a2, d2) = eqs
    lam = sum(x * y for x, y in zip(a2, P)) - d2
    mu = -(sum(x * y for x, y in zip(a1, P)) - d1)
    coef = [lam * x + mu * y for x, y in zip(a1, a2)]
    rhs = lam * d1 + mu * d2
    from ..core.matrix import clear_denominators
    full = clear_denominators(coef + [rhs])
    prompt = (f"l: {flin(a1, XYZ)} = {fs(d1)},  {flin(a2, XYZ)} = {fs(d2)}.\n"
              f"Trova il piano che contiene l e il punto P = {fv(P)}.")
    steps = ["Ogni piano per l è λ(eq1) + μ(eq2) = 0 (fascio di piani, Def. 2.32):",
             f"   λ({flin(a1, XYZ)} - ({fs(d1)})) + μ({flin(a2, XYZ)} - ({fs(d2)})) = 0",
             f"Imponi il passaggio per P: λ·({fs(sum(x * y for x, y in zip(a1, P)) - d1)}) + μ·({fs(-mu)}) = 0  ⇒ es. λ = {fs(lam)}, μ = {fs(mu)}",
             f"π: {flin(full[:-1], XYZ)} = {fs(full[-1])}"]
    return mk("affine", "pencil", prompt,
              EquationsAns(P, [v, vsub(P, Q)], XYZ, [(full[:-1], full[-1])]), steps, a1=a1, d1=d1, a2=a2, d2=d2, P=P)


AFFINE = Topic(
    "affine", "§2.7", "Affine subspaces and their relative positions in R³",
    "Sottospazi affini e posizioni reciproche", "2 Spazi vettoriali",
    ["cart_param", "lines_planes"], AFFINE_LESSON,
    [lambda: ex_line_line(None, ([0, 1, 2], [1, 1, 1], [0, -1, -2], [1, 2, 3]))],
    [Gen("line_line", "retta–retta", ex_line_line, exam=True, weight=2),
     Gen("line_plane", "retta–piano", ex_line_plane, exam=True),
     Gen("plane_plane", "piano–piano", ex_plane_plane),
     Gen("pencil", "piano per una retta e un punto (fascio)", ex_pencil, exam=True)],
)

TOPICS = [VECTOR_SPACES, SPAN_INDEP, BASES, CART_PARAM, SUM_INTERSECTION, AFFINE]
