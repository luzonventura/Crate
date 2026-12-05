from __future__ import annotations

from pathlib import Path

from conftest import make_track
from crate.library import Decision, LibraryFile, exclude_own, find_copies, owned, words


def lib_file(name: str, artist_tag: str = "", title_tag: str = "") -> LibraryFile:
    path = Path("C:/Music") / name
    return LibraryFile(
        path=path,
        relative=name,
        ext=path.suffix.lstrip("."),
        artist_tag=artist_tag,
        title_tag=title_tag,
        duration=300,
        kbps=1411,
        size=1,
        words=words(f"{path.stem} {artist_tag} {title_tag}"),
        artist_known=bool(artist_tag) or " - " in path.stem,
    )


def levels(result: dict[str, list[dict[str, object]]], key: str) -> list[object]:
    return [c["level"] for c in result.get(key, [])]


def test_sure_match_by_title_and_artist() -> None:
    t = make_track("Where You Are - Original Mix", "John Summit;Hayla")
    files = [lib_file("Hayla - Where You Are.mp3"), lib_file("Other - Something.wav")]
    result = find_copies([t], files, {})
    assert levels(result, t.key) == ["sure"]
    assert owned(result[t.key])


def test_possible_when_file_has_no_artist() -> None:
    t = make_track("La Maldita", "Thalia")
    result = find_copies([t], [lib_file("La Maldita.mp3")], {})
    assert levels(result, t.key) == ["possible"]
    assert not owned(result[t.key])


def test_remix_does_not_count_as_original() -> None:
    t = make_track("Touched", "Louis Millne")
    result = find_copies([t], [lib_file("Louis Millne - Touched (Mahony Remix).wav")], {})
    assert t.key not in result


def test_specific_remix_needs_remixer() -> None:
    t = make_track("Touched - Mahony Remix", "Louis Millne;Mahony")
    files = [
        lib_file("Louis Millne - Touched (Original Mix).wav"),
        lib_file("Louis Millne - Touched (Mahony Remix).wav"),
    ]
    result = find_copies([t], files, {})
    assert [c["name"] for c in result[t.key]] == ["Louis Millne - Touched (Mahony Remix).wav"]


def test_decisions() -> None:
    t = make_track("La Maldita", "Thalia")
    f = lib_file("La Maldita.mp3")
    same = find_copies([t], [f], {t.key: {str(f.path): Decision.SAME}})
    assert levels(same, t.key) == ["confirmed"]
    different = find_copies([t], [f], {t.key: {str(f.path): Decision.DIFFERENT}})
    assert t.key not in different


def test_exclude_own(tmp_path: Path) -> None:
    own = tmp_path / "a.wav"
    other = tmp_path / "b.wav"
    copies = {"k": [{"path": str(own)}, {"path": str(other)}], "j": [{"path": str(own)}]}
    result = exclude_own(copies, {"k": own, "j": own})
    assert result == {"k": [{"path": str(other)}]}
