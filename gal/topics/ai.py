"""Bonus chapter — why this matters for AI. Exercises are exact (Fractions) and verified
against sympy like every other topic; the numerical training demo lives in gal/ai/."""
from __future__ import annotations

import random
from fractions import Fraction

from ..core.fmt import fm, fs, fv, hcat, named, named_many
from ..core.gauss import solve
from ..core.matrix import Matrix
from ..exercise import MatrixAns, VectorAns, mk
from .base import Gen, Topic
from .rand import imat, ivec

AI_LESSON = [
    ("Perché serve", """\
L'IA moderna è, in larga parte, algebra lineare fatta in fretta. Una rete neurale (neural network)
è una catena di applicazioni affini x ↦ Wx + b (Capitolo 3 + traslazioni, §5.6.2) separate da
semplici funzioni non lineari. Addestrarla significa calcolare prodotti, trasposte e prodotti
scalari milioni di volte. Questo capitolo bonus ne costruisce una da zero con esattamente le
operazioni che hai imparato."""),
    ("1. Un neurone è un prodotto scalare (§5.2)", """\
Un neurone (neuron) con pesi (weights) w e bias b calcola ⟨w, x⟩ + b e poi una non linearità, es.
ReLU(s) = max(s, 0). Geometricamente ⟨w, x⟩ + b = 0 è un iperpiano (Cor. 5.29): il neurone
chiede "da che parte di questo iperpiano sta x, e a che distanza?" """),
    ("2. Uno strato è un prodotto di matrici (§1.1, §3)", """\
Metti insieme k neuroni: i loro pesi sono le RIGHE di W ∈ M_R(k, n). Lo strato (layer) calcola
   h = ReLU(W x + b),  W x = L_W(x).
Un batch di esempi è una matrice X che ha come colonne gli input: W X li elabora tutti
insieme — ecco perché le GPU sono macchine per moltiplicare matrici."""),
    ("3. Perché la non linearità è essenziale (Prop. 3.4)", """\
Senza di essa, due strati danno W2(W1 x) = (W2 W1) x = L_{W2W1}(x): una composizione di applicazioni
lineari è lineare, quindi una rete lineare "profonda" è solo UNA matrice. E una sola applicazione
affine non può calcolare lo XOR: per ogni f(x1,x2) = a x1 + b x2 + c affine vale
f(0,0) + f(1,1) = f(1,0) + f(0,1), ma lo XOR richiede 0 + 0 a sinistra e 1 + 1 a destra. Assurdo!"""),
    ("4. Una rete XOR esatta (calcolata con la classe Matrix di questo trainer)", """\
W1 = (1 1; 1 1), b1 = (0, -1),  h = ReLU(W1 x + b1);   y = (1, -2)·h.
   x = (0,0): h = (0, 0) → y = 0      x = (1,0): h = (1, 0) → y = 1
   x = (0,1): h = (1, 0) → y = 1      x = (1,1): h = (2, 1) → y = 2 - 2 = 0
Due iperpiani x1 + x2 = 0 e x1 + x2 = 1 tagliano il piano; il secondo strato li combina."""),
    ("5. Imparare = minimizzare una norma (§5.2) con le trasposte (§1.1)", """\
Funzione di perdita (loss) L = ||Y - T||²/N (norma al quadrato della matrice degli errori, ⟨A,B⟩ = tr(A^T B)).
La discesa del gradiente (gradient descent) sposta ogni peso un po' contro ∂L/∂W. La regola della
catena in forma matriciale è la backpropagation:  dW2 = dZ2·H^T,   dH = W2^T·dZ2   ← l'errore torna
indietro attraverso W2^T,   dW1 = dZ1·X^T.
Il comando 'ai' addestra dal vivo una rete 2-4-1 sullo XOR, con esattamente queste formule."""),
    ("6. Altri legami con il corso", """\
• Regressione lineare = proiezione ortogonale (§5.3.3): il miglior b̂ ∈ Col(A) che approssima b è
  π_{Col(A)}(b); i suoi coefficienti risolvono le equazioni normali A^T A x = A^T b.
• PCA (compressione dei dati) = autovettori della matrice simmetrica X X^T (Capitoli 4–5).
• Gram-Schmidt = la fattorizzazione QR usata dai risolutori numerici.
• L'"attention" nei modelli linguistici = prodotti scalari ⟨q, k⟩ fra vettori query e key.
• Embedding: parole come vettori; somiglianza = cos θ (§5.2.2)."""),
]


