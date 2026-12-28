# Deduper — Cross-Platform Duplicate File Manager

**Date:** 2026-12-28
**Project root:** `/home/anthony/Workspace/deduper` (empty, new project)
**Status:** Draft — awaiting user approval

---

## 1. Objective and Scope

Build a standalone, cross-platform (Linux + Windows) desktop application for managing duplicate files, with a modern GUI for end users.

### Features (required)

1. **Find Duplicates**: Scan a folder or entire drive recursively. Identify real duplicates by content hash (SHA-1). Create a `_DUPLICATES` folder at the scan root and move every extra copy there. `_DUPLICATES` is excluded from future scans.
2. **Check B in A**: Provide 2+ directories. Recursively check which files from directory A exist (by content) in any of the target directories B. At the end, list all files from A that are already present in B and propose moving them to a user-chosen destination folder.

### Non-goals

- No CLI-only interface (GUI is the primary interface).
- No cloud/network storage support (SMB mounting is out of scope for v1).
- No hardlink optimization (the existing `make_plan.py` LINK feature is not required).

### Language choice

**Python 3 + PySide6 (Qt6)** — recommended. Rationale:
- Maximizes reuse of the 4 existing Python scripts (hashing, scanning, planning logic).
- PySide6 provides a modern, native-looking cross-platform GUI.
- No compilation step; easy to package with PyInstaller for both Linux and Windows.

---

## 2. Repository Context and State

- **Target directory:** `/home/anthony/Workspace/deduper` — empty, no git repo yet.
- **Source scripts (VERIFIED):** 4 Python scripts in `/home/anthony/Documents/Transfert Asus CachyOs/Documents/`:
  - `find_dupes.py` — recursive scan, group by size → partial hash (64KB) → full SHA-256. Outputs JSON/CSV reports. Read-only.
  - `check_in_b.py` — checks if files from SOURCE exist by content in TARGET(s). Outputs presents/absents lists. Read-only.
  - `make_plan.py` — generates cleanup plan CSV from duplicates JSON. Chooses KEEP copy, marks others REMOVE/LINK. Read-only.
  - `apply_plan.py` — applies plan: moves duplicates to `_QUARANTAINE_DOUBLONS` with undo journal. Simulation by default.
- **No AGENTS.md** in the target directory or its parents (beyond user-level `~/.vibe/AGENTS.md`).

---

## 3. Existing Implementation (Source Scripts Analysis)

### find_dupes.py — scanning algorithm
- **Three-phase hashing:** size grouping → 64KB partial hash → full SHA-256. This minimizes disk reads on large/external drives.
- **Exclusions:** `.Trash-1000`, `$RECYCLE.BIN`, `System Volume Information`, `lost+found`, etc.
- **Hardlink detection:** skips files with same (st_dev, st_ino).
- **Output:** JSON with groups `{taille, sha256, fichiers}`.

### check_in_b.py — cross-directory check
- Indexes targets by size first (stat only), then compares partial → full hash only for same-size candidates.
- Skips files inside the source directory itself (prevents self-comparison).
- Handles overlapping targets via a `seen` set.
- **Output:** `presents.txt`, `absents.txt`, `correspondances.tsv`.

### make_plan.py — keeper selection
- Scoring: (in_todo, bad_name_count, path_length, mtime) — prefers clean paths outside sort zones.
- Confidence levels: haute / moyenne / interne_TODO.

### apply_plan.py — safe execution
- Simulation by default; `--execute` to act.
- Pre-flight checks: file exists, keeper exists, keeper not itself removed, sizes match, SHA-256 re-verified.
- Moves to quarantine preserving original path structure; writes JSONL journal for undo.

---

## 4. Recommended Technical Design

### Architecture

```
deduper/
├── app.py                 # Entry point: QApplication + MainWindow
├── core/
│   ├── __init__.py
│   ├── scanner.py         # Recursive file walk (from find_dupes.py scan)
│   ├── hasher.py          # Hashing: partial (64KB) + full SHA-1 (from find_dupes.py)
│   ├── duplicates.py      # Duplicate detection engine (size → partial → full)
│   ├── crosscheck.py      # "Check B in A" engine (from check_in_b.py)
│   └── mover.py           # Safe move operations with undo journal (from apply_plan.py)
├── ui/
│   ├── __init__.py
│   ├── main_window.py     # Main window with tabbed interface
│   ├── duplicates_tab.py  # Tab 1: Find Duplicates
│   ├── crosscheck_tab.py  # Tab 2: Check B in A
│   └── widgets.py         # Shared widgets (progress bar, file list, etc.)
├── workers/
│   ├── __init__.py
│   └── scan_worker.py     # QThread worker for background scanning (non-blocking UI)
├── resources/
│   └── style.qss          # Modern dark/light stylesheet
├── tests/
│   ├── test_scanner.py
│   ├── test_duplicates.py
│   └── test_crosscheck.py
├── requirements.txt       # PySide6, pytest
├── README.md
└── deduper.spec           # PyInstaller spec (optional, for packaging)
```

