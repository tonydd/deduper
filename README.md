# Deduper

Cross-platform (Linux + Windows) duplicate file manager with a modern GUI.

## Features

### 1. Find Duplicates
Scan a folder or entire drive recursively. Real duplicates are detected by
content hash (SHA-1). Extra copies are moved to a `_DUPLICATES` folder at the
scan root, preserving their original relative paths. `_DUPLICATES` is
excluded from all future scans.

### 2. Check B in A
Provide a source folder (A) and one or more target folders (B). The tool
recursively checks which files from A already exist (by content) in any of
the targets B. Results are listed with checkboxes — select files and move
them to a chosen destination folder.

## Installation

Requires Python 3.10+.

```bash
pip install -r requirements.txt
```

## Usage

```bash
python app.py
```

## Project structure

```
├── app.py                  # Entry point
├── core/
│   ├── hasher.py           # SHA-1 hashing (partial + full)
│   ├── scanner.py          # Recursive file walk with exclusions
│   ├── duplicates.py       # Duplicate detection engine
│   ├── crosscheck.py       # "Check B in A" engine
│   └── mover.py            # Safe move operations with undo journal
├── ui/
│   ├── main_window.py      # Main window (tabbed)
│   ├── duplicates_tab.py   # Tab 1: Find Duplicates
│   ├── crosscheck_tab.py   # Tab 2: Check B in A
│   └── widgets.py          # Shared widgets
├── workers/
│   └── scan_worker.py      # QThread background workers
├── resources/
│   └── style.qss           # Dark stylesheet
└── tests/                  # pytest unit tests
```

## Running tests

```bash
python -m pytest tests/ -v
```

## Building release binaries

### Automatic (GitHub Actions)

Push a version tag to trigger automated builds for both Linux and Windows:

```bash
git tag v1.0.0
git push origin v1.0.0
```

Binaries are attached to the GitHub release. You can also trigger a build
manually from the Actions tab without tagging.

### Manual (local)

```bash
pip install pyinstaller
pyinstaller deduper.spec --clean --noconfirm
```

The binary is produced in `dist/Deduper` (Linux) or `dist/Deduper.exe` (Windows).

> **Note:** PyInstaller cannot cross-compile. Build on each OS natively,
> or use the GitHub Actions workflow above.

## Safety

- Every move operation writes a JSONL journal. Files can be restored with
  the `undo()` function in `core/mover.py`.
- Before each move, the source file's SHA-1 is re-verified against the
  keeper copy.
- Symbolic links, hardlinks, and system directories (`$RECYCLE.BIN`,
  `System Volume Information`, etc.) are skipped during scanning.
