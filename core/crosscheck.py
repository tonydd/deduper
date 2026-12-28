"""Cross-directory content check: which files from A exist in B (or more folders).

Le hachage utilise un pool de processus (cores / 2 workers).
"""

import os
from collections import defaultdict

from .hasher import PARTIAL_SIZE, hash_file
from .parallel_hash import hash_files_parallel
from .scanner import walk_files


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root + os.sep)


def crosscheck(
    source: str,
    targets: list,
    exts: tuple = None,
    max_workers: int = None,
    progress_callback=None,
) -> dict:
    """Check which files from source exist (by content) in any target.

    Args:
        source: Directory A to check.
        targets: List of directories B (one or more).
        exts: Optional tuple of extensions to filter source files (e.g. (".mp3",)).
        max_workers: Number of parallel hashing processes. Default: cores / 2.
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

    a_paths = [p for p, _ in a_files]
    a_sizes = {p: sz for p, sz in a_files}
    total = len(a_files)

    # Phase 3: hash all files en parallèle
    # Collect all unique paths to hash (source + targets that share size with source)
    source_sizes = set(a_sizes.values())
    target_paths_to_hash = set()
    for size in source_sizes:
        for tp in b_by_size.get(size, []):
            target_paths_to_hash.add(tp)

    all_to_hash = list(set(a_paths) | target_paths_to_hash)

    if progress_callback:
        progress_callback(0, total, 0, 0)

    # Hash all files (partial) en parallèle
    partial_hashes = hash_files_parallel(
        all_to_hash, partial=True, max_workers=max_workers,
        progress_callback=lambda d, t: progress_callback and progress_callback(
            min(d, total), total, 0, 0
        ) if progress_callback else None,
    )

    # Build lookup: partial_hash -> list of target paths
    b_by_partial = defaultdict(list)
    for tp in target_paths_to_hash:
        h = partial_hashes.get(tp)
        if h:
            b_by_partial[h].append(tp)

    # Phase 4: match source files
    present, absent, errors = [], [], []

    # First pass: match on partial hash
    # For files <= PARTIAL_SIZE, partial hash = full hash, so match is definitive
    # For larger files, we need to verify with full hash
    needs_full_check = []  # (source_path, [candidate_target_paths])

    for a_path in a_paths:
        size = a_sizes[a_path]
        ah = partial_hashes.get(a_path)
        if ah is None:
            errors.append(a_path)
            continue

        candidates = b_by_partial.get(ah, [])
        # Filter candidates by size (partial hash collision check)
        candidates = [c for c in candidates if os.path.getsize(c) == size]

        if not candidates:
            absent.append(a_path)
        elif size <= PARTIAL_SIZE:
            # Partial hash covers the whole file — definitive match
            present.append((a_path, candidates[0]))
        else:
            needs_full_check.append((a_path, candidates))

    # Second pass: full hash verification for large files
    if needs_full_check:
        # Collect all paths needing full hash
        full_hash_paths = set()
        for a_path, candidates in needs_full_check:
            full_hash_paths.add(a_path)
            full_hash_paths.update(candidates)

        full_hashes = hash_files_parallel(list(full_hash_paths), partial=False, max_workers=max_workers)

        for a_path, candidates in needs_full_check:
            fa = full_hashes.get(a_path)
            if fa is None:
                errors.append(a_path)
                continue
            matched = None
            for c in candidates:
                if full_hashes.get(c) == fa:
                    matched = c
                    break
            if matched:
                present.append((a_path, matched))
            else:
                absent.append(a_path)

    if progress_callback:
        progress_callback(total, total, len(present), len(absent))

    return {
        "present": sorted(present),
        "absent": sorted(absent),
        "errors": sorted(errors),
    }
