import random

from ytm_classical.fantasy import FantasyGenerator, Track, rejected


def test_rejects_combat_and_vocal_titles():
    assert rejected("Old Time Battles, Pt. 1") == "combat"
    assert rejected("Boss Fight: Raphael") == "combat"
    assert rejected("Harpy Song") == "vocal"
    assert rejected("The Power (Choral Version)") == "vocal"
    assert rejected("Dream Walk (Instrumental Version)") is None
    assert rejected("The Colors of Underdark") is None
    assert rejected("Down by the River", ["down by the river"]) == "blocklist"


def test_same_title_and_artist_is_a_duplicate_across_albums():
    a = Track("v1", "Main Theme (Remastered)", "Jeremy Soule", "Icewind Dale", 200)
    b = Track("v2", "Main Theme", "Jeremy Soule", "Icewind Dale Anthology", 210)
    assert a.key == b.key


class FakeYT:
    def search(self, query, filter, limit):
        return [
            {"type": "Album", "title": "Icewind Dale (Original Soundtrack)", "artists": [{"name": "Jeremy Soule"}],
             "browseId": "A1"},
            {"type": "Album", "title": "Icewind Dale Piano Covers", "artists": [{"name": "Someone"}],
             "browseId": "A2"},
            {"type": "Single", "title": "Icewind Dale Theme", "artists": [{"name": "Jeremy Soule"}],
             "browseId": "A3"},
        ]

    def get_album(self, browse_id):
        assert browse_id == "A1"
        titles = ["Kuldahar", "Battle in the Snow", "Kuldahar (Extended)", "Easthaven", "Sting"]
        return {"title": "Icewind Dale", "artists": [{"name": "Jeremy Soule"}],
                "tracks": [{"videoId": f"v{i}", "title": t, "artists": [{"name": "Jeremy Soule"}],
                            "duration_seconds": 30 if t == "Sting" else 180} for i, t in enumerate(titles)]}


def test_generate_filters_albums_tracks_and_duplicates():
    gen = FantasyGenerator(FakeYT(), rng=random.Random(0), seeds=[("Icewind Dale soundtrack", "icewind dale")],
                           song_seeds=[])
    assert sorted(t.title for t in gen.generate(100)) == ["Easthaven", "Kuldahar"]


def test_rejects_solo_piano_versions():
    assert rejected("Kuldahar (Piano Version)") == "piano"


def test_guest_artist_on_a_soundtrack_is_dropped():
    class YT(FakeYT):
        def get_album(self, browse_id):
            return {"title": "Icewind Dale", "artists": [{"name": "Jeremy Soule"}],
                    "tracks": [{"videoId": "a", "title": "Kuldahar", "artists": [{"name": "Jeremy Soule"}],
                                "duration_seconds": 180},
                               {"videoId": "b", "title": "Into the West", "artists": [{"name": "Annie Lennox"}],
                                "duration_seconds": 180}]}
    gen = FantasyGenerator(YT(), rng=random.Random(0), seeds=[("Icewind Dale soundtrack", "icewind dale")],
                           song_seeds=[])
    assert [t.title for t in gen.generate(10)] == ["Kuldahar"]


def test_refill_remembers_removed_tracks_and_tops_up_from_leftovers():
    from ytm_classical.fantasy import refill_plan

    def t(vid, title):
        return Track(vid, title, "Jeremy Soule", "Icewind Dale", 180)

    saved = [t("a", "Kuldahar"), t("b", "Easthaven"), t("c", "Lonelywood")]
    current = [saved[0], saved[2]]  # "Easthaven" removed by hand
    leftovers = [t("b2", "Easthaven (Extended)"), t("d", "Targos"), t("e", "Bryn Shander"), t("f", "Down by the River")]
    removed, add, rest = refill_plan(current, saved, leftovers, [], size=4, blocklist=["down by the river"])
    assert [x.title for x in removed] == ["Easthaven"]
    assert [x.title for x in add] == ["Targos", "Bryn Shander"]  # not the other Easthaven, not blocklisted
    assert rest == []


def test_unwanted_checks_length_album_and_title():
    from ytm_classical.fantasy import Track, unwanted
    ok = Track("a", "Elven Glade", "Composer", "Game OST", 200)
    assert unwanted(ok) is None
    assert unwanted(Track("b", "Elven Glade", "Composer", "Game OST", 90)) == "length"
    assert unwanted(Track("c", "la pioggia", "Joe Hisaishi", "NOSTALGIA -PIANO STORIES III-", 200)) == "album"
    assert unwanted(Track("d", "Gil on the Keys", "Composer", "Game OST", 200)) == "piano"


def test_refill_plan_does_not_count_a_relisted_track_as_removed():
    from ytm_classical.fantasy import Track, refill_plan
    added = Track("omv-id", "Elven Glade", "Composer", "Game OST", 200)
    listed = Track("atv-id", "Elven Glade", "Composer", "Game OST", 200)  # how YouTube shows it
    newly_removed, _, _ = refill_plan([listed], [added], [], [], 1)
    assert newly_removed == []


