"""Plain-text rendering of scalars, vectors, matrices, systems (terminal friendly).

The browser renders maths with KaTeX: while `latex_mode()` is active (only gal/webapi.py turns it
on), the multi-line renderers (fm, fcol, named, named_many, fsys, hcat) return ONE line with
LaTeX between \\( \\) (inline) or \\[ \\] (display), and the page typesets those segments.
Everything else (fs, fv, fparam, flin, fm_inline: the input syntax the student types) is the
same in both modes. tests/test_latex.py renders every generated segment with KaTeX.
"""
from __future__ import annotations

import contextvars
import re
from contextlib import contextmanager
from fractions import Fraction
from typing import Sequence

from .matrix import Matrix

MINUS = "-"
_LATEX = contextvars.ContextVar("gal_latex", default=False)


@contextmanager
def latex_mode(on: bool = True):
    token = _LATEX.set(on)
    try:
        yield
    finally:
        _LATEX.reset(token)


def is_latex() -> bool:
    return _LATEX.get()


GREEK = {"λ": r"\lambda ", "μ": r"\mu ", "α": r"\alpha ", "β": r"\beta ", "θ": r"\theta ", "π": r"\pi ",
         "ε": r"\varepsilon "}


def tex_scalar(x) -> str:
    """A number or a short expression in the input syntax (3/2, 2*sqrt(3)/3, t^2 - (1/2)t) as LaTeX."""
    if isinstance(x, Fraction):
        if x.denominator == 1:
            return str(x.numerator)
        sign = "-" if x < 0 else ""
        return f"{sign}\\frac{{{abs(x.numerator)}}}{{{x.denominator}}}"
    if isinstance(x, int):
        return str(x)
    return tex_text(str(x))


def tex_text(t: str) -> str:
    t = re.sub(r"sqrt\((\d+)\)", r"\\sqrt{\1}", t)
    t = re.sub(r"(\d)\*\\sqrt", r"\1\\sqrt", t)
    t = re.sub(r"\((-?\d+)/(\d+)\)", lambda m: ("-" if m[1].startswith("-") else "") +
               f"\\frac{{{m[1].lstrip('-')}}}{{{m[2]}}}", t)
    t = re.sub(r"(\d*(?:\\sqrt\{\d+\})?|\d+)/(\d+)", lambda m: f"\\frac{{{m[1]}}}{{{m[2]}}}" if m[1] else m[0], t)
    t = re.sub(r"\^(\d{2,})", r"^{\1}", t)
    t = t.replace("*", r"\cdot ").replace("·", r"\cdot ")
    for k, v in GREEK.items():
        t = t.replace(k, v)
    return t


def tex_name(name: str) -> str:
    """A matrix name as the notes write it: A, A^T, P^-1, M^B_C(f), Â1,2."""
    t = name.strip()
    t = t.replace("^-1", "^{-1}").replace("⁻¹", "^{-1}").replace("^T", "^{T}").replace("ᵀ", "^{T}")
    t = re.sub(r"Â(\d+),(\d+)", r"\\hat A_{\1,\2}", t)
    br = lambda x: x[1:-1] if x.startswith("{") else x
    t = re.sub(r"\^(\{[^}]*\}|[A-Za-z0-9']+)_(\{[^}]*\}|[A-Za-z0-9']+)",
               lambda m: f"^{{{br(m[1])}}}_{{{br(m[2])}}}", t)
    for k, v in GREEK.items():
        t = t.replace(k, v)
    return t


def _tex_matrix(rows, aug: int | None = None) -> str:
    body = r" \\ ".join(" & ".join(tex_scalar(x) for x in r) for r in rows)
    n = len(rows[0]) if rows else 0
    if aug is not None and 0 < aug < n:     # the bar as a column of its own (MathML Core has no columnlines)
        body = r" \\ ".join(" & ".join([tex_scalar(x) for x in r[:aug]] + [r"\vert"] + [tex_scalar(x) for x in r[aug:]])
                             for r in rows)
    return f"\\begin{{bmatrix}}{body}\\end{{bmatrix}}"


