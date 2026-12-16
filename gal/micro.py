"""Micro-topics: the techniques inside each topic.

A micro-topic groups the generators of a topic that train ONE technique. It is the unit of the
post-lesson series of the guided path (gal/study.py): a micro-topic is passed after `level`
right answers IN A ROW on it (1 = quick check, 2 = standard, 3 = long computation where one
lucky answer proves little). Titles are Italian with the English term in parentheses where it
helps (UI convention). tests/test_micro.py checks that every generator is in exactly one
micro-topic of its own topic.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .exercise import Exercise
from .topics import BY_ID, TOPICS


@dataclass(frozen=True)
class Micro:
    id: str          # "<topic>.<slug>"
    topic: str
    title: str
    gens: tuple      # generator keys of the topic
    level: int = 1   # right answers in a row needed in the series (1–3)


def _m(topic: str, slug: str, title: str, gens: list[str], level: int = 1) -> Micro:
    return Micro(f"{topic}.{slug}", topic, title, tuple(gens), level)


MICROS: dict[str, list[Micro]] = {
    "vectors": [
        _m("vectors", "combo", "Combinazioni lineari a·v + b·w", ["combo"], 1),
        _m("vectors", "ab", "Vettore libero [AB] da due punti", ["AB"], 1),
    ],
    "lines_planes": [
        _m("lines_planes", "rette", "Rette: parametriche e cartesiane", ["line2pts", "line_cart"], 2),
        _m("lines_planes", "piano", "Piano per tre punti", ["plane3pts"], 2),
    ],
    "matrices": [
        _m("matrices", "operazioni", "Operazioni: aA + bB e trasposta (transpose)", ["lincomb", "transp"], 1),
        _m("matrices", "prodotto", "Prodotto righe per colonne (matrix product)", ["product", "ptype"], 2),
        _m("matrices", "commutativita", "Non commutatività: (A+B)²", ["sqsum"], 1),
    ],
    "systems": [
        _m("systems", "scala", "Forma a scala e variabili libere (free variables)", ["echelon", "free"], 2),
        _m("systems", "meg", "Risolvere Ax = b con il MEG (Gaussian elimination)", ["solve"], 3),
    ],
    "rank": [
        _m("rank", "rango", "Rango di una matrice (rank)", ["rank"], 2),
        _m("rank", "rouche", "Rouché-Capelli con un parametro", ["rouche_b", "rouche_k"], 3),
    ],
    "inverse": [
        _m("inverse", "invertibile", "A è invertibile?", ["invertible"], 1),
        _m("inverse", "inversa", "Calcolo di A⁻¹ (Gauss-Jordan)", ["inverse"], 2),
    ],
    "determinant": [
        _m("determinant", "laplace", "Sviluppo di Laplace (cofactor expansion)", ["det"], 2),
        _m("determinant", "proprieta", "Proprietà: operazioni di riga, Binet, det(λA)", ["rowops", "binet"], 2),
    ],
    "vector_spaces": [
        _m("vector_spaces", "sottospazio", "W è un sottospazio? (subspace)", ["subspace"], 2),
    ],
    "span_independence": [
        _m("span_independence", "span", "Combinazioni lineari e Span", ["combination", "in_span"], 2),
        _m("span_independence", "indipendenza", "Indipendenza lineare (linear independence)",
           ["independent", "dependence", "poly_indep"], 2),
        _m("span_independence", "generatori", "Generatori di R³ (spanning sets)", ["generators"], 1),
    ],
    "bases": [
        _m("bases", "dimensione", "Base e dimensione di uno Span, Col(A)", ["dim_span", "col_space"], 2),
        _m("bases", "coordinate", "Coordinate rispetto a una base", ["coordinates"], 1),
        _m("bases", "completa", "Completare a una base", ["complete"], 1),
    ],
    "cart_param": [
        _m("cart_param", "p2c", "Da parametriche a cartesiane", ["param_to_cart"], 2),
        _m("cart_param", "c2b", "Da cartesiane a una base", ["cart_to_basis"], 2),
    ],
    "sum_intersection": [
        _m("sum_intersection", "grassmann", "Dimensioni e formula di Grassmann", ["grassmann"], 2),
        _m("sum_intersection", "intersezione", "Base di U ∩ W", ["intersection"], 2),
    ],
    "affine": [
        _m("affine", "posizioni", "Posizioni reciproche di rette e piani",
           ["line_line", "line_plane", "plane_plane"], 3),
        _m("affine", "fascio", "Fascio di piani per una retta (pencil)", ["pencil"], 1),
    ],
    "linear_maps": [
        _m("linear_maps", "lineare", "f è lineare?", ["is_linear"], 1),
        _m("linear_maps", "kerim", "ker, Im e nullità più rango (rank-nullity)", ["ker_im", "nullity_rank"], 3),
        _m("linear_maps", "polinomi", "Applicazioni sui polinomi", ["poly_map"], 1),
    ],
    "rep_matrix": [
        _m("rep_matrix", "canonica", "Matrice nelle basi canoniche, f definita su una base",
           ["canonical", "interpolation"], 2),
        _m("rep_matrix", "rappresentativa", "Matrice rappresentativa M^B_C(f)", ["rep"], 2),
        _m("rep_matrix", "cambio", "Cambio di base e P⁻¹AP (change of basis)", ["change_basis", "endo_change"], 2),
    ],
    "eigen": [
        _m("eigen", "polcar", "Polinomio caratteristico p_A(t)", ["charpoly"], 1),
        _m("eigen", "autovalori", "Autovalori (eigenvalues) e autovettori", ["eigenvalues", "is_eigvec"], 2),
        _m("eigen", "autospazi", "Base di un autospazio (eigenspace)", ["eigenspace"], 2),
    ],
    "diagonalization": [
        _m("diagonalization", "diagonalizzabile", "Diagonalizzabilità: ma e mg", ["diagonalizable", "mult"], 2),
        _m("diagonalization", "trova-p", "Trova P con P⁻¹AP diagonale", ["find_P"], 2),
        _m("diagonalization", "parametro", "Diagonalizzabile per quale k?", ["param"], 1),
        _m("diagonalization", "compagna", "Matrice compagna (companion matrix)", ["companion"], 1),
    ],
    "bilinear": [
        _m("bilinear", "gram", "Matrice di Gram e valutazione vᵀAw", ["gram", "eval"], 1),
        _m("bilinear", "congruenza", "Cambio di base PᵀAP (congruence)", ["congruent"], 1),
    ],
    "scalar_products": [
        _m("scalar_products", "definito", "È un prodotto scalare? (positive definite)", ["posdef"], 2),
        _m("scalar_products", "metrica", "Norma, distanza, angolo", ["norm", "distance", "angle"], 2),
    ],
    "orthogonality": [
        _m("orthogonality", "fourier", "Coefficienti di Fourier e versori", ["fourier", "unit"], 1),
        _m("orthogonality", "ortogonali", "Vettori ortogonali a w", ["orth_to"], 1),
    ],
    "gram_schmidt": [
        _m("gram_schmidt", "gs", "Gram-Schmidt: base ortogonale", ["gs"], 2),
        _m("gram_schmidt", "ortonormale", "Vettore ortonormale", ["gs_on"], 1),
    ],
    "projections": [
        _m("projections", "complemento", "Base di W⊥ (orthogonal complement)", ["complement"], 2),
        _m("projections", "proiezione", "π_W(v) e distanza da un sottospazio", ["projection", "dist_sub"], 2),
        _m("projections", "matrice", "Matrice della proiezione π_W", ["proj_matrix"], 1),
    ],
    "cross_distances": [
        _m("cross_distances", "vettoriale", "Prodotto vettoriale e aree (cross product)", ["cross", "area"], 1),
        _m("cross_distances", "distanze", "Distanze punto–piano e punto–retta", ["pt_plane", "pt_line"], 2),
        _m("cross_distances", "sghembe", "Distanza fra rette sghembe (skew lines)", ["skew"], 1),
    ],
    "isometries": [
        _m("isometries", "ortogonale", "Matrici ortogonali: rotazione o riflessione?", ["is_orth", "rot_refl"], 2),
        _m("isometries", "riflessione", "Riflessione rispetto a una retta", ["reflect"], 1),
    ],
    "conics": [
        _m("conics", "classifica", "Classificare una conica", ["classify"], 1),
        _m("conics", "centro", "Centro di una conica", ["centre"], 1),
    ],
    "ai": [
        _m("ai", "strati", "Strati di una rete: ReLU e collasso dei lineari", ["layer", "collapse"], 1),
        _m("ai", "minimi-quadrati", "Retta dei minimi quadrati (least squares)", ["lstsq"], 1),
    ],
}

BY_MICRO: dict[str, Micro] = {m.id: m for ms in MICROS.values() for m in ms}


def micro_of(topic: str, gen: str) -> str | None:
    """The micro-topic of a generator (None if unknown)."""
    for m in MICROS.get(topic, []):
        if gen in m.gens:
            return m.id
    return None


def make(mid: str, seed: int, gen: str | None = None) -> tuple[str, Exercise]:
    """(generator key, Exercise) for micro-topic `mid`, deterministic in `seed`: the same seed
    rebuilds the same exercise, so the series' current exercise survives a reload."""
    m = BY_MICRO[mid]
    rng = random.Random(seed)
    key = gen if gen in m.gens else m.gens[rng.randrange(len(m.gens))]
    ex = BY_ID[m.topic].gen(key)(random.Random(seed * 7919 + 1))
    ex.topic = m.topic
    return key, ex


def order() -> list[str]:
    """All micro-topic ids in the notes' order."""
    return [m.id for t in TOPICS for m in MICROS.get(t.id, [])]
