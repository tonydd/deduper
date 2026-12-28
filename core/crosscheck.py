"""Cross-directory content check: which files from A exist in B (or more folders)."""

import os
from collections import defaultdict

from .hasher import PARTIAL_SIZE, hash_file
from .scanner import walk_files


class _Hasher:
    """Caches hashes to avoid recomputation."""

    def __init__(self):
        self.cache = {}

    def get(self, path: str, partial: bool):
        key = (path, partial)
        if key not in self.cache:
            try:
                self.cache[key] = hash_file(path, partial=partial)
            except OSError:
                self.cache[key] = None
        return self.cache[key]


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root + os.sep)


def crosscheck(
    source: str,
    targets: list,
    exts: tuple = None,
    progress_callback=None,
) -> dict:
    """Check which files from source exist (by content) in any target.

    Args:
        source: Directory A to check.
        targets: List of directories B (one or more).
        exts: Optional tuple of extensions to filter source files (e.g. (".mp3",)).
        progress_callback: Optional callable(current, total, present, absent).

    Returns:
        dict with keys:
          - "present": list of (source_path, matched_target_path)
          - "absent": list of source paths not found in any target
          - "errors": list of source paths that could not be read
    """
    source = os.path.abspath(source)
    targets = [os.path.abspath(t) for t in targets]

    # Phase 1: index targets by size
    if progress_callback:
        progress_callback(0, 0, 0, 0)
    b_by_size = defaultdict(list)
    seen = set()
    for tpath in targets:
        for p, s in walk_files(tpath):
            if _under(p, source):
                continue  # never compare a file to itself
            if p in seen:
                continue  # overlapping targets
            seen.add(p)
            b_by_size[s].append(p)
    seen.clear()

    # Phase 2: walk source
    a_files = sorted(walk_files(source))
    if exts:
        a_files = [(p, sz) for p, sz in a_files if p.lower().endswith(exts)]

    # Phase 3: compare
    hasher = _Hasher()
    present, absent, errors = [], [], []
    ERR = object()
    total = len(a_files)

    def find_match(a, size, cands):
        pa = hasher.get(a, True)
        if pa is None:
            return ERR
        fa = None
        for b in cands:
            if hasher.get(b, True) != pa:
                continue
            if size <= PARTIAL_SIZE:
                return b
            if fa is None:
                fa = hasher.get(a, False)
                if fa is None:
                    return ERR
            if hasher.get(b, False) == fa:
                return b
        return None

    for i, (a, size) in enumerate(a_files, 1):
        cands = b_by_size.get(size)
        res = find_match(a, size, cands) if cands else None
        if res is ERR:
            errors.append(a)
        elif res is None:
            absent.append(a)
        else:
            present.append((a, res))
        if progress_callback and (i % 500 == 0 or i == total):
            progress_callback(i, total, len(present), len(absent))

    return {
        "present": sorted(present),
        "absent": sorted(absent),
        "errors": sorted(errors),
    }
