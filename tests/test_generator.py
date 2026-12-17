import random

import pytest
from ytmusicapi.exceptions import YTMusicServerError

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


from ytm_classical.generator import solo_piano_text, vocal_text


def test_vocal_text():
    for t in ["Mass in B minor", "Winterreise: Gute Nacht (Lied)", "Requiem, K. 626", "Ave Maria",
              "Dido and Aeneas: When I am laid in earth (soprano)"]:
        assert vocal_text(t), t
    for t in ["Songs Without Words, Op. 19", "Symphony No. 5", "Lieder ohne Worte", "Overture to Don Giovanni"]:
        assert not vocal_text(t), t


def test_solo_piano_text():
    for t in ["Piano Sonata No. 14", "Nocturne Op. 9 No. 2", "Intermezzo Op. 117", "Songs Without Words",
              "Prélude, choral et fugue"]:
        assert solo_piano_text(t), t
    for t in ["Piano Trio No. 2", "Piano Concerto No. 1", "Sonate pour alto et piano", "Organ prelude",
              "Chorale Prelude BWV 639", "Prélude à l'après-midi d'un faune", "Images pour orchestre",
              "Violin Sonata No. 9"]:
        assert not solo_piano_text(t), t


def test_filters_drop_bare_and_unwanted_forms():
    gen = Generator(FakeYT(), composers=["Schubert"], instrumental=True, solo_piano=False)
    forms = {f for _, f in gen._queries()}
    assert "" not in forms and "lieder" not in forms and "impromptu" not in forms
    assert "string quartet" in forms


def test_refill_plan_removes_unwanted_and_adds_new_works(monkeypatch):
    monkeypatch.setattr(generator, "SEARCH_WORKERS", 1)
    gen = Generator(FakeYT(), composers=["Haydn"], per_composer=2, rng=random.Random(0),
                    instrumental=True, solo_piano=False)
    current = [("v0", "Symphony No. 0 in D: I. Allegro Symphonies", None, ["Joseph Haydn"]),
               ("v1", "Symphony No. 1 in D: I. Allegro Symphonies (soprano)", None, ["Joseph Haydn"]),
               ("song", "Wie Ulfru fischt, D.525", None, ["Wiener Sängerknaben"]),
               # Missed by this run's searches with nothing to say it's sung: stays (it was found by an
               # allowed search when it was added)
               ("lied", "Gretchen am Spinnrade, D. 118", None, ["Elly Ameling"])]
    remove, add = gen.refill_plan(current, 10)
    assert remove == ["v1", "song"]
    assert len(add) == 8
    assert "v0" not in {t.video_id for t in add}
    assert len({t.work for t in add}) == 8


def test_refill_keeps_a_track_this_runs_searches_missed(monkeypatch):
    from ytm_classical.works import work_id
    monkeypatch.setattr(generator, "SEARCH_WORKERS", 1)
    gen = lambda: Generator(FakeYT(), composers=["Haydn"], per_composer=2, rng=random.Random(0),
                            instrumental=True, solo_piano=False)
    title = "Symphony No. 5 in D: I. Allegro"
    missed = ("other-id", f"{title} Symphonies", work_id(title, ["Joseph Haydn"], "Symphonies"), ["Joseph Haydn"])
    _, without = gen().refill_plan([], 1000)
    remove, add = gen().refill_plan([missed], 1000)
    assert remove == [] and len(add) == 999
    assert "v5" in {t.video_id for t in without}
    assert "v5" not in {t.video_id for t in add}  # the kept track's work isn't added again


def test_instrumental_needs_evidence_and_drops_vocal_only_composers():
    gen = Generator(FakeYT(), instrumental=True)
    assert "Giovanni Pierluigi da Palestrina" not in {c.name for c in gen.pool}
    assert gen._unwanted("Sweet stay a while Dowland: Ayres") == "not clearly instrumental"
    assert gen._unwanted("Quartet in C, Op. 74: I. Allegro Haydn: String Quartets") is None


def test_min_minutes_skips_fragments():
    from ytm_classical.generator import Track
    from ytm_classical.works import work_id
    gen = Generator(FakeYT(), min_minutes=2)
    short = Track("v", "Gigue", ["Bach"], "Suites", 90, work_id("Johann Sebastian Bach", "Gigue"))
    assert gen._blocked(short) == "too short"


