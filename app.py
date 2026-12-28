#!/usr/bin/env python3
"""Deduper — gestionnaire de fichiers doublons multiplateforme.

Usage :
    python app.py
"""

import multiprocessing
import os
import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def load_stylesheet(app: QApplication):
    qss_path = os.path.join(os.path.dirname(__file__), "resources", "style.qss")
    if os.path.isfile(qss_path):
        with open(qss_path, encoding="utf-8") as f:
            app.setStyleSheet(f.read())


def main():
    # Indispensable sous Windows avec PyInstaller : évite que les processus
    # enfants (multiprocessing) relancent l'application et ouvrent une 2e fenêtre.
    multiprocessing.freeze_support()

    app = QApplication(sys.argv)
    app.setApplicationName("Deduper")
    app.setOrganizationName("Deduper")
    load_stylesheet(app)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
