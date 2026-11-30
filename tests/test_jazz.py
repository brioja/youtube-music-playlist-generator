import random

from ytm_classical.fantasy import Track
from ytm_classical.jazz import JAZZ, JazzGenerator, rejected


def test_rejects_percussion_solo_piano_vocal_and_spoken_titles():
    assert rejected("Caravan (Drum Solo)") == "percussion"
    assert rejected("Body and Soul (Solo Piano)") == "solo piano"
    assert rejected("Nuages (Vocal Version)") == "vocal"
    assert rejected("Band Introduction") == "spoken"
    assert rejected("Minor Swing", ["minor swing"]) == "blocklist"
    assert rejected("Song for My Father") is None  # "song" in a title is not a vocal credit
    assert rejected("Manoir de mes rêves (Instrumental Version with vocals removed)") is None


def test_feat_only_counts_when_it_names_a_singer():
    assert rejected("Satin Doll (feat. Ray Brown)") is None
    assert rejected("Cheek to Cheek (feat. Ella Fitzgerald)") == "vocal"
    assert rejected("Autumn Leaves (with Diana Krall)") == "vocal"


def test_unwanted_checks_album_artist_and_length():
    ok = Track("a", "Nuages", "Stochelo Rosenberg", "Seresta", 240)
    assert JAZZ.unwanted(ok) is None
    assert JAZZ.unwanted(Track("b", "Nuages", "Stochelo Rosenberg", "Seresta", 60)) == "length"
    assert JAZZ.unwanted(Track("c", "Nuages", "Jazz Manouche", "Ambiance for Boulangeries", 240)) == "album"
    assert JAZZ.unwanted(Track("d", "Nuages", "Art Blakey", "Seresta", 240)) == "album"


class FakeYT:
    def __init__(self, albums):
        self.albums = albums  # browseId -> (title, artist, track titles)

    def search(self, query, filter, limit):
        return [{"type": "Album", "title": t, "artists": [{"name": a}], "browseId": b}
                for b, (t, a, _) in self.albums.items()]

    def get_album(self, browse_id):
        title, artist, tracks = self.albums[browse_id]
        return {"title": title, "artists": [{"name": artist}],
                "tracks": [{"videoId": f"{browse_id}{i}", "title": t, "artists": [{"name": artist}],
                            "duration_seconds": 200} for i, t in enumerate(tracks)]}


def test_tuple_match_needs_every_part():
    yt = FakeYT({"A": ("Undercurrent", "Bill Evans & Jim Hall", ["My Funny Valentine"]),
                 "B": ("Sunday at the Village Vanguard", "Bill Evans", ["Gloria's Step"])})
    gen = JazzGenerator(yt, rng=random.Random(0), seeds=[("Bill Evans Jim Hall", ("bill evans", "jim hall"))])
    assert [t.title for t in gen.generate(10)] == ["My Funny Valentine"]


def test_same_tune_is_capped_across_artists():
    albums = {f"A{i}": (f"Album {i}", f"Guitarist {i}", ["Minor Swing", f"Original {i}"]) for i in range(6)}
    gen = JazzGenerator(FakeYT(albums), rng=random.Random(0), seeds=[("x", "album")])
    titles = [t.title for t in gen.generate(100)]
    assert titles.count("Minor Swing") == JAZZ.max_per_title
    assert len(titles) == 6 + JAZZ.max_per_title
