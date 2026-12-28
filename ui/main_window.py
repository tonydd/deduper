"""Main window with tabbed interface."""

from PySide6.QtWidgets import QMainWindow, QTabWidget, QWidget, QVBoxLayout, QLabel

from .crosscheck_tab import CrossCheckTab
from .duplicates_tab import DuplicatesTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Deduper — Duplicate File Manager")
        self.setMinimumSize(800, 600)

        tabs = QTabWidget()
        tabs.addTab(DuplicatesTab(), "Find Duplicates")
        tabs.addTab(CrossCheckTab(), "Check B in A")
        self.setCentralWidget(tabs)
