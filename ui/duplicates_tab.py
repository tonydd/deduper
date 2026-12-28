"""Tab 1: Find Duplicates — scan a folder and move extra copies to _DUPLICATES."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QMessageBox,
    QProgressBar, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from core.hasher import human_size
from core.mover import QUARANTINE_DIR
from workers.scan_worker import DuplicateScanWorker, MoveWorker
from .widgets import FolderPicker, ProgressLabel


class DuplicatesTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Root folder picker
        self.root_picker = FolderPicker("Scan folder")
        layout.addWidget(self.root_picker)

        # Min size filter
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Min size (bytes):"))
        from PySide6.QtWidgets import QSpinBox
        self.min_size_spin = QSpinBox()
        self.min_size_spin.setRange(0, 2_147_483_647)  # int32 max (Qt QSpinBox limit)
        self.min_size_spin.setValue(1)
        size_row.addWidget(self.min_size_spin)
        size_row.addStretch()
        layout.addLayout(size_row)

        # Scan button + progress
        btn_row = QHBoxLayout()
        self.scan_btn = QPushButton("Scan for Duplicates")
        self.scan_btn.clicked.connect(self._start_scan)
        btn_row.addWidget(self.scan_btn)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        btn_row.addWidget(self.progress_bar, 1)
        layout.addLayout(btn_row)

        self.status_label = ProgressLabel()
        layout.addWidget(self.status_label)

        # Results table
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["", "Size", "Copies", "Example path"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        # Action buttons
        action_row = QHBoxLayout()
        self.select_all_cb = QCheckBox("Select all groups")
        self.select_all_cb.stateChanged.connect(self._toggle_all)
        action_row.addWidget(self.select_all_cb)
        action_row.addStretch()
        self.move_btn = QPushButton(f"Move selected to {QUARANTINE_DIR}/")
        self.move_btn.setEnabled(False)
        self.move_btn.clicked.connect(self._start_move)
        action_row.addWidget(self.move_btn)
        layout.addLayout(action_row)

        self._groups = []  # current duplicate groups
        self._scan_worker = None
        self._move_worker = None

    def _start_scan(self):
        root = self.root_picker.path()
        if not root or not os.path.isdir(root):
            QMessageBox.warning(self, "Invalid folder", "Please select a valid folder.")
            return

        self.scan_btn.setEnabled(False)
        self.move_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"Scanning {root}…")
        self.table.setRowCount(0)
        self._groups = []

        self._scan_worker = DuplicateScanWorker(root, min_size=self.min_size_spin.value())
        self._scan_worker.progress.connect(self._on_scan_progress)
        self._scan_worker.finished.connect(self._on_scan_finished)
        self._scan_worker.error.connect(self._on_scan_error)
        self._scan_worker.start()

    def _on_scan_progress(self, phase, current, total):
        if phase == "scanning":
            self.status_label.setText(f"Listing files… {current} found")
        elif phase == "hashing" and total > 0:
            self.progress_bar.setMaximum(total)
            self.progress_bar.setValue(current)
            self.status_label.setText(f"Hashing… {current}/{total} candidates")

    def _on_scan_finished(self, groups):
        self._groups = groups
        self.scan_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self._populate_table(groups)
        n_files = sum(len(g["files"]) for g in groups)
        wasted = sum(g["size"] * (len(g["files"]) - 1) for g in groups)
        self.status_label.setText(
            f"Found {len(groups)} duplicate groups ({n_files} files, "
            f"{human_size(wasted)} recoverable)."
        )
        if groups:
            self.move_btn.setEnabled(True)

    def _on_scan_error(self, msg):
        self.scan_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("Error.")
        QMessageBox.critical(self, "Scan error", msg)

    def _populate_table(self, groups):
        self.table.setRowCount(len(groups))
        for row, g in enumerate(groups):
            cb = QCheckBox()
            cb.setChecked(True)
            cb.setProperty("group_index", row)
            self.table.setCellWidget(row, 0, cb)

            size_item = QTableWidgetItem(human_size(g["size"]))
            size_item.setData(Qt.UserRole, g["size"])
            self.table.setItem(row, 1, size_item)

            copies_item = QTableWidgetItem(str(len(g["files"])))
            self.table.setItem(row, 2, copies_item)

            path_item = QTableWidgetItem(g["files"][0])
            path_item.setToolTip("\n".join(g["files"]))
            self.table.setItem(row, 3, path_item)

    def _toggle_all(self, state):
        for row in range(self.table.rowCount()):
            cb = self.table.cellWidget(row, 0)
            if cb:
                cb.setChecked(state == Qt.Checked)

    def _selected_groups(self):
        selected = []
        for row in range(self.table.rowCount()):
            cb = self.table.cellWidget(row, 0)
            if cb and cb.isChecked():
                idx = cb.property("group_index")
                selected.append(self._groups[idx])
        return selected

    def _start_move(self):
        selected = self._selected_groups()
        if not selected:
            QMessageBox.information(self, "No selection", "Select at least one group.")
            return

        root = self.root_picker.path()
        n_copies = sum(len(g["files"]) - 1 for g in selected)
        answer = QMessageBox.question(
            self, "Confirm move",
            f"Move {n_copies} duplicate copy(ies) to {QUARANTINE_DIR}/?\n\n"
            "The shortest path in each group will be kept in place.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self.move_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Moving duplicates…")

        self._move_worker = MoveWorker("quarantine", root=root, groups=selected)
        self._move_worker.progress.connect(self._on_move_progress)
        self._move_worker.finished.connect(self._on_move_finished)
        self._move_worker.error.connect(self._on_move_error)
        self._move_worker.start()

    def _on_move_progress(self, current, total):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def _on_move_finished(self, result):
        self.progress_bar.setVisible(False)
        self.scan_btn.setEnabled(True)
        self.status_label.setText(
            f"Moved {result['moved']} file(s). Journal: {result['journal']}"
        )
        if result["errors"]:
            QMessageBox.warning(
                self, "Move completed with errors",
                f"{result['moved']} moved, {len(result['errors'])} errors:\n"
                + "\n".join(result["errors"][:10])
            )
        else:
            QMessageBox.information(
                self, "Done",
                f"Moved {result['moved']} file(s) to {QUARANTINE_DIR}/.\n"
                f"Journal: {result['journal']}"
            )
        # Re-scan to refresh
        self._start_scan()

    def _on_move_error(self, msg):
        self.progress_bar.setVisible(False)
        self.scan_btn.setEnabled(True)
        self.move_btn.setEnabled(True)
        QMessageBox.critical(self, "Move error", msg)
