from collections import Counter
import random

from ytm_classical.fantasy import Track
from ytm_classical.microtonal import MICROTONAL, MicrotonalGenerator, names_tuning, rejected


def test_titles_must_name_a_tuning_other_than_12edo():
    assert names_tuning("Mike Battaglia | Infant Eyes [Wayne Shorter] (31-EDO, Lumatone)")
    assert names_tuning("Misty (19-TET transcription)")
    assert names_tuning("Pure Shades of Feeling | AJI (Adaptive Just Intonation)")
    assert names_tuning("String Quartet No. 10 in Sixth-tone System, Op. 80")
    assert not names_tuning("Comparison of chords in 12edo")
    assert not names_tuning("Vinicius Chagas 5tet tributo")  # a jazz quintet, not 5-TET


def test_temperament_names_need_context():
    assert not names_tuning("Never Pet A Porcupine Never Pet A Porcupine")
    assert not names_tuning("Mavila Penevi Rupe")  # a Sri Lankan song
    assert not names_tuning("CA PHE QUOC DAN DEM 30 TET 19")  # Tết, the Vietnamese new year
    assert not names_tuning("Stella By Starlight MBB 5 tet")
    assert not names_tuning("I Pine to Be on Her Mind Conversations in Equal Temperament, Vol. 2")
    assert not names_tuning("Bach twelve tone equal temperament BWV881")
    assert names_tuning("Porcupine temperament study")
    assert names_tuning("A Little Christmas Song Medley in Mavila")
    assert names_tuning("Blame (19 TET)")
    assert names_tuning("Tayyar for Fokker organ")
    assert names_tuning("wind farm in 19 equal temperament")
    assert rejected("Never Pet A Porcupine") == "no tuning"
    assert rejected("G.30 Magic Porcupine (22 edo)") is None
    assert rejected("45 Tet Festival_Mua Xuan Cua Me_Hoang Phong_6min01") == "junk"


def test_rejects_drums_vocals_talk_and_maqam():
    assert rejected("Microtonal Acid Dub, Pt. 4") == "percussion"
    assert rejected("Heavy Microtonal Math Rock Odyssey") == "percussion"
    assert rejected("Cross Lights feat. galaco (53EDO)") == "vocal"
    assert rejected("Fabio Costa: for Orchestra & Alto Solo | 31-ED2") == "vocal"
    assert rejected("Microtonal guitar tutorial: what is 24edo?") == "talk"
    assert rejected("Ney taksim in 24-TET") == "regional"
    assert rejected("Olive Flamenco (11 EDO)") == "regional"
    assert rejected("Male tanpura drone in A (just intonation)") == "regional"
    assert rejected("Strange Shruti Microtonal Drone #shrutibox") == "regional"
    assert rejected("موسيقى 24edo") == "regional"
    assert rejected("Singing Bowls 704 Hz") == "vocal" or rejected("Singing Bowls 704 Hz") == "junk"
    assert rejected("Ab Major Chord 443 - Just Intonation IMPROVE YOUR INTONATION!") == "junk"


def test_keeps_the_seed_tracks():
    for t in ("Mike Battaglia - \"House of the Rising Sun\" (Full Performance, 31-EDO, Lumatone Artist Series)",
              "Practicing 15edo", "Prelude no. __ in 15edo for microtonal piano",
              "Hiroki Naito - Serenade for Harp and Strings (24 tone microtonal music/24EDO)",
              "Chopin \"Waterfall\" Etude Op. 10, No. 1 but it's Microtonal (31-EDO, 31-TET)",
              "Microtonal Fantasy"):
        assert rejected(t) is None, t


def test_unwanted_checks_artist():
    assert MICROTONAL.unwanted(Track("a", "Gleam", "Sevish", "Harmony Hacker", 240)) == "album"
    assert MICROTONAL.unwanted(Track("b", "Many Paths (31edo)", "Luke Palmer", "", 240)) is None


class FakeYT:
    def __init__(self, results):
        self.results = results

    def search(self, query, filter, limit):
        return self.results if filter == "videos" else []

    def get_playlist(self, playlist_id, limit):
        return {"tracks": self.results}


def video(vid, title, artist, secs=200):
    return {"videoId": vid, "title": title, "artists": [{"name": artist}], "duration_seconds": secs}