### Key design decisions

1. **SHA-1 for duplicate detection** (per user request), while keeping the 3-phase optimization (size → partial → full) from the existing scripts for performance.
2. **Background scanning** via `QThread` so the UI never freezes during large drive scans.
3. **`_DUPLICATES` folder**: created at scan root; moved copies preserve their relative path structure inside it (e.g., `_DUPLICATES/sub/dir/file.txt`). Excluded from all future scans.
4. **Undo support**: every move operation writes a JSONL journal; an "Undo" button restores files.
5. **Cross-check results**: presented as a checklist — user selects which found files to move, chooses destination, clicks "Move Selected".

### UI Layout

```
┌─────────────────────────────────────────────┐
│  Deduper                                    │
├─────────────────────────────────────────────┤
│  [Find Duplicates] [Check B in A]           │  ← QTabWidget
├─────────────────────────────────────────────┤
│  Tab content...                             │
│                                             │
│  [Progress bar / status]                    │
└─────────────────────────────────────────────┘
```

**Tab 1 — Find Duplicates:**
- Folder picker (or drive letter on Windows)
- "Scan" button → progress bar with file count
- Results table: groups of duplicates with checkboxes
- "Move to _DUPLICATES" button (with confirmation dialog)

**Tab 2 — Check B in A:**
- Source folder picker (A)
- Target folder pickers (B1, B2, ... — add/remove buttons)
- Destination folder picker (for moved files)
- "Check" button → progress bar
- Results list: files from A found in B, with checkboxes
- "Move Selected to Destination" button

---

## 5. Ordered Implementation Steps

### Step 1: Project scaffold
- **Target:** NEW FILE `requirements.txt`, NEW FILE `app.py`, NEW FILE `core/__init__.py`, NEW FILE `ui/__init__.py`, NEW FILE `workers/__init__.py`
- **Change:** Create project structure, declare dependency `PySide6>=6.5`.
- **Validation:** `python -c "import PySide6"` succeeds.

### Step 2: Core — hashing and scanning
- **Target:** NEW FILE `core/hasher.py`, NEW FILE `core/scanner.py`
- **Change:** Port `hash_file` (partial + full, SHA-1) and `scan` (os.walk with exclusions, hardlink detection) from `find_dupes.py`. Replace SHA-256 with SHA-1.
- **Key detail:** `EXCLUDED_DIRS` set must include `_DUPLICATES` in addition to existing system dirs.
- **Dependencies:** Step 1.
- **Validation:** Unit test: create temp files with known content, verify hash correctness and scan exclusion of `_DUPLICATES`.

### Step 3: Core — duplicate detection engine
- **Target:** NEW FILE `core/duplicates.py`
- **Change:** Port the 3-phase grouping logic from `find_dupes.py` main(): size → partial hash → full hash. Return list of duplicate groups `[{size, sha1, files: [paths]}]`.
- **Dependencies:** Step 2.
- **Validation:** Unit test: create 3 identical files + 1 different, verify exactly 1 group of 3 is returned.

### Step 4: Core — cross-check engine
- **Target:** NEW FILE `core/crosscheck.py`
- **Change:** Port logic from `check_in_b.py`: index targets by size, walk source, compare partial → full hash. Return `{present: [(source_path, target_path)], absent: [paths], errors: [paths]}`.
- **Dependencies:** Step 2.
- **Validation:** Unit test: file in A with same content in B → present; file only in A → absent.

### Step 5: Core — safe mover with undo
- **Target:** NEW FILE `core/mover.py`
- **Change:** Port move + journal logic from `apply_plan.py`: move files to destination preserving relative paths, write JSONL journal, provide `undo(journal_path)` function. Re-verify SHA-1 before each move.
- **Dependencies:** Step 2.
- **Validation:** Unit test: move file, verify it arrives at destination, undo restores it.