def test_rejects_martial_titles_with_calm_sounding_words():
    for title in ("Blood of My Blood", "Tetra's Wrath", "March of the Marauders", "Heroes of Solasta",
                  "Pay The Iron Price", "Mecha Warriors"):
        assert rejected(title) == "combat", title
    assert rejected("Hungry Wolf Tavern") is None
    assert rejected("Evening in the Shire") is None


def test_action_score_composers_are_unwanted():
    from ytm_classical.fantasy import Track, unwanted
    assert unwanted(Track("a", "Calm Theme", "Ramin Djawadi", "Some Album", 200)) == "album"
    assert unwanted(Track("b", "Calm Theme", "Derek Fiechter", "Some Album", 200)) is None


def test_refill_plan_does_not_count_a_song_version_swap_as_removed():
    from ytm_classical.fantasy import Track, refill_plan
    saved = [Track("omv", "Nepali Folk Music - Kathmandu", "Brandon Fiechter", "", 220),
             Track("omv2", "Dragonback Flight | Soundtrack #houseofthedragon", "Fanmade Studio", "", 150),
             Track("gone", "Sea Ghosts", "Derek Fiechter", "Deep Sea Realms", 225)]
    current = [Track("atv", "Kathmandu", "Derek Fiechter", "Nepal", 221),
               Track("atv2", "Dragonback Flight", "Fanmade Studio", "Dragons", 150)]
    newly_removed, _, _ = refill_plan(current, saved, [], [], 3)
    assert [t.title for t in newly_removed] == ["Sea Ghosts"]


def test_a_shared_single_word_is_not_a_swap():
    from ytm_classical.fantasy import Track, refill_plan
    saved = [Track("a", "Symphonic Metal - Arcane Wonder Worker", "Adrian von Ziegler", "", 200),
             Track("b", "Calm Before the Storm", "TPR", "", 200)]
    current = [Track("c", "Wonder", "BrunuhVille", "", 210),
               Track("d", "Calm Before The Storm", "Marcin Przybyłowicz", "", 200)]
    newly_removed, _, _ = refill_plan(current, saved, [], [], 2)
    assert len(newly_removed) == 2


def test_novelty_albums_and_fan_reuploads_are_unwanted():
    from ytm_classical.fantasy import Track, unwanted
    assert unwanted(Track("a", "Santa's Sleigh", "Derek Fiechter", "Christmas at the North Pole III", 212)) == "album"
    assert unwanted(Track("b", "Sea Ghosts", "Derek Fiechter", "Deep Sea Realms", 225)) == "album"
    assert unwanted(Track("c", "Peach Blossoms in Spring", "Derek Fiechter", "Chinese Spa", 203)) == "album"
    assert unwanted(Track("d", "Spiritfarer", "Max LL", "Spiritfarer (Original Soundtrack)", 198)) == "album"
    assert unwanted(Track("e", "Seasmoke", "Jeremy Brauns", "House of The Dragon", 264)) == "album"
    assert unwanted(Track("f", "Cry of the Abyss", "NCSOUND", "Lineage W", 153)) == "album"
    assert unwanted(Track("g", "Spaceport", "Derek Fiechter", "Space Station", 200)) is None


def test_modern_scifi_and_new_age_albums_are_unwanted():
    from ytm_classical.fantasy import Track, unwanted
    for album in ("Oktoberfest", "The Coffee Shop", "Night at the Carnival III", "World of Wonders III",
                  "Sci-Fi Ambiences and Atmospheres, Vol. 1, Pt. 2", "RPG / Modern Ambiences, Vol. 1, Pt. 1",
                  "Starbreaker (Original Game Soundtrack)", "Celtic Chillout Beats",
                  "Astral Journeys: A Window To The Soul", "Kingdoms & Conquerors"):
        assert unwanted(Track("a", "Calm Theme", "Michael Ghelfi", album, 200)) == "album", album
    for album in ("RPG / D&D Ambiences and Atmospheres, Vol. 4, Pt. 2", "World of Warcraft: Taverns of Azeroth",
                  "Medieval Fantasy Libraries"):
        assert unwanted(Track("b", "Calm Theme", "Michael Ghelfi", album, 200)) is None, album


def test_swap_matching_ignores_apostrophes_and_brackets():
    from ytm_classical.fantasy import Track, _same_tune
    t = lambda title: Track("x", title, "A", "", 200)
    assert _same_tune(t("Aurora’s Eve"), t("Aurora's Eve"))
    assert _same_tune(t("Dark Magic Music - Salems Heir"), t("Salem's Heir"))
    assert _same_tune(t("Daughter of the Dark God (OCTOPATH TRAVELER Original Soundtrack) 【Audio】"),
                      t("魔神の血を継ぐ者 - Daughter of the Dark God"))
    assert _same_tune(t("Celtic Music - Faerie Vale"), t("Faerie Vale"))
    assert not _same_tune(t("Forest Dance"), t("Forest Dancer"))
