from __future__ import annotations

from conftest import make_track
from crate.naming import (
    Category,
    SearchMode,
    final_name,
    mix_from_filename,
    safe_filename,
    search_artist,
    search_title,
    strip_copy_suffix,
)


def test_search_title() -> None:
    plain = make_track("Where You Are - Original Mix")
    remix = make_track("Touched - Mahony Remix", "Louis Millne;Mahony")
    assert search_title(plain, SearchMode.BY_NAME) == "Where You Are (Extended Mix)"
    assert search_title(plain, SearchMode.ORIGINAL) == "Where You Are"
    assert search_title(remix, SearchMode.BY_NAME) == "Touched (Mahony Extended Remix)"
    assert search_title(remix, SearchMode.BY_LENGTH) == "Touched (Mahony Remix)"


def test_search_artist_drops_country() -> None:
    assert search_artist("Marian (BR)") == "Marian"
    assert search_artist("Fisher") == "Fisher"


def test_final_name() -> None:
    t = make_track("Where You Are - Original Mix", "John Summit;Hayla")
    assert final_name(t, Category.EXTENDED) == "John Summit, Hayla - Where You Are (Extended Mix)"
    assert final_name(t, Category.ORIGINAL) == "John Summit, Hayla - Where You Are (Original Mix)"
    assert final_name(t, Category.LONGER, "fisher_-_where_you_are_(club_mix)") == (
        "John Summit, Hayla - Where You Are (Club Mix)"
    )
    assert final_name(t, Category.LONGER, "where you are") == (
        "John Summit, Hayla - Where You Are (Original Mix)"
    )


def test_final_name_keeps_spotify_version() -> None:
    t = make_track("Losing It - Radio Edit", "Fisher")
    assert final_name(t, Category.ORIGINAL) == "Fisher - Losing It (Radio Edit)"


def test_final_name_remix_without_remixer_in_front() -> None:
    t = make_track("Touched - Mahony Remix", "Louis Millne;Mahony")
    assert final_name(t, Category.EXTENDED) == "Louis Millne - Touched (Mahony Extended Remix)"


def test_helpers() -> None:
    assert mix_from_filename("Artist - Song (Dub Mix)") == "Dub Mix"
    assert mix_from_filename("Artist - Song") == ""
    assert safe_filename('AC/DC: "Live"?') == "AC DC Live"
    assert strip_copy_suffix("Song (Extended Mix) (2)") == "Song (Extended Mix)"