### Step 6: Background worker
- **Target:** NEW FILE `workers/scan_worker.py`
- **Change:** `QThread` subclass that runs a scan operation (duplicates or crosscheck) and emits signals: `progress(current, total)`, `finished(result)`, `error(message)`.
- **Dependencies:** Steps 3, 4.
- **Validation:** Manual: run a scan on a test folder, verify UI updates during scan.

### Step 7: UI — main window and tabs
- **Target:** NEW FILE `ui/main_window.py`, NEW FILE `ui/duplicates_tab.py`, NEW FILE `ui/crosscheck_tab.py`, NEW FILE `ui/widgets.py`, NEW FILE `resources/style.qss`
- **Change:** Build the tabbed interface described in Section 4. Use `QTabWidget`, folder pickers (`QFileDialog.getExistingDirectory`), results tables (`QTableWidget` or `QListWidget` with checkboxes), progress bars (`QProgressBar`).
- **Dependencies:** Steps 5, 6.
- **Validation:** Manual: launch app, navigate both tabs, verify all buttons are reachable.

### Step 8: Entry point and styling
- **Target:** NEW FILE `app.py` (update), NEW FILE `resources/style.qss`
- **Change:** Create `QApplication`, load stylesheet, show `MainWindow`.
- **Dependencies:** Step 7.
- **Validation:** `python app.py` launches the GUI without errors.

### Step 9: Tests
- **Target:** NEW FILE `tests/test_scanner.py`, NEW FILE `tests/test_duplicates.py`, NEW FILE `tests/test_crosscheck.py`, NEW FILE `tests/test_mover.py`
- **Change:** Write pytest unit tests for all core modules using `tmp_path` fixtures.
- **Dependencies:** Steps 2–5.
- **Validation:** `python -m pytest tests/` — all tests pass.

### Step 10: README
- **Target:** NEW FILE `README.md`
- **Change:** Document installation (`pip install -r requirements.txt`), usage (`python app.py`), both features, and packaging with PyInstaller.
- **Dependencies:** All above.
- **Validation:** README follows the steps and they work.

---

## 6. Acceptance Criteria and Validation

### Functional criteria
1. Scan a folder with known duplicates → `_DUPLICATES` folder created at root, extra copies moved there, original structure preserved.
2. Re-scan the same folder → files in `_DUPLICATES` are not re-detected as duplicates.
3. Check B in A: files from A present in B are listed with checkboxes; selected files can be moved to a chosen destination.
4. Undo: after any move operation, an undo button restores all moved files.

### Tests to run (by implementation agent)
- `python -m pytest tests/` — all unit tests pass.
- Manual GUI test: create test folder with duplicates, run Feature 1 end-to-end.
- Manual GUI test: create folders A and B with overlapping content, run Feature 2 end-to-end.

### Not run during planning
- No tests were executed. All validation steps are for the implementation agent.

---

## 7. Risks, Assumptions, and Open Questions

### Risks
| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Moving files across drives (not same volume) fails | High | Medium | Use `shutil.move` which handles cross-device moves; verify free space before move |
| UI freeze during large scans | Medium | High | QThread worker pattern (Step 6) |
| SHA-1 collision (theoretical) | Low | Very low | SHA-1 is acceptable for duplicate detection; size + partial hash pre-filter makes collisions practically impossible |

### Assumptions
- User has Python 3.10+ available on both platforms.
- End users will install via `pip install -r requirements.txt` or a PyInstaller-built binary (packaging is optional follow-up).
- `_DUPLICATES` folder name is fixed (not configurable) per user request.

### Open questions
 None blocking. The design is fully determined by the user request and existing scripts.

---

## 8. Confidence and Handoff

**Confidence: High.** The existing Python scripts provide battle-tested scanning, hashing, and safe-move logic. The main work is wrapping them in a Qt GUI and adapting SHA-256 → SHA-1. No architectural unknowns.

**Plan path:** `.vibe/plans/20261228-203020-deduper-cross-platform-plan.md` (absolute: `/home/anthony/Workspace/deduper/.vibe/plans/20261228-203020-deduper-cross-platform-plan.md`)

**No implementation files were changed. Implementation has not started.**

---

*Next agent: read this plan first, verify `/home/anthony/Workspace/deduper` is still empty, then follow the steps in order. Stop and report any blocker or material mismatch.*
