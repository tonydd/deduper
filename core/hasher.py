"""File hashing utilities: partial (first 64KB) and full SHA-1."""

import hashlib

PARTIAL_SIZE = 64 * 1024  # 64 KiB
CHUNK = 1024 * 1024  # 1 MiB


def hash_file(path: str, partial: bool = False) -> str:
    """Compute SHA-1 of a file.

    Args:
        path: Absolute path to the file.
        partial: If True, hash only the first PARTIAL_SIZE bytes.

    Returns:
        Hex digest string.

    Raises:
        OSError: If the file cannot be read.
    """
    h = hashlib.sha1()
    with open(path, "rb") as f:
        if partial:
            h.update(f.read(PARTIAL_SIZE))
        else:
            while chunk := f.read(CHUNK):
                h.update(chunk)
    return h.hexdigest()


def human_size(n: int) -> str:
    """Format a byte count as a human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024
    return f"{n} TB"
