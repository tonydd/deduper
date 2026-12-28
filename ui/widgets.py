"""Widgets UI partagés."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget,
)


class FolderPicker(QWidget):
    """Champ de chemin de dossier avec bouton Parcourir."""

    def __init__(self, label: str = "Dossier", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.label = QLabel(label)
        self.label.setMinimumWidth(80)
        self.field = QLineEdit()
        self.field.setPlaceholderText("Sélectionner un dossier…")
        self.browse_btn = QPushButton("Parcourir…")
        self.browse_btn.clicked.connect(self._browse)

        layout.addWidget(self.label)
        layout.addWidget(self.field, 1)
        layout.addWidget(self.browse_btn)

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, f"Sélectionner {self.label.text()}", self.field.text() or ""
        )
        if folder:
            self.field.setText(folder)

    def path(self) -> str:
        return self.field.text().strip()

    def set_path(self, p: str):
        self.field.setText(p)


class ProgressLabel(QLabel):
    """Label affichant le texte de progression."""

    def __init__(self, parent=None):
        super().__init__("Prêt.", parent)
        self.setAlignment(Qt.AlignLeft)
