"""Tests for core.scanner."""

import os

from core.scanner import scan, walk_files


def _make_file(path: str, content: bytes = b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)


def test_scan_groups_by_size(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "a.txt"), b"aa")
    _make_file(os.path.join(root, "sub", "b.txt"), b"bb")
    _make_file(os.path.join(root, "c.txt"), b"ccc")

    result = scan(root)
    # Two files of size 2, one of size 3
    assert result[2] == sorted([os.path.join(root, "a.txt"), os.path.join(root, "sub", "b.txt")])
    assert result[3] == [os.path.join(root, "c.txt")]


def test_scan_excludes_duplicates_dir(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "real.txt"), b"data")
    _make_file(os.path.join(root, "_DUPLICATES", "hidden.txt"), b"data")

    result = scan(root)
    all_paths = [p for paths in result.values() for p in paths]
    assert os.path.join(root, "real.txt") in all_paths
    assert os.path.join(root, "_DUPLICATES", "hidden.txt") not in all_paths


def test_scan_skips_empty_files_by_default(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "empty.txt"), b"")
    _make_file(os.path.join(root, "notempty.txt"), b"x")

    result = scan(root)
    all_paths = [p for paths in result.values() for p in paths]
    assert os.path.join(root, "empty.txt") not in all_paths
    assert os.path.join(root, "notempty.txt") in all_paths


def test_walk_files_yields_regular_files(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "a.txt"), b"a")
    _make_file(os.path.join(root, "sub", "b.txt"), b"b")

    files = list(walk_files(root))
    paths = [p for p, _ in files]
    assert len(paths) == 2
    assert os.path.join(root, "a.txt") in paths
    assert os.path.join(root, "sub", "b.txt") in paths
