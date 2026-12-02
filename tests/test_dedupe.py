from ytm_classical.dedupe import Playlist, plan


def e(vid, title, artist="A", set_id=None):
    return {"videoId": vid, "title": title, "artists": [{"name": artist}], "album": {"name": "X"},
            "duration_seconds": 200, "setVideoId": set_id or f"s{vid}"}


def test_duplicates_come_out_of_the_older_playlist_only():
    new = Playlist("n", "New", [e("1", "Song"), e("2", "Other")])
    old = Playlist("o", "Old", [e("1", "Song"), e("3", "Unique")])
    (r,) = plan([new, old])
    assert r.playlist.id == "o" and [x["videoId"] for x in r.entries] == ["1"]
    assert r.kept_in == {"1": "New"}


def test_same_title_and_artist_under_another_video_id_counts():
    new = Playlist("n", "New", [e("1", "Main Theme (Remastered)", "Soule")])
    old = Playlist("o", "Old", [e("9", "Main Theme", "Soule"), e("8", "Main Theme", "Someone Else")])
    (r,) = plan([new, old])
    assert [x["videoId"] for x in r.entries] == ["9"]


def test_three_playlists_keep_the_newest_copy_and_repeats_inside_one_stay():
    a = Playlist("a", "A", [e("1", "S")])
    b = Playlist("b", "B", [e("1", "S"), e("2", "T"), e("2", "T", set_id="again")])
    c = Playlist("c", "C", [e("2", "T"), e("1", "S")])
    out = {r.playlist.id: [x["videoId"] for x in r.entries] for r in plan([a, b, c])}
    assert out == {"b": ["1"], "c": ["2", "1"]}  # B's own repeat of 2 is not between playlists


def test_no_duplicates_means_no_removals():
    assert plan([Playlist("a", "A", [e("1", "S")]), Playlist("b", "B", [e("2", "T")])]) == []
