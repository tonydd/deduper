"""QThread workers for background scanning (keeps UI responsive)."""

from PySide6.QtCore import QThread, Signal

from core import crosscheck as crosscheck_mod
from core import duplicates as duplicates_mod
from core import mover as mover_mod


class DuplicateScanWorker(QThread):
    """Runs find_duplicates in a background thread."""

    progress = Signal(str, int, int)  # phase, current, total
    finished = Signal(list)  # list of duplicate groups
    error = Signal(str)

    def __init__(self, root: str, min_size: int = 1, max_workers: int = None):
        super().__init__()
        self.root = root
        self.min_size = min_size
        self.max_workers = max_workers

    def run(self):
        try:
            def cb(phase, current, total):
                self.progress.emit(phase, current, total)

            groups = duplicates_mod.find_duplicates(
                self.root, min_size=self.min_size,
                max_workers=self.max_workers,
                progress_callback=cb,
            )
            self.finished.emit(groups)
        except Exception as e:
            self.error.emit(str(e))


class CrossCheckWorker(QThread):
    """Runs crosscheck in a background thread."""

    progress = Signal(int, int, int, int)  # current, total, present, absent
    finished = Signal(dict)  # result dict
    error = Signal(str)

    def __init__(self, source: str, targets: list, exts: tuple = None, max_workers: int = None):
        super().__init__()
        self.source = source
        self.targets = targets
        self.exts = exts
        self.max_workers = max_workers

    def run(self):
        try:
            def cb(current, total, present, absent):
                self.progress.emit(current, total, present, absent)

            result = crosscheck_mod.crosscheck(
                self.source, self.targets, exts=self.exts,
                max_workers=self.max_workers,
                progress_callback=cb,
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MoveWorker(QThread):
    """Runs a move operation in a background thread."""

    progress = Signal(int, int)  # current, total
    finished = Signal(dict)  # result dict
    error = Signal(str)

    def __init__(self, operation: str, **kwargs):
        super().__init__()
        self.operation = operation
        self.kwargs = kwargs

    def run(self):
        try:
            def cb(current, total):
                self.progress.emit(current, total)

            if self.operation == "quarantine":
                result = mover_mod.move_to_quarantine(
                    self.kwargs["root"], self.kwargs["groups"],
                    progress_callback=cb,
                )
            elif self.operation == "move":
                result = mover_mod.move_files(
                    self.kwargs["sources"], self.kwargs["destination"],
                    progress_callback=cb,
                )
            else:
                self.error.emit(f"Unknown operation: {self.operation}")
                return
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))
