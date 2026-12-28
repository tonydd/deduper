"""Tests for core.parallel_hash."""

import hashlib
import os

from core.parallel_hash import get_worker_count, hash_files_parallel, hash_files_parallel_grouped


def _make_file(path: str, content: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)


def test_get_worker_count():
    count = get_worker_count()
    assert count >= 1
    assert count == max(1, os.cpu_count() // 2)


def test_hash_files_parallel(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "a.txt"), b"hello")
    _make_file(os.path.join(root, "b.txt"), b"world")

    paths = [os.path.join(root, "a.txt"), os.path.join(root, "b.txt")]
    results = hash_files_parallel(paths, partial=False)

    assert results[paths[0]] == hashlib.sha1(b"hello").hexdigest()
    assert results[paths[1]] == hashlib.sha1(b"world").hexdigest()


def test_hash_files_parallel_grouped(tmp_path):
    root = str(tmp_path)
    _make_file(os.path.join(root, "a.txt"), b"same")
    _make_file(os.path.join(root, "b.txt"), b"same")
    _make_file(os.path.join(root, "c.txt"), b"different")

    paths = [
        os.path.join(root, "a.txt"),
        os.path.join(root, "b.txt"),
        os.path.join(root, "c.txt"),
    ]
    groups = hash_files_parallel_grouped(paths, partial=False)

    # Only one group with 2 members (a.txt and b.txt)
    assert len(groups) == 1
    group = list(groups.values())[0]
    assert len(group) == 2
    assert os.path.join(root, "a.txt") in group
    assert os.path.join(root, "b.txt") in group


def test_hash_files_parallel_empty():
    assert hash_files_parallel([]) == {}
