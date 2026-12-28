"""Onglet 1 : Trouver les doublons — scanner un dossier et déplacer les copies vers _DUPLICATES."""

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QFrame, QHBoxLayout, QLabel, QMessageBox,
    QProgressBar, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from core.hasher import human_size
from core.image_utils import is_image, load_pixmap
from core.mover import QUARANTINE_DIR
from workers.scan_worker import DuplicateScanWorker, MoveWorker
from .widgets import FolderPicker, ProgressLabel


class ImagePreviewPanel(QFrame):
    """Panneau affichant les miniatures des images d'un groupe de doublons."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumWidth(220)
        self.setMaximumWidth(220)

        layout = QVBoxLayout(self)
        self.title_label = QLabel("Preview")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.title_label)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.content)
        layout.addWidget(self.scroll)

        self.clear()

    def clear(self):
        """Vide le panneau de preview."""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.title_label.setText("Preview")

    def show_group(self, group: dict):
        """Affiche les miniatures des images du groupe."""
        self.clear()
        files = group["files"]
        images = [f for f in files if is_image(f)]

        if not images:
            self.title_label.setText(f"Groupe ({len(files)} fichiers)")
            no_img = QLabel("Aucun fichier image\ndans ce groupe")
            no_img.setAlignment(Qt.AlignCenter)
            no_img.setStyleSheet("color: #888;")
            self.content_layout.addWidget(no_img)
            return

        self.title_label.setText(f"{len(images)} image(s) / {len(files)} fichiers")
        for path in images:
            pixmap = load_pixmap(path, max_width=180, max_height=120)
            if pixmap is None:
                continue
            container = QVBoxLayout()
            img_label = QLabel()
            img_label.setPixmap(pixmap)
            img_label.setAlignment(Qt.AlignCenter)
            name_label = QLabel(os.path.basename(path))
            name_label.setAlignment(Qt.AlignCenter)
            name_label.setStyleSheet("font-size: 10px; color: #aaa;")
            name_label.setWordWrap(True)
            container.addWidget(img_label)
            container.addWidget(name_label)
            self.content_layout.addLayout(container)


class DuplicatesTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Sélecteur de dossier racine
        self.root_picker = FolderPicker("Dossier à scanner")
        layout.addWidget(self.root_picker)

        # Filtre de taille minimale
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Taille min. (octets) :"))
        from PySide6.QtWidgets import QSpinBox
        self.min_size_spin = QSpinBox()
        self.min_size_spin.setRange(0, 2_147_483_647)  # max int32 (limite QSpinBox)
        self.min_size_spin.setValue(1)
        size_row.addWidget(self.min_size_spin)
        size_row.addStretch()
        layout.addLayout(size_row)

        # Bouton Scanner + progression
        btn_row = QHBoxLayout()
        self.scan_btn = QPushButton("Scanner les doublons")
        self.scan_btn.clicked.connect(self._start_scan)
        btn_row.addWidget(self.scan_btn)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        btn_row.addWidget(self.progress_bar, 1)
        layout.addLayout(btn_row)

        self.status_label = ProgressLabel()
        layout.addWidget(self.status_label)

        # Zone principale : tableau + preview côte à côte
        main_row = QHBoxLayout()

        # Tableau des résultats
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["", "Taille", "Copies", "Chemin exemple"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        main_row.addWidget(self.table, 3)

        # Panneau de preview
        self.preview_panel = ImagePreviewPanel()
        main_row.addWidget(self.preview_panel, 1)

        layout.addLayout(main_row, 1)

        # Boutons d'action
        action_row = QHBoxLayout()
        self.select_all_cb = QCheckBox("Sélectionner tous les groupes")
        self.select_all_cb.stateChanged.connect(self._toggle_all)
        action_row.addWidget(self.select_all_cb)
        action_row.addStretch()
        self.move_btn = QPushButton(f"Déplacer la sélection vers {QUARANTINE_DIR}/")
        self.move_btn.setEnabled(False)
        self.move_btn.clicked.connect(self._start_move)
        action_row.addWidget(self.move_btn)
        layout.addLayout(action_row)

        self._groups = []  # groupes de doublons actuels
        self._scan_worker = None
        self._move_worker = None

    def _start_scan(self):
        root = self.root_picker.path()
        if not root or not os.path.isdir(root):
            QMessageBox.warning(self, "Dossier invalide", "Veuillez sélectionner un dossier valide.")
            return

        self.scan_btn.setEnabled(False)
        self.move_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"Scan de {root}…")
        self.table.setRowCount(0)
        self._groups = []
        self.preview_panel.clear()

        self._scan_worker = DuplicateScanWorker(root, min_size=self.min_size_spin.value())
        self._scan_worker.progress.connect(self._on_scan_progress)
        self._scan_worker.finished.connect(self._on_scan_finished)
        self._scan_worker.error.connect(self._on_scan_error)
        self._scan_worker.start()

    def _on_scan_progress(self, phase, current, total):
        if phase == "scanning":
            self.status_label.setText(f"Liste des fichiers… {current} trouvés")
        elif phase == "hashing" and total > 0:
            self.progress_bar.setMaximum(total)
            self.progress_bar.setValue(current)
            self.status_label.setText(f"Hachage… {current}/{total} candidats")

    def _on_scan_finished(self, groups):
        self._groups = groups
        self.scan_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self._populate_table(groups)
        n_files = sum(len(g["files"]) for g in groups)
        wasted = sum(g["size"] * (len(g["files"]) - 1) for g in groups)
        self.status_label.setText(
            f"{len(groups)} groupe(s) de doublons trouvé(s) ({n_files} fichiers, "
            f"{human_size(wasted)} récupérable)."
        )
        if groups:
            self.move_btn.setEnabled(True)

    def _on_scan_error(self, msg):
        self.scan_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("Erreur.")
        QMessageBox.critical(self, "Erreur de scan", msg)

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

    def _on_selection_changed(self):
        """Met à jour la preview quand la sélection change."""
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            self.preview_panel.clear()
            return
        row = rows[0].row()
        if 0 <= row < len(self._groups):
            self.preview_panel.show_group(self._groups[row])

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
            QMessageBox.information(self, "Aucune sélection", "Sélectionnez au moins un groupe.")
            return

        root = self.root_picker.path()
        n_copies = sum(len(g["files"]) - 1 for g in selected)
        answer = QMessageBox.question(
            self, "Confirmer le déplacement",
            f"Déplacer {n_copies} copie(s) de doublon(s) vers {QUARANTINE_DIR}/ ?\n\n"
            "Le chemin le plus court de chaque groupe sera conservé à sa place.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self.move_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Déplacement des doublons…")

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
            f"{result['moved']} fichier(s) déplacé(s). Journal : {result['journal']}"
        )
        if result["errors"]:
            QMessageBox.warning(
                self, "Déplacement terminé avec erreurs",
                f"{result['moved']} déplacé(s), {len(result['errors'])} erreur(s) :\n"
                + "\n".join(result["errors"][:10])
            )
        else:
            QMessageBox.information(
                self, "Terminé",
                f"{result['moved']} fichier(s) déplacé(s) vers {QUARANTINE_DIR}/.\n"
                f"Journal : {result['journal']}"
            )
        # Re-scanner pour actualiser
        self._start_scan()

    def _on_move_error(self, msg):
        self.progress_bar.setVisible(False)
        self.scan_btn.setEnabled(True)
        self.move_btn.setEnabled(True)
        QMessageBox.critical(self, "Erreur de déplacement", msg)
