"""Find tracks that appear in more than one of your playlists and drop them from the older one.

YouTube Music doesn't say when a playlist was created, so "older" means further down the library
list, which YouTube orders by recent activity (newest first). A track counts as a duplicate when
another playlist has the same video, or the same title by the same artist under another video id.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .fantasy import Track, from_playlist
from .works import norm


@dataclass
class Playlist:
    id: str
    title: str
    entries: list[dict]  # as returned by ytmusicapi get_playlist, in playlist order


@dataclass
class Removal:
    playlist: Playlist
    entries: list[dict] = field(default_factory=list)
    kept_in: dict[str, str] = field(default_factory=dict)  # videoId -> title of the newer playlist that keeps it


def _keys(entry: dict) -> tuple[str, tuple[str, str] | None]:
    """(video id, title+artist key), the key being None when the title or artist is missing."""
    t = from_playlist([entry])
    if not t or not t[0].tune or not norm(t[0].artist):
        return entry.get("videoId") or "", None
    return t[0].video_id, t[0].key


def plan(playlists: list[Playlist]) -> list[Removal]:
    """playlists: newest first. Returns what to remove from each older playlist (empty ones left out)."""
    seen_ids: dict[str, str] = {}
    seen_keys: dict[tuple[str, str], str] = {}
    out = []
    for pl in playlists:
        removal, mine_ids, mine_keys = Removal(pl), {}, {}
        for e in pl.entries:
            vid, key = _keys(e)
            if not vid:
                continue
            owner = seen_ids.get(vid) or (seen_keys.get(key) if key else None)
            if owner:
                removal.entries.append(e)
                removal.kept_in[vid] = owner
            else:  # only newer playlists claim tracks; copies inside this one are left alone
                mine_ids.setdefault(vid, pl.title)
                if key:
                    mine_keys.setdefault(key, pl.title)
        seen_ids.update({k: v for k, v in mine_ids.items() if k not in seen_ids})
        seen_keys.update({k: v for k, v in mine_keys.items() if k not in seen_keys})
        if removal.entries:
            out.append(removal)
    return out
