"""Tests for core.hasher."""

import hashlib

from core.hasher import hash_file, human_size


def test_hash_file_full(tmp_path):
    f = tmp_path / "test.txt"
    f.write_bytes(b"hello world")
    expected = hashlib.sha1(b"hello world").hexdigest()
    assert hash_file(str(f)) == expected


def test_hash_file_partial(tmp_path):
    f = tmp_path / "big.bin"
    data = b"A" * (128 * 1024)  # 128 KiB
    f.write_bytes(data)
    expected = hashlib.sha1(data[: 64 * 1024]).hexdigest()
    assert hash_file(str(f), partial=True) == expected


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(512) == "512 B"
    assert human_size(1024) == "1.0 KB"
    assert human_size(1024 * 1024) == "1.0 MB"
