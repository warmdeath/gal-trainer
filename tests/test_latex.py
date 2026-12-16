"""The browser's formulas: in latex_mode every generated matrix, system and Gauss step is LaTeX
that KaTeX typesets without errors, and no ASCII-art bracket is left in it. The terminal's output
is unchanged outside latex_mode."""
import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from gal.bank import TaskError, build, get_bank
from gal.core.fmt import fm, is_latex, latex_mode
from gal.core.matrix import Matrix
from gal.topics import TOPICS

SEG = re.compile(r"\\\((.+?)\\\)|\\\[(.+?)\\\]")
ART = re.compile(r"[⎡⎢⎣⎤⎥⎦⎧⎨⎩⎪]")
SEEDS = 12


def _texts(ex):
    yield ex.prompt
    yield from ex.solution
    yield ex.answer_text()
    for p in ex.parts:
        yield p.answer.show()


def collect() -> tuple[set, list]:
    segs, art = set(), []
    with latex_mode():
        exercises = []
        for t in TOPICS:
            for g in t.gens:
                for seed in range(SEEDS):
                    exercises.append(g(random.Random(seed)))
            exercises += [make() for make in t.examples]
        for it in get_bank().items.values():
            try:
                exercises.append(build(it))
            except TaskError:
                pass
        for ex in exercises:
            for text in _texts(ex):
                for line in str(text).split("\n"):
                    if ART.search(line):
                        art.append(line)
                    for m in SEG.finditer(line):
                        segs.add((m[1] if m[1] is not None else m[2], m[2] is not None))
    return segs, art


@pytest.fixture(scope="module")
def segments():
    return collect()


def test_latex_mode_is_scoped():
    A = Matrix([[1, 2], [3, 4]])
    plain = fm(A)
    with latex_mode():
        assert is_latex() and fm(A).startswith("\\(")
    assert not is_latex() and fm(A) == plain and "⎡" in plain


def test_no_ascii_art_left(segments):
    _, art = segments
    assert not art, art[:5]


def test_every_segment_typesets_with_katex(segments, tmp_path):
    segs, _ = segments
    assert len(segs) > 500
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    try:
        from gal.web import fetch_katex
        katex = fetch_katex()
    except Exception as e:
        pytest.skip(f"KaTeX not available ({e})")
    f = tmp_path / "segs.json"
    f.write_text(json.dumps(sorted(segs)), encoding="utf-8")
    out = subprocess.run([node, str(Path(__file__).parent / "e2e" / "katex_check.js"), str(katex), str(f)],
                         capture_output=True, text=True, timeout=300)
    res = json.loads(out.stdout.strip().splitlines()[-1])
    assert res["nfailed"] == 0, res["failed"]
    assert res["ok"] == len(segs)
