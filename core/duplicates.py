"""Duplicate detection engine: size -> partial hash -> full SHA-1.

Le hachage utilise un pool de processus (cores / 2 workers) pour
accélérer le traitement sur les gros volumes.
"""

from collections import defaultdict

from .hasher import PARTIAL_SIZE, hash_file
from .parallel_hash import hash_files_parallel_grouped
from .scanner import scan


def find_duplicates(root: str, min_size: int = 1, max_workers: int = None, progress_callback=None) -> list:
    """Find all duplicate files under root.

    Three-phase approach to minimize disk reads:
      1. Group by file size (stat only, no reads).
      2. Group candidates by partial hash (first 64 KiB) — parallel.
      3. Group survivors by full SHA-1 — parallel.

    Args:
        root: Root directory to scan.
        min_size: Minimum file size in bytes.
        max_workers: Number of parallel hashing processes. Default: cores / 2.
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

    # Phases 2+3: partial hash then full hash (en parallèle)
    results = []
    done = 0
    for size, paths in candidates.items():
        # Phase 2: partial hash en parallèle
        partial_groups = hash_files_parallel_grouped(paths, partial=True, max_workers=max_workers)

        for _, same_partial in partial_groups.items():
            if size <= PARTIAL_SIZE:
                # Le hash partiel couvre déjà tout le fichier
                try:
                    full_h = hash_file(same_partial[0], partial=False)
                    full_groups = {full_h: same_partial}
                except OSError:
                    continue
            else:
                # Phase 3: hash complet en parallèle
                full_groups = hash_files_parallel_grouped(same_partial, partial=False, max_workers=max_workers)

            for h, ps in full_groups.items():
                results.append({"size": size, "sha1": h, "files": sorted(ps)})

        done += len(paths)
        if progress_callback:
            progress_callback("hashing", done, n_candidates)

    # Sort by recoverable space descending
    results.sort(key=lambda g: g["size"] * (len(g["files"]) - 1), reverse=True)
    return results