def fs(x) -> str:
    """Scalar to string: 3, -2, 3/2."""
    if isinstance(x, Fraction):
        return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"
    return str(x)


def fv(v: Sequence) -> str:
    """Vector as (a, b, c) — the same syntax the student types."""
    return "(" + ", ".join(fs(x) for x in v) + ")"


def fvs(vs: Sequence[Sequence]) -> str:
    return "; ".join(fv(v) for v in vs) if vs else "{} (base vuota)"


def fm_inline(M: Matrix) -> str:
    """Matrix in the input syntax: rows separated by ';'."""
    return "; ".join(" ".join(fs(x) for x in r) for r in M.rows)


def fm(M: Matrix | Sequence[Sequence], aug: int | None = None) -> str:
    """Multi-line matrix with brackets. `aug` = number of columns left of the bar."""
    if _LATEX.get():
        return "\\(" + _tex_matrix(M.rows if isinstance(M, Matrix) else M, aug) + "\\)"
    rows = [[fs(x) for x in r] for r in (M.rows if isinstance(M, Matrix) else M)]
    n = len(rows[0])
    widths = [max(len(r[j]) for r in rows) for j in range(n)]
    lines = []
    for r in rows:
        cells = [r[j].rjust(widths[j]) for j in range(n)]
        if aug is not None and 0 < aug < n:
            body = " ".join(cells[:aug]) + " | " + " ".join(cells[aug:])
        else:
            body = " ".join(cells)
        lines.append(body)
    m = len(lines)
    if m == 1:
        return "[ " + lines[0] + " ]"
    out = []
    for i, body in enumerate(lines):
        l, r = ("⎡", "⎤") if i == 0 else ("⎣", "⎦") if i == m - 1 else ("⎢", "⎥")
        out.append(f"{l} {body} {r}")
    return "\n".join(out)


def fcol(v: Sequence) -> str:
    """Column vector, multi-line."""
    return fm([[x] for x in v])


def hcat(*blocks: str, sep: str = "") -> str:
    """Join multi-line blocks horizontally, vertically centred."""
    if _LATEX.get():
        return sep.join(blocks).rstrip()
    split = [b.split("\n") for b in blocks]
    h = max(len(s) for s in split)
    cols = []
    for s in split:
        w = max(len(x) for x in s)
        top = (h - len(s)) // 2
        padded = [" " * w] * top + [x.ljust(w) for x in s] + [" " * w] * (h - len(s) - top)
        cols.append(padded)
    return "\n".join(sep.join(c[i] for c in cols).rstrip() for i in range(h))


def named(name: str, M, aug: int | None = None) -> str:
    if _LATEX.get():
        return f"\\[{tex_name(name)} = {_tex_matrix(M.rows if isinstance(M, Matrix) else M, aug)}\\]"
    return hcat(f"{name} = ", fm(M, aug))


def named_many(*pairs, aug=None) -> str:
    """named_many(("A", A), ("B", B)) -> 'A = [..],  B = [..]' on one band."""
    if _LATEX.get():
        return "\\[" + r",\quad ".join(f"{tex_name(n)} = {_tex_matrix(M.rows if isinstance(M, Matrix) else M, aug)}"
                                       for n, M in pairs) + "\\]"
    blocks = []
    for k, (name, M) in enumerate(pairs):
        blocks.append(("   " if k else "") + f"{name} = ")
        blocks.append(fm(M, aug))
    return hcat(*blocks)