def test_video_search_needs_a_tuning_or_a_trusted_channel():
    yt = FakeYT([video("1", "Lullaby and Dream (31 edo)", "Luke Palmer"),
                 video("2", "Heart and Soul", "Luke Palmer"),  # trusted channel
                 video("3", "Heart and Soul", "Some Pianist"),  # no tuning named
                 video("4", "Rhythm of the Night (31edo)", "King Gizzard & The Lizard Wizard")])
    gen = MicrotonalGenerator(yt, rng=random.Random(0), seeds=[], queries=["31edo"], playlists=[])
    assert sorted(t.video_id for t in gen.generate(10)) == ["1", "2"]


def test_one_artist_is_capped():
    yt = FakeYT([video(str(i), f"Fugue {i} in 31edo", "Claudi Meneghin") for i in range(80)])
    gen = MicrotonalGenerator(yt, rng=random.Random(0), seeds=[], queries=["31edo"], playlists=[])
    picks = gen.generate(MICROTONAL.max_per_artist)
    assert len(picks) == MICROTONAL.max_per_artist
    assert len(gen.generate(100)) == 80  # over the cap only when there's nothing else to fill with


def test_the_cap_rises_evenly_when_the_playlist_would_be_short():
    yt = FakeYT([video(f"{a}{i}", f"Fugue {i} in 31edo", a) for a in ("Ann", "Bob") for i in range(70)])
    gen = MicrotonalGenerator(yt, rng=random.Random(0), seeds=[], queries=["31edo"], playlists=[])
    picks = gen.generate(2 * MICROTONAL.max_per_artist + 10)
    assert sorted(Counter(t.artist for t in picks).values()) == [65, 65]



def test_curated_playlists_skip_the_tuning_check_but_not_the_rest():
    yt = FakeYT([video("1", "Two Chord Revery", "Neil Thornock"),
                 video("2", "Short", "Neil Thornock", secs=30),
                 video("3", "Gleam", "Sevish"),
                 video("4", "Drum Solo", "Neil Thornock")])
    gen = MicrotonalGenerator(yt, rng=random.Random(0), seeds=[], queries=[], playlists=["PLx"])
    assert [t.video_id for t in gen.generate(10)] == ["1"]


def test_ancient_greek_tunings_count():
    assert names_tuning("Meditation in Archytas Soft Lydian Diatonic")
    assert names_tuning("Hans-André Stamm Pavane on the Enharmonic Tetrachord")
    assert names_tuning("Septimal Harmony: Next Girl")


def test_drone_music_is_out_but_a_melody_over_a_drone_is_not():
    assert rejected("Harmonium #1") == "drone"
    assert rejected("Swell Piece #2") == "drone"
    assert rejected("FORERUNNER II | Microtonal Drone (14-Minute One-Take)") == "drone"
    assert rejected("End Permian (47-Limit JI microtonal dark ambient)") == "drone"
    assert rejected("50-equal Luma: some contrapuntal ideas over a drone on A") is None
    assert rejected("Lumatone Improvisation in 7-limit just intonation tuning with sine tone drone.") is None
    assert rejected("64 Studies for 6 Harps: Study No. 1") is None


def test_drone_albums_and_composers_are_pruned():
    harmonium = Track("v1", "Harmonium #1", "Scordatura Ensemble", "James Tenney: Harmonium", 633)
    postal = Track("v2", "Koan", "Barton Workshop", "James Tenney: Postal Pieces", 600)
    niblock = Track("v3", "Unmounted Two", "Phill Niblock", "Touch Five", 900)
    radigue = Track("v4", "Occam IV", "Éliane Radigue", "Occam Ocean", 1200)
    harps = Track("v5", "Study No. 1", "Ensemble", "James Tenney: 64 Studies for 6 Harps", 300)
    assert all(MICROTONAL.unwanted(t) for t in (harmonium, postal, niblock, radigue))
    assert MICROTONAL.unwanted(harps) is None


def test_ambient_practice_pads_are_out():
    from ytm_classical.microtonal import rejected
    assert rejected("19-EDO E minor (meantone) - Ambient Pad") is not None
    assert rejected("16-EDO Mavila [7] Ambient pad for guitar modes practice") is not None


def test_xotla_is_out():
    from ytm_classical.fantasy import Track
    from ytm_classical.microtonal import MICROTONAL
    assert MICROTONAL.unwanted(Track("a", "Whorl Winds [17edo]", "Xotla Music", "", 200)) == "album"