def test_imported_composers_search_only_their_own_works():
    gen = Generator(FakeYT(), composers=["Glazunov"])
    composer = gen.pool[0]
    assert not composer.generic
    assert {f for _, f in gen._queries()} == set(composer.forms)


def test_ensemble_named_after_a_composer_is_not_the_composer():
    from ytm_classical.works import find_composer
    assert find_composer("Quartet in G", ["Alban Berg Quartett", "Joseph Haydn"]).name == "Joseph Haydn"


def test_filler_choirs_and_talk_are_dropped():
    from ytm_classical.generator import choir_artist, to_track

    def result(title, *artists, album=""):
        return {"videoId": "v", "title": title, "artists": [{"name": a} for a in artists],
                "album": {"name": album}, "duration_seconds": 300}

    assert to_track(result("Minuet of the Silver Moon", "COB", "Pyotr Ilyich Tchaikovsky", "Claude Debussy",
                           "Antonio Vivaldi")) is None
    assert to_track(result("An American in Paris", "Leonard Bernstein", "George Gershwin")) is not None
    assert to_track(result("Howard Hanson's After-Concert Remarks", "Howard Hanson")) is None
    assert to_track(result("Symphony No. 1 in C Minor, Op. 68: I. Un poco sostenuto",
                           "Classical Ballet Music Academy", "Johannes Brahms",
                           album="Classical Ballet Class Music")) is None
    assert choir_artist("Windsbacher Knabenchor") and choir_artist("Kenneth Jewell Chorale")
    assert not choir_artist("Orchestra and Chorus of Covent Garden") and not choir_artist("Anchor Ensemble")
    gen = Generator(FakeYT(), instrumental=True)
    t = to_track(result("Szymanowski: Symphony No. 3, Op. 27: I. Moderato", "Kenneth Jewell Chorale",
                        "Detroit Symphony Orchestra", "Karol Szymanowski"))
    assert gen._blocked(t) == "choir or singer credited"


def test_refill_keeps_a_found_track_whose_title_names_no_instrument(monkeypatch):
    monkeypatch.setattr(generator, "SEARCH_WORKERS", 1)

    class YT(FakeYT):
        def search(self, query, filter, limit):
            return [{"videoId": "dj", "title": "Don Juan, Op. 20", "artists": [{"name": "Richard Strauss"}],
                     "album": {"name": "Tone Poems"}, "duration_seconds": 1000}] if "symphonic poem" in query else []

    gen = Generator(YT(), composers=["Richard Strauss"], rng=random.Random(0), instrumental=True, solo_piano=False)
    remove, _ = gen.refill_plan([("dj", "Don Juan, Op. 20 Tone Poems", None, ["Richard Strauss"])], 1)
    assert remove == []


def test_refill_raises_the_composer_cap_only_to_fill(monkeypatch):
    monkeypatch.setattr(generator, "SEARCH_WORKERS", 1)
    gen = lambda: Generator(FakeYT(), composers=["Haydn"], per_composer=2, rng=random.Random(0),
                            instrumental=True, solo_piano=False)
    g = gen()
    picks, _ = g.all_candidates()
    cap = max(g.per_composer, -(-2 * 10 // len(g.pool)))
    _, add = gen().refill_plan([], len(picks))  # far more than the cap allows one composer
    assert len(add) == len(picks) > cap


def test_search_rides_out_a_server_error_but_not_an_outage(monkeypatch):
    monkeypatch.setattr(generator.time, "sleep", lambda s: None)

    class Flaky(FakeYT):
        failures = 2

        def search(self, query, filter, limit):
            if self.failures:
                self.failures -= 1
                raise YTMusicServerError("Server returned HTTP 500: Internal Server Error.")
            return super().search(query, filter, limit)

    yt = Flaky()
    gen = Generator(yt, composers=["Haydn"])
    assert len(gen.search(gen.pool[0], "symphony")) == 20
    yt.failures = 100
    with pytest.raises(YTMusicServerError):
        gen.search(gen.pool[0], "symphony")
