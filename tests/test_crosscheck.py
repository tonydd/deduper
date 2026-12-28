"""Tests for core.crosscheck."""

import os

from core.crosscheck import crosscheck


def _make_file(path: str, content: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)


def test_file_present_in_target(tmp_path):
    a = tmp_path / "A"
    b = tmp_path / "B"
    content = b"shared content"
    _make_file(str(a / "file.txt"), content)
    _make_file(str(b / "copy.txt"), content)  # same content, different name

    result = crosscheck(str(a), [str(b)])
    assert len(result["present"]) == 1
    assert result["present"][0][0] == str(a / "file.txt")
    assert result["present"][0][1] == str(b / "copy.txt")
    assert result["absent"] == []


def test_file_absent_from_target(tmp_path):
    a = tmp_path / "A"
    b = tmp_path / "B"
    _make_file(str(a / "only_a.txt"), b"unique to A")
    _make_file(str(b / "other.txt"), b"different content")

    result = crosscheck(str(a), [str(b)])
    assert result["present"] == []
    assert len(result["absent"]) == 1
    assert result["absent"][0] == str(a / "only_a.txt")


def test_multiple_targets(tmp_path):
    a = tmp_path / "A"
    b1 = tmp_path / "B1"
    b2 = tmp_path / "B2"
    _make_file(str(a / "f1.txt"), b"content one")
    _make_file(str(a / "f2.txt"), b"content two")
    _make_file(str(b1 / "copy1.txt"), b"content one")
    _make_file(str(b2 / "copy2.txt"), b"content two")

    result = crosscheck(str(a), [str(b1), str(b2)])
    assert len(result["present"]) == 2
    assert result["absent"] == []


def test_source_not_compared_to_itself(tmp_path):
    # Target B contains A as a subdirectory — files in A should not match themselves
    root = tmp_path / "root"
    a = root / "A"
    _make_file(str(a / "file.txt"), b"content")

    result = crosscheck(str(a), [str(root)])
    # The only file in root is the one in A itself; it should be absent
    assert result["present"] == []
    assert len(result["absent"]) == 1


def test_extension_filter(tmp_path):
    a = tmp_path / "A"
    b = tmp_path / "B"
    _make_file(str(a / "song.mp3"), b"audio")
    _make_file(str(a / "doc.txt"), b"text")
    _make_file(str(b / "song_copy.mp3"), b"audio")
    _make_file(str(b / "doc_copy.txt"), b"text")

    result = crosscheck(str(a), [str(b)], exts=(".mp3",))
    assert len(result["present"]) == 1
    assert result["present"][0][0].endswith(".mp3")
