"""Tests for core.mover."""

import json
import os

from core.mover import move_files, move_to_quarantine, undo


def _make_file(path: str, content: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)


def test_move_to_quarantine(tmp_path):
    root = str(tmp_path)
    content = b"duplicate content"
    _make_file(os.path.join(root, "orig.txt"), content)
    _make_file(os.path.join(root, "sub", "copy.txt"), content)

    groups = [{"size": len(content), "sha1": "x", "files": [
        os.path.join(root, "orig.txt"),
        os.path.join(root, "sub", "copy.txt"),
    ]}]

    result = move_to_quarantine(root, groups)
    assert result["moved"] == 1
    assert result["errors"] == []

    # The shortest path (orig.txt) is kept, copy.txt is moved
    assert os.path.isfile(os.path.join(root, "orig.txt"))
    assert not os.path.isfile(os.path.join(root, "sub", "copy.txt"))
    quarantined = os.path.join(root, "_DUPLICATES", "sub", "copy.txt")
    assert os.path.isfile(quarantined)

    # Journal exists and is valid
    with open(result["journal"]) as f:
        entries = [json.loads(line) for line in f]
    assert len(entries) == 1


def test_move_files_to_destination(tmp_path):
    src_dir = tmp_path / "src"
    dest_dir = tmp_path / "dest"
    _make_file(str(src_dir / "file1.txt"), b"one")
    _make_file(str(src_dir / "file2.txt"), b"two")

    sources = [str(src_dir / "file1.txt"), str(src_dir / "file2.txt")]
    result = move_files(sources, str(dest_dir))
    assert result["moved"] == 2
    assert result["errors"] == []
    assert os.path.isfile(str(dest_dir / "file1.txt"))
    assert os.path.isfile(str(dest_dir / "file2.txt"))
    assert not os.path.isfile(str(src_dir / "file1.txt"))


def test_move_files_avoids_overwrite(tmp_path):
    src_dir = tmp_path / "src"
    dest_dir = tmp_path / "dest"
    _make_file(str(src_dir / "file.txt"), b"new")
    _make_file(str(dest_dir / "file.txt"), b"existing")

    result = move_files([str(src_dir / "file.txt")], str(dest_dir))
    assert result["moved"] == 1
    # Original destination file is preserved, new one gets a suffix
    assert os.path.isfile(str(dest_dir / "file.txt"))
    with open(str(dest_dir / "file.txt"), "rb") as f:
        assert f.read() == b"existing"
    # The moved file got a renamed destination (exclude the journal file)
    moved = [f for f in os.listdir(str(dest_dir))
             if f != "file.txt" and not f.startswith(".deduper_journal")]
    assert len(moved) == 1
    assert moved[0].startswith("file_")


def test_undo_restores_files(tmp_path):
    root = str(tmp_path)
    content = b"duplicate"
    _make_file(os.path.join(root, "orig.txt"), content)
    _make_file(os.path.join(root, "copy.txt"), content)

    groups = [{"size": len(content), "sha1": "x", "files": [
        os.path.join(root, "orig.txt"),
        os.path.join(root, "copy.txt"),
    ]}]

    result = move_to_quarantine(root, groups)
    assert result["moved"] == 1

    # Undo
    undo_result = undo(result["journal"])
    assert undo_result["restored"] == 1
    assert os.path.isfile(os.path.join(root, "copy.txt"))
    assert not os.path.isfile(os.path.join(root, "_DUPLICATES", "copy.txt"))


def test_move_files_undo(tmp_path):
    src_dir = tmp_path / "src"
    dest_dir = tmp_path / "dest"
    _make_file(str(src_dir / "file.txt"), b"content")

    result = move_files([str(src_dir / "file.txt")], str(dest_dir))
    assert result["moved"] == 1

    undo_result = undo(result["journal"])
    assert undo_result["restored"] == 1
    assert os.path.isfile(str(src_dir / "file.txt"))
