import random

from ytm_classical import generator
from ytm_classical.generator import Generator


class FakeYT:
    """Every search returns 20 distinct numbered works by the searched composer."""

    def __init__(self):
        self.queries = []

    def search(self, query, filter, limit):
        self.queries.append(query)
        name = "Joseph Haydn"
        base = 20 * (len(self.queries) - 1)
        return [
            {"videoId": f"v{base + i}", "title": f"Symphony No. {base + i} in D: I. Allegro",
             "artists": [{"name": name}], "album": {"name": "Symphonies"}, "duration_seconds": 300}
            for i in range(20)
        ]


def test_big_playlist_raises_per_composer_cap_and_uses_generic_forms(monkeypatch):
    monkeypatch.setattr(generator, "SEARCH_WORKERS", 1)
    yt = FakeYT()
    gen = Generator(yt, composers=["Haydn"], per_composer=2, rng=random.Random(0))
    tracks = gen.generate(150)
    assert len(tracks) == 150
    assert len({t.video_id for t in tracks}) == 150
    own = set(gen.pool[0].forms)
    assert any(q.removeprefix("Joseph Haydn").strip() not in own for q in yt.queries)


def test_small_playlist_keeps_per_composer_cap():
    gen = Generator(FakeYT(), composers=["Haydn"], per_composer=2, rng=random.Random(0))
    assert len(gen.generate(2)) == 2
