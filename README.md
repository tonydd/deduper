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

## Packaging (optional)

Build a standalone binary with PyInstaller:

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name Deduper app.py
```

## Safety

- Every move operation writes a JSONL journal. Files can be restored with
  the `undo()` function in `core/mover.py`.
- Before each move, the source file's SHA-1 is re-verified against the
  keeper copy.
- Symbolic links, hardlinks, and system directories (`$RECYCLE.BIN`,
  `System Volume Information`, etc.) are skipped during scanning.
