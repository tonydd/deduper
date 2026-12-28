"""Duplicate detection engine: size -> partial hash -> full SHA-1."""

from collections import defaultdict

from .hasher import PARTIAL_SIZE, hash_file
from .scanner import scan


def _group_by_hash(paths: list, partial: bool) -> dict:
    """Group paths by their hash. Returns only groups with >1 member."""
    groups = defaultdict(list)
    for p in paths:
        try:
            groups[hash_file(p, partial=partial)].append(p)
        except OSError:
            continue
    return {h: ps for h, ps in groups.items() if len(ps) > 1}


def find_duplicates(root: str, min_size: int = 1, progress_callback=None) -> list:
    """Find all duplicate files under root.

    Three-phase approach to minimize disk reads:
      1. Group by file size (stat only, no reads).
      2. Group candidates by partial hash (first 64 KiB).
      3. Group survivors by full SHA-1.

    Args:
        root: Root directory to scan.
        min_size: Minimum file size in bytes.
        progress_callback: Optional callable(phase, current, total).

    Returns:
        List of duplicate groups, each: {"size": int, "sha1": str, "files": [paths]}.
        Sorted by recoverable space (size * (copies - 1)), descending.
    """
    # Phase 1: group by size
    if progress_callback:
        progress_callback("scanning", 0, 0)
    by_size = scan(root, min_size=min_size)
    candidates = {s: paths for s, paths in by_size.items() if len(paths) > 1}
    n_candidates = sum(len(paths) for paths in candidates.values())

    # Phases 2+3: partial hash then full hash
    results = []
    done = 0
    for size, paths in candidates.items():
        for _, same_partial in _group_by_hash(paths, partial=True).items():
            if size <= PARTIAL_SIZE:
                # Partial hash covers the whole file; full hash of first is enough.
                try:
                    full_h = hash_file(same_partial[0], partial=False)
                    full_groups = {full_h: same_partial}
                except OSError:
                    continue
            else:
                full_groups = _group_by_hash(same_partial, partial=False)
            for h, ps in full_groups.items():
                results.append({"size": size, "sha1": h, "files": sorted(ps)})
        done += len(paths)
        if progress_callback:
            progress_callback("hashing", done, n_candidates)

    # Sort by recoverable space descending
    results.sort(key=lambda g: g["size"] * (len(g["files"]) - 1), reverse=True)
    return results
