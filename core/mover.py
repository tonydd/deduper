"""Safe file mover with undo journal.

All moves are reversible: a JSONL journal records each move so it can be
undone. Before each move, the source file's SHA-1 is re-verified.
"""

import json
import os
import shutil
from datetime import datetime

from .hasher import hash_file

QUARANTINE_DIR = "_DUPLICATES"


def move_to_quarantine(
    root: str,
    groups: list,
    progress_callback=None,
) -> dict:
    """Move all extra copies of duplicate groups into <root>/_DUPLICATES/.

    For each group, the "best" copy (shortest path) is kept in place; all
    other copies are moved to _DUPLICATES preserving their relative path.

    Args:
        root: Scan root (quarantine folder is created here).
        groups: List of duplicate groups from find_duplicates().
        progress_callback: Optional callable(current, total).

    Returns:
        dict with "moved" (count), "journal" (journal file path), "errors" (list).
    """
    root = os.path.abspath(root)
    quar = os.path.join(root, QUARANTINE_DIR)
    os.makedirs(quar, exist_ok=True)
    journal_path = os.path.join(
        quar, f"journal_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    )

    # Flatten: for each group, keep first file, move the rest.
    moves = []  # (source_path, keep_path)
    for group in groups:
        files = group["files"]
        if len(files) < 2:
            continue
        # Keep the shortest path as the "original"
        files_sorted = sorted(files, key=len)
        keep = files_sorted[0]
        for extra in files_sorted[1:]:
            moves.append((extra, keep))

    moved = 0
    errors = []
    total = len(moves)

    with open(journal_path, "a", encoding="utf-8") as journal:
        for i, (src, keep) in enumerate(moves, 1):
            try:
                if not os.path.isfile(src):
                    errors.append(f"Source missing: {src}")
                    continue
                if not os.path.isfile(keep):
                    errors.append(f"Keeper missing: {keep}")
                    continue
                if os.path.samefile(src, keep):
                    continue  # already same file (hardlink)
                # Re-verify content before moving
                if hash_file(src) != hash_file(keep):
                    errors.append(f"Content mismatch: {src}")
                    continue

                rel = os.path.relpath(src, root)
                dest = os.path.join(quar, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.move(src, dest)
                journal.write(json.dumps({
                    "original": src,
                    "quarantine": dest,
                    "keep": keep,
                }) + "\n")
                journal.flush()
                moved += 1
            except OSError as e:
                errors.append(f"Error moving {src}: {e}")

            if progress_callback and (i % 100 == 0 or i == total):
                progress_callback(i, total)

    return {"moved": moved, "journal": journal_path, "errors": errors}


def move_files(
    sources: list,
    destination: str,
    progress_callback=None,
) -> dict:
    """Move a list of files to a destination directory, preserving names.

    Args:
        sources: List of source file paths.
        destination: Target directory.
        progress_callback: Optional callable(current, total).

    Returns:
        dict with "moved" (count), "journal" (path), "errors" (list).
    """
    destination = os.path.abspath(destination)
    os.makedirs(destination, exist_ok=True)
    journal_path = os.path.join(
        destination, f".deduper_journal_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    )

    moved = 0
    errors = []
    total = len(sources)

    with open(journal_path, "a", encoding="utf-8") as journal:
        for i, src in enumerate(sources, 1):
            try:
                if not os.path.isfile(src):
                    errors.append(f"Source missing: {src}")
                    continue
                name = os.path.basename(src)
                dest = os.path.join(destination, name)
                # Avoid overwriting: append counter if name exists
                counter = 1
                while os.path.exists(dest):
                    stem, ext = os.path.splitext(name)
                    dest = os.path.join(destination, f"{stem}_{counter}{ext}")
                    counter += 1
                shutil.move(src, dest)
                journal.write(json.dumps({
                    "original": src,
                    "destination": dest,
                }) + "\n")
                journal.flush()
                moved += 1
            except OSError as e:
                errors.append(f"Error moving {src}: {e}")

            if progress_callback and (i % 100 == 0 or i == total):
                progress_callback(i, total)

    return {"moved": moved, "journal": journal_path, "errors": errors}


def undo(journal_path: str) -> dict:
    """Undo moves recorded in a journal file (in reverse order)."""
    with open(journal_path, encoding="utf-8") as f:
        entries = [json.loads(line) for line in f if line.strip()]

    restored = 0
    skipped = 0
    for e in reversed(entries):
        if "quarantine" in e:
            orig, dest = e["original"], e["quarantine"]
        else:
            orig, dest = e["original"], e["destination"]

        if not os.path.exists(dest):
            skipped += 1
            continue
        if os.path.lexists(orig):
            skipped += 1
            continue
        os.makedirs(os.path.dirname(orig), exist_ok=True)
        shutil.move(dest, orig)
        restored += 1

    return {"restored": restored, "skipped": skipped}
