"""Shared UI widgets."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget,
)


class FolderPicker(QWidget):
    """A labeled folder path field with a Browse button."""

    def __init__(self, label: str = "Folder", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.label = QLabel(label)
        self.label.setMinimumWidth(80)
        self.field = QLineEdit()
        self.field.setPlaceholderText("Select a folder…")
        self.browse_btn = QPushButton("Browse…")
        self.browse_btn.clicked.connect(self._browse)

        layout.addWidget(self.label)
        layout.addWidget(self.field, 1)
        layout.addWidget(self.browse_btn)

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, f"Select {self.label.text()}", self.field.text() or ""
        )
        if folder:
            self.field.setText(folder)

    def path(self) -> str:
        return self.field.text().strip()

    def set_path(self, p: str):
        self.field.setText(p)


class ProgressLabel(QLabel):
    """A label showing scan progress text."""

    def __init__(self, parent=None):
        super().__init__("Ready.", parent)
        self.setAlignment(Qt.AlignLeft)
