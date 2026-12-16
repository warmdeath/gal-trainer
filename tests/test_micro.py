"""Micro-topics: every generator in exactly one micro-topic of its topic, levels in range,
deterministic rebuilding from (micro, generator, seed)."""
import pytest

from gal.micro import BY_MICRO, MICROS, make, micro_of, order
from gal.topics import BY_ID, TOPICS


def test_every_topic_has_micro_topics():
    assert set(MICROS) == {t.id for t in TOPICS}


@pytest.mark.parametrize("t", TOPICS, ids=lambda t: t.id)
def test_generators_partitioned(t):
    keys = [g for m in MICROS[t.id] for g in m.gens]
    assert sorted(keys) == sorted(g.key for g in t.gens), "every generator in exactly one micro-topic"
    for m in MICROS[t.id]:
        assert m.id.startswith(t.id + ".") and m.topic == t.id
        assert 1 <= m.level <= 3
        assert m.title and m.gens
        for g in m.gens:
            assert micro_of(t.id, g) == m.id


def test_ids_unique_and_ordered():
    ids = order()
    assert len(ids) == len(set(ids)) == len(BY_MICRO)
    assert [BY_MICRO[i].topic for i in ids] == sorted((BY_MICRO[i].topic for i in ids),
                                                       key=lambda tid: [t.id for t in TOPICS].index(tid))


@pytest.mark.parametrize("mid", sorted(BY_MICRO))
def test_make_is_deterministic(mid):
    for seed in (1, 77, 123456):
        g1, e1 = make(mid, seed)
        g2, e2 = make(mid, seed, g1)
        assert g1 == g2 and g1 in BY_MICRO[mid].gens
        assert e1.prompt == e2.prompt and e1.topic == BY_MICRO[mid].topic
        assert all(p.answer.check(p.answer.typed()).ok for p in e1.parts)
    assert BY_ID[BY_MICRO[mid].topic]
