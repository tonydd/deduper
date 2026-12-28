"""Tests for core.duplicates."""

import os

from core.duplicates import find_duplicates


def _make_file(path: str, content: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)


def test_finds_duplicates(tmp_path):
    root = str(tmp_path)
    content = b"identical content"
    _make_file(os.path.join(root, "a.txt"), content)
    _make_file(os.path.join(root, "sub", "b.txt"), content)
    _make_file(os.path.join(root, "c.txt"), content)
    _make_file(os.path.join(root, "unique.txt"), b"different")

    groups = find_duplicates(root)
    assert len(groups) == 1
    group = groups[0]
    assert len(group["files"]) == 3
    assert group["size"] == len(content)
    assert len(group["sha1"]) == 40  # SHA-1 hex digest


def test_no_duplicates(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "a.txt"), b"aaa")
    _make_file(os.path.join(root, "b.txt"), b"bbb")

    groups = find_duplicates(root)
    assert groups == []


def test_excludes_quarantine_dir(tmp_path):
    root = str(tmp_path)
    content = b"same"
    _make_file(os.path.join(root, "orig.txt"), content)
    _make_file(os.path.join(root, "_DUPLICATES", "copy.txt"), content)

    groups = find_duplicates(root)
    # Only one file outside _DUPLICATES, so no duplicate group
    assert groups == []


def test_groups_sorted_by_recoverable_space(tmp_path):
    root = str(tmp_path)
    # Large file with 3 copies: 100 bytes * 2 = 200 recoverable
    big = b"B" * 100
    _make_file(os.path.join(root, "big1.bin"), big)
    _make_file(os.path.join(root, "big2.bin"), big)
    _make_file(os.path.join(root, "big3.bin"), big)
    # Small file with 2 copies: 10 bytes * 1 = 10 recoverable
    small = b"S" * 10
    _make_file(os.path.join(root, "small1.bin"), small)
    _make_file(os.path.join(root, "small2.bin"), small)

    groups = find_duplicates(root)
    assert len(groups) == 2
    # First group should be the big one (more recoverable space)
    assert groups[0]["size"] == 100
    assert groups[1]["size"] == 10
