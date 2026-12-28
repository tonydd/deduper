"""Tab 2: Check B in A — find files from source A that already exist in target(s) B."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QMessageBox,
    QProgressBar, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from workers.scan_worker import CrossCheckWorker, MoveWorker
from .widgets import FolderPicker, ProgressLabel


class CrossCheckTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Source folder (A)
        self.source_picker = FolderPicker("Source (A)")
        layout.addWidget(self.source_picker)

        # Target folders (B) — dynamic list
        targets_label = QLabel("Target folder(s) (B):")
        layout.addWidget(targets_label)
        self.targets_list = QVBoxLayout()
        layout.addLayout(self.targets_list)
        self._target_pickers = []
        self._add_target_picker()
        self._target_pickers[0].browse_btn.setText("Browse…")

        add_target_btn = QPushButton("+ Add target folder")
        add_target_btn.clicked.connect(self._add_target_picker)
        layout.addWidget(add_target_btn)

        # Destination folder (for moved files)
        self.dest_picker = FolderPicker("Destination")
        layout.addWidget(self.dest_picker)

        # Check button + progress
        btn_row = QHBoxLayout()
        self.check_btn = QPushButton("Check B in A")
        self.check_btn.clicked.connect(self._start_check)
        btn_row.addWidget(self.check_btn)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        btn_row.addWidget(self.progress_bar, 1)
        layout.addLayout(btn_row)

        self.status_label = ProgressLabel()
        layout.addWidget(self.status_label)

        # Results table: files from A found in B
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["", "Source file (A)", "Found in (B)"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        # Action buttons
        action_row = QHBoxLayout()
        self.select_all_cb = QCheckBox("Select all")
        self.select_all_cb.stateChanged.connect(self._toggle_all)
        action_row.addWidget(self.select_all_cb)
        action_row.addStretch()
        self.move_btn = QPushButton("Move selected to Destination")
        self.move_btn.setEnabled(False)
        self.move_btn.clicked.connect(self._start_move)
        action_row.addWidget(self.move_btn)
        layout.addLayout(action_row)

        self._results = {"present": [], "absent": [], "errors": []}
        self._check_worker = None
        self._move_worker = None

    def _add_target_picker(self):
        picker = FolderPicker(f"Target {len(self._target_pickers) + 1} (B)")
        self.targets_list.addWidget(picker)
        self._target_pickers.append(picker)

    def _get_targets(self):
        return [p.path() for p in self._target_pickers if p.path()]

    def _start_check(self):
        source = self.source_picker.path()
        targets = self._get_targets()
        dest = self.dest_picker.path()

        if not source or not os.path.isdir(source):
            QMessageBox.warning(self, "Invalid source", "Select a valid source folder (A).")
            return
        if not targets:
            QMessageBox.warning(self, "No targets", "Add at least one target folder (B).")
            return
        for t in targets:
            if not os.path.isdir(t):
                QMessageBox.warning(self, "Invalid target", f"Target not found: {t}")
                return
        if not dest or not os.path.isdir(dest):
            QMessageBox.warning(self, "Invalid destination",
                                "Select a valid destination folder for moved files.")
            return

        self.check_btn.setEnabled(False)
        self.move_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"Checking {source} against {len(targets)} target(s)…")
        self.table.setRowCount(0)

        self._check_worker = CrossCheckWorker(source, targets)
        self._check_worker.progress.connect(self._on_check_progress)
        self._check_worker.finished.connect(self._on_check_finished)
        self._check_worker.error.connect(self._on_check_error)
        self._check_worker.start()

    def _on_check_progress(self, current, total, present, absent):
        if total > 0:
            self.progress_bar.setMaximum(total)
            self.progress_bar.setValue(current)
        self.status_label.setText(
            f"Checking… {current}/{total}  (present: {present}, absent: {absent})"
        )

    def _on_check_finished(self, result):
        self._results = result
        self.check_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self._populate_table(result["present"])
        self.status_label.setText(
            f"Done. {len(result['present'])} present in target(s), "
            f"{len(result['absent'])} absent, {len(result['errors'])} errors."
        )
        if result["present"]:
            self.move_btn.setEnabled(True)

    def _on_check_error(self, msg):
        self.check_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("Error.")
        QMessageBox.critical(self, "Check error", msg)

    def _populate_table(self, present):
        self.table.setRowCount(len(present))
        for row, (src, tgt) in enumerate(present):
            cb = QCheckBox()
            cb.setChecked(True)
            self.table.setCellWidget(row, 0, cb)
            self.table.setItem(row, 1, QTableWidgetItem(src))
            self.table.setItem(row, 2, QTableWidgetItem(tgt))

    def _toggle_all(self, state):
        for row in range(self.table.rowCount()):
            cb = self.table.cellWidget(row, 0)
            if cb:
                cb.setChecked(state == Qt.Checked)

    def _selected_sources(self):
        selected = []
        for row in range(self.table.rowCount()):
            cb = self.table.cellWidget(row, 0)
            if cb and cb.isChecked():
                item = self.table.item(row, 1)
                if item:
                    selected.append(item.text())
        return selected

    def _start_move(self):
        sources = self._selected_sources()
        if not sources:
            QMessageBox.information(self, "No selection", "Select at least one file.")
            return
        dest = self.dest_picker.path()

        answer = QMessageBox.question(
            self, "Confirm move",
            f"Move {len(sources)} file(s) to {dest}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self.move_btn.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Moving files…")

        self._move_worker = MoveWorker("move", sources=sources, destination=dest)
        self._move_worker.progress.connect(self._on_move_progress)
        self._move_worker.finished.connect(self._on_move_finished)
        self._move_worker.error.connect(self._on_move_error)
        self._move_worker.start()

    def _on_move_progress(self, current, total):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def _on_move_finished(self, result):
        self.progress_bar.setVisible(False)
        self.check_btn.setEnabled(True)
        self.status_label.setText(f"Moved {result['moved']} file(s).")
        QMessageBox.information(
            self, "Done",
            f"Moved {result['moved']} file(s) to {self.dest_picker.path()}.\n"
            f"Journal: {result['journal']}"
        )
        self._start_check()  # refresh

    def _on_move_error(self, msg):
        self.progress_bar.setVisible(False)
        self.check_btn.setEnabled(True)
        self.move_btn.setEnabled(True)
        QMessageBox.critical(self, "Move error", msg)
