"""Hachage parallèle avec multiprocessing.

Utilise un pool de processus avec un nombre de workers = cores / 2
pour hacher plusieurs fichiers en parallèle.
"""

import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import cpu_count

from .hasher import hash_file


def _hash_worker(args):
    """Worker pour le pool de processus. Doit être au niveau module pour pickling."""
    path, partial = args
    try:
        return (path, hash_file(path, partial=partial))
    except OSError:
        return (path, None)


def get_worker_count() -> int:
    """Nombre de workers = cores / 2 (minimum 1)."""
    return max(1, cpu_count() // 2)


def hash_files_parallel(
    paths: list,
    partial: bool = False,
    max_workers: int = None,
    progress_callback=None,
) -> dict:
    """Hache une liste de fichiers en parallèle.

    Args:
        paths: Liste des chemins de fichiers à hacher.
        partial: Si True, hache seulement les 64 premiers Ko.
        max_workers: Nombre de processus. Défaut: cores / 2.
        progress_callback: Optionnel, callable(done, total).

    Returns:
        dict mapping path -> hash (ou None si erreur de lecture).
    """
    if not paths:
        return {}

    if max_workers is None:
        max_workers = get_worker_count()

    results = {}
    total = len(paths)
    done = 0

    tasks = [(p, partial) for p in paths]

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_hash_worker, t): t[0] for t in tasks}
        for future in futures:
            path, h = future.result()
            results[path] = h
            done += 1
            if progress_callback:
                progress_callback(done, total)

    return results


def hash_files_parallel_grouped(
    paths: list,
    partial: bool = False,
    max_workers: int = None,
    progress_callback=None,
) -> dict:
    """Hache des fichiers en parallèle et retourne les groupes par hash.

    Returns:
        dict mapping hash -> list of paths (seulement les groupes avec >1 membre).
    """
    hashes = hash_files_parallel(paths, partial=partial, max_workers=max_workers,
                                  progress_callback=progress_callback)

    groups = {}
    for path, h in hashes.items():
        if h is None:
            continue
        groups.setdefault(h, []).append(path)

    # Ne garder que les groupes avec au moins 2 fichiers
    return {h: ps for h, ps in groups.items() if len(ps) > 1}