def flin(coeffs: Sequence, names: Sequence[str], zero: str = "0") -> str:
    """Linear expression: 2x - y + 3z."""
    out = ""
    for c, name in zip(coeffs, names):
        c = Fraction(c)
        if c == 0:
            continue
        a = abs(c)
        coef = "" if a == 1 and name else fs(a)
        if "/" in coef and name:
            coef = f"({coef})"
        term = f"{coef}{name}"
        if not out:
            out = (MINUS if c < 0 else "") + term
        else:
            out += (f" {MINUS} " if c < 0 else " + ") + term
    return out or zero


def _tex_lin(coeffs: Sequence, names: Sequence[str]) -> str:
    out = ""
    for c, name in zip(coeffs, names):
        c = Fraction(c)
        if c == 0:
            continue
        v = re.sub(r"^([a-zA-Z])(\d+)$", r"\1_{\2}", name)
        a = abs(c)
        term = ("" if a == 1 else tex_scalar(a)) + v
        out = (("-" if c < 0 else "") + term) if not out else out + (" - " if c < 0 else " + ") + term
    return out or "0"


def var_names(n: int) -> list[str]:
    if n <= 3:
        return ["x", "y", "z"][:n]
    if n == 4:
        return ["x", "y", "z", "w"]
    return [f"x{i + 1}" for i in range(n)]


def fsys(A: Matrix, b: Sequence, names: Sequence[str] | None = None) -> str:
    """A linear system written equation by equation."""
    names = names or var_names(A.n)
    if _LATEX.get():
        rows = [f"{_tex_lin(A.row(i), names)} &=& {tex_scalar(Fraction(b[i]))}" for i in range(A.m)]
        return "\\[\\left\\{\\begin{array}{rcl}" + r" \\ ".join(rows) + "\\end{array}\\right.\\]"
    lhs = [flin(A.row(i), names) for i in range(A.m)]
    w = max(len(s) for s in lhs)
    lines = [f"{lhs[i].rjust(w)} = {fs(Fraction(b[i]))}" for i in range(A.m)]
    if len(lines) == 1:
        return "{ " + lines[0]
    out = []
    for i, s in enumerate(lines):
        l = "⎧" if i == 0 else "⎩" if i == len(lines) - 1 else "⎨" if i == len(lines) // 2 and len(lines) % 2 else "⎪"
        out.append(f"{l} {s}")
    return "\n".join(out)


def fparam(point: Sequence | None, basis: Sequence[Sequence], params: str = "tsuv") -> str:
    """Parametric form (p) + t(w1) + s(w2), in the syntax the student types."""
    parts = []
    if point is not None and (any(x != 0 for x in point) or not basis):
        parts.append(fv(point))
    for k, w in enumerate(basis):
        parts.append(f"{params[k]}{fv(w)}")
    return " + ".join(parts)


def indent(text: str, n: int = 4) -> str:
    pad = " " * n
    return "\n".join(pad + line for line in text.split("\n"))


def reflow(text: str) -> str:
    """Undo the hard wrapping of lesson paragraphs so the terminal can wrap them itself.
    Kept on their own line: blank lines, bullets/markers, lines indented by 3+ spaces
    (formulas, aligned tables). Joined to the previous line: plain continuation lines and
    bullet continuations indented by exactly 2 spaces."""
    out: list[str] = []
    prev_joinable = False
    in_bullet = False
    for line in text.split("\n"):
        stripped = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        marker = stripped[:1] in "•-–" or stripped[:2].rstrip(")").isdigit() and stripped[1:2] in ").:" \
            or stripped.startswith(("Step", "Attenzione", "Check", "Output", "Input", "Passo", "Controllo"))
        if not stripped:
            out.append("")
            prev_joinable = in_bullet = False
            continue
        # inside a bullet only 2-space continuations join; outside, plain lines join
        cont = prev_joinable and not marker and (indent == 2 if in_bullet else indent == 0)
        if cont:
            out[-1] = out[-1].rstrip() + " " + stripped
        else:
            out.append(line)
            in_bullet = marker and stripped[:1] in "•-–"
        prev_joinable = indent <= 2 and not stripped.endswith(":")
    return "\n".join(out)
