"""Fenêtre principale avec interface à onglets."""

from PySide6.QtWidgets import QMainWindow, QTabWidget

from .crosscheck_tab import CrossCheckTab
from .duplicates_tab import DuplicatesTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Deduper — Gestionnaire de fichiers doublons")
        self.setMinimumSize(800, 600)

        tabs = QTabWidget()
        tabs.addTab(DuplicatesTab(), "Trouver les doublons")
        tabs.addTab(CrossCheckTab(), "Vérifier B dans A")
        self.setCentralWidget(tabs)