def relu_vec(v):
    return [x if x > 0 else Fraction(0) for x in v]


def ex_layer(rng, data=None):
    W, b, x = data or (imat(rng, 3, 2, -2, 2), ivec(rng, 3, -2, 2, nonzero=False), ivec(rng, 2, -2, 3))
    z = [a + bb for a, bb in zip(W.apply(x), b)]
    h = relu_vec(z)
    prompt = (named_many(("W", W)) + f"\n\nb = {fv(b)},  x = {fv(x)}.\n"
              "Calcola l'uscita dello strato h = ReLU(Wx + b)  (ReLU(s) = max(s, 0), elemento per elemento).")
    steps = [f"Wx = {fv(W.apply(x))}  (riga i di W · x: un prodotto scalare per neurone)",
             f"Wx + b = {fv(z)}", f"ReLU → h = {fv(h)}"]
    return mk("ai", "layer", prompt,
              VectorAns(h, mistakes=[(z, "Hai dimenticato la ReLU: gli elementi negativi diventano 0."),
                                     (W.apply(x), "Hai dimenticato il bias b.")]),
              steps, W=W, b=b, x=x)


def ex_collapse(rng, data=None):
    W1, W2 = data or (imat(rng, 3, 2, -2, 2), imat(rng, 2, 3, -2, 2))
    M = W2 * W1
    prompt = (named_many(("W1", W1), ("W2", W2)) +
              "\n\nUna rete 'profonda' senza non linearità calcola x ↦ W2(W1 x).\n"
              "Scrivi l'unica matrice M con W2(W1 x) = M x per ogni x.")
    steps = ["Associatività del prodotto: W2(W1 x) = (W2 W1)x, cioè L_W2 ∘ L_W1 = L_{W2W1} (Prop. 3.4).",
             hcat("M = W2 W1 = ", fm(M)), "Due strati lineari = uno strato lineare: la profondità richiede non linearità."]
    return mk("ai", "collapse", prompt,
              MatrixAns(M, mistakes=[((W1 * W2) if (W1 * W2).shape == M.shape else M, "Attenzione all'ordine! W2 agisce DOPO W1: M = W2·W1.")]),
              steps, W1=W1, W2=W2)


def ex_least_squares(rng, data=None):
    """Fit y = m x + q to 3-4 points: normal equations A^T A (m, q) = A^T y."""
    if data:
        pts = data
    else:
        while True:
            xs = sorted(rng.sample(range(-3, 4), rng.choice([3, 4])))
            pts = [(x, rng.randint(-3, 4)) for x in xs]
            A = Matrix([[x, 1] for x, _ in pts])
            sol = solve(A.T * A, (A.T).apply([y for _, y in pts]))
            if all(c.denominator <= 10 for c in sol.particular):
                break
    A = Matrix([[x, 1] for x, _ in pts])
    y = [y for _, y in pts]
    N = A.T * A
    rhs = A.T.apply(y)
    sol = solve(N, rhs, ["m", "q"])
    prompt = ("Minimi quadrati (least squares) = proiezione ortogonale (§5.3.3). Trova la retta y = m x + q che meglio approssima\n   "
              + ",  ".join(f"({x}, {yy})" for x, yy in pts) + "\nRispondi con il vettore (m, q).")
    steps = [hcat("A = ", fm(A), f"   y = {fv(y)}"),
             "Il miglior Ax̂ è la proiezione di y su Col(A): (y - Ax̂) ⊥ Col(A) ⇔ A^T A x̂ = A^T y.",
             hcat("A^T A = ", fm(N), f"   A^T y = {fv(rhs)}")] + sol.steps[-1:] + [
        f"(m, q) = {fv(sol.particular)}"]
    return mk("ai", "lstsq", prompt, VectorAns(sol.particular), steps, pts=pts)


AI = Topic(
    "ai", "bonus", "Why this matters for AI: a tiny neural network", "Perché serve all'IA (bonus)",
    "Bonus", ["matrices", "linear_maps", "projections"], AI_LESSON,
    [lambda: ex_layer(None, (Matrix([[1, 1], [1, 1]]), [0, -1], [1, 1]))],
    [Gen("layer", "passo in avanti di uno strato ReLU", ex_layer),
     Gen("collapse", "gli strati lineari collassano", ex_collapse),
     Gen("lstsq", "retta dei minimi quadrati", ex_least_squares)],
    extra=True,
)

TOPICS = [AI]
