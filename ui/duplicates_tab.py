"""Onglet 1 : Trouver les doublons — scanner un dossier et déplacer les copies vers _DUPLICATES."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QProgressBar, QPushButton, QScrollArea, QSplitter, QTableView,
    QVBoxLayout, QWidget,
)

from core.hasher import human_size
from core.image_utils import is_image, load_pixmap
from core.mover import QUARANTINE_DIR
from workers.scan_worker import DuplicateScanWorker, MoveWorker
from .table_models import DuplicatesTableModel
from .widgets import FolderPicker, ProgressLabel


class ImagePreviewPanel(QFrame):
    """Panneau affichant les miniatures des images d'un groupe de doublons."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumWidth(180)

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
            pixmap = load_pixmap(path, max_width=280, max_height=200)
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

        # Filtre de taille minimale + nombre de workers
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Taille min. (octets) :"))
        from PySide6.QtWidgets import QSpinBox
        self.min_size_spin = QSpinBox()
        self.min_size_spin.setRange(0, 2_147_483_647)  # max int32 (limite QSpinBox)
        self.min_size_spin.setValue(1)
        size_row.addWidget(self.min_size_spin)
        size_row.addSpacing(20)
        size_row.addWidget(QLabel("Workers :"))
        self.workers_spin = QSpinBox()
        self.workers_spin.setRange(1, 64)
        self.workers_spin.setValue(2)
        self.workers_spin.setToolTip("Nombre de processus de hachage en parallèle")
        size_row.addWidget(self.workers_spin)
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

        # Zone principale : tableau + preview dans un QSplitter redimensionnable
        splitter = QSplitter(Qt.Horizontal)

        # Tableau des résultats (QTableView + modèle lazy)
        self.model = DuplicatesTableModel(self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.table)

        # Panneau de preview (redimensionnable via le splitter)
        self.preview_panel = ImagePreviewPanel()
        splitter.addWidget(self.preview_panel)

        # Tailles initiales : tableau 70%, preview 30%
        splitter.setSizes([700, 300])
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter, 1)

        # Boutons d'action
        action_row = QHBoxLayout()
        self.select_all_cb = QCheckBox("Sélectionner tous les groupes")
        self.select_all_cb.setChecked(True)
        self.select_all_cb.stateChanged.connect(self._toggle_all)
        action_row.addWidget(self.select_all_cb)
        action_row.addStretch()
        self.move_btn = QPushButton(f"Déplacer la sélection vers {QUARANTINE_DIR}/")
        self.move_btn.setEnabled(False)
        self.move_btn.clicked.connect(self._start_move)
        action_row.addWidget(self.move_btn)
        layout.addLayout(action_row)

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
        self.model.set_groups([])
        self.preview_panel.clear()

        self._scan_worker = DuplicateScanWorker(
            root, min_size=self.min_size_spin.value(),
            max_workers=self.workers_spin.value(),
        )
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
        self.scan_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.model.set_groups(groups)
        n_files = sum(len(g["files"]) for g in groups)
        wasted = sum(g["size"] * (len(g["files"]) - 1) for g in groups)
        self.status_label.setText(
            f"{len(groups)} groupe(s) de doublons trouvé(s) ({n_files} fichiers, "
            f"{human_size(wasted)} récupérable)."
        )
        if groups:
            self.move_btn.setEnabled(True)
            self.select_all_cb.setChecked(True)

    def _on_scan_error(self, msg):
        self.scan_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("Erreur.")
        QMessageBox.critical(self, "Erreur de scan", msg)

    def _on_selection_changed(self, selected, deselected):
        """Met à jour la preview quand la sélection change."""
        indexes = self.table.selectionModel().selectedRows()
        if not indexes:
            self.preview_panel.clear()
            return
        row = indexes[0].row()
        group = self.model.get_group(row)
        self.preview_panel.show_group(group)

    def _toggle_all(self, state):
        self.model.check_all(state == Qt.Checked)

    def _start_move(self):
        selected = self.model.checked_groups()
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
