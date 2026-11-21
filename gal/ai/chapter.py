"""Interactive bonus chapter: lesson, exact XOR network, live training, exercises."""
from __future__ import annotations

from fractions import Fraction

from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..core.fmt import fm, fv
from ..core.matrix import Matrix
from ..topics import BY_ID
from .nn import XOR_X, train_xor


from ..core.fmt import reflow


def exact_xor_network():
    """The hand-made ReLU network of the lesson, evaluated EXACTLY with Matrix."""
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


def run_chapter(app) -> None:
    t = BY_ID["ai"]
    for k, (head, body) in enumerate(t.lesson):
        app.out(Panel(Text(reflow(body)), title=f"Bonus — {head}", border_style="blue"))
        if k == 4:
            tab = Table(title="Passo in avanti esatto (frazioni, classe Matrix di questo trainer)")
            for c in ("x", "W1x + b1", "h = ReLU(...)", "y = (1,-2)·h", "XOR"):
                tab.add_column(c)
            for x, z, h, y in exact_xor_network():
                tab.add_row(fv(x), fv(z), fv(h), str(y), str(x[0] ^ x[1]))
            app.out(tab)
        if app.ask("Invio: continua, q: esci ").strip().lower() in ("q", "quit", "exit", "menu"):
            return
    app.out(Panel(Text("Addestramento di una rete 2-4-1 (strato nascosto tanh, uscita sigmoide) sullo XOR con\n"
                       "discesa del gradiente su tutto il batch, learning rate 2.0. Guarda la loss ||Y - T||²/N scendere:"),
                  title="Addestramento dal vivo", border_style="magenta"))
    net, log = train_xor()
    for e, L in log:
        app.out(f"  epoca {e:5d}   loss {L:.5f}   " + "█" * max(1, int(40 * min(L, 0.3) / 0.3)))
    tab = Table(title="Previsioni apprese")
    for c in ("x", "previsione", "arrotondata", "obiettivo"):
        tab.add_column(c)
    preds = net.predict(XOR_X)
    for j, p in enumerate(preds):
        x = (XOR_X[0][j], XOR_X[1][j])
        tab.add_row(str(x), f"{p:.3f}", str(round(p)), str(x[0] ^ x[1]))
    app.out(tab)
    app.out(Panel(Text("Primo strato appreso W1 (righe = neuroni) — sono 4 iperpiani in R²:\n" +
                       "\n".join("  (" + ", ".join(f"{w:+.2f}" for w in row) + ")" for row in net.W1)),
                  border_style="cyan"))
    if app.ask("Provi gli esercizi bonus (strati, collasso della profondità, minimi quadrati)? [S/n] ").strip().lower() not in ("n", "no"):
        app.practice(t)
