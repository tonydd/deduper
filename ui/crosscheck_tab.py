"""Onglet 2 : Vérification B dans A — trouver les fichiers de A qui existent déjà dans B."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QProgressBar, QPushButton, QTableView, QVBoxLayout, QWidget,
)

from workers.scan_worker import CrossCheckWorker, MoveWorker
from .table_models import CrossCheckTableModel
from .widgets import FolderPicker, ProgressLabel


class CrossCheckTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Dossier source (A)
        self.source_picker = FolderPicker("Source (A)")
        layout.addWidget(self.source_picker)

        # Dossiers cibles (B) — liste dynamique
        targets_label = QLabel("Dossier(s) cible(s) (B) :")
        layout.addWidget(targets_label)
        self.targets_list = QVBoxLayout()
        layout.addLayout(self.targets_list)
        self._target_pickers = []
        self._add_target_picker()

        add_target_btn = QPushButton("+ Ajouter un dossier cible")
        add_target_btn.clicked.connect(self._add_target_picker)
        layout.addWidget(add_target_btn)

        # Dossier de destination (pour les fichiers déplacés)
        self.dest_picker = FolderPicker("Destination")
        layout.addWidget(self.dest_picker)

        # Nombre de workers
        workers_row = QHBoxLayout()
        workers_row.addWidget(QLabel("Workers :"))
        from PySide6.QtWidgets import QSpinBox
        self.workers_spin = QSpinBox()
        self.workers_spin.setRange(1, 64)
        self.workers_spin.setValue(2)
        self.workers_spin.setToolTip("Nombre de processus de hachage en parallèle")
        workers_row.addWidget(self.workers_spin)
        workers_row.addStretch()
        layout.addLayout(workers_row)

        # Bouton Vérifier + progression
        btn_row = QHBoxLayout()
        self.check_btn = QPushButton("Vérifier B dans A")
        self.check_btn.clicked.connect(self._start_check)
        btn_row.addWidget(self.check_btn)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        btn_row.addWidget(self.progress_bar, 1)
        layout.addLayout(btn_row)

        self.status_label = ProgressLabel()
        layout.addWidget(self.status_label)

        # Tableau des résultats (QTableView + modèle lazy)
        self.model = CrossCheckTableModel(self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)

        # Boutons d'action
        action_row = QHBoxLayout()
        self.select_all_cb = QCheckBox("Tout sélectionner")
        self.select_all_cb.setChecked(True)
        self.select_all_cb.stateChanged.connect(self._toggle_all)
        action_row.addWidget(self.select_all_cb)
        action_row.addStretch()
        self.move_btn = QPushButton("Déplacer la sélection vers Destination")
        self.move_btn.setEnabled(False)
        self.move_btn.clicked.connect(self._start_move)
        action_row.addWidget(self.move_btn)
        layout.addLayout(action_row)

        self._check_worker = None
        self._move_worker = None

    def _add_target_picker(self):
        picker = FolderPicker(f"Cible {len(self._target_pickers) + 1} (B)")
        self.targets_list.addWidget(picker)
        self._target_pickers.append(picker)

    def _get_targets(self):
        return [p.path() for p in self._target_pickers if p.path()]

    def _start_check(self):
        source = self.source_picker.path()
        targets = self._get_targets()
        dest = self.dest_picker.path()

        if not source or not os.path.isdir(source):
            QMessageBox.warning(self, "Source invalide", "Sélectionnez un dossier source (A) valide.")
            return
        if not targets:
            QMessageBox.warning(self, "Aucune cible", "Ajoutez au moins un dossier cible (B).")
            return
        for t in targets:
            if not os.path.isdir(t):
                QMessageBox.warning(self, "Cible invalide", f"Cible introuvable : {t}")
                return
        if not dest or not os.path.isdir(dest):
            QMessageBox.warning(self, "Destination invalide",
                                "Sélectionnez un dossier de destination valide pour les fichiers déplacés.")
            return

        self.check_btn.setEnabled(False)
        self.move_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"Vérification de {source} contre {len(targets)} cible(s)…")
        self.model.set_results([])

        self._check_worker = CrossCheckWorker(
            source, targets, max_workers=self.workers_spin.value(),
        )
        self._check_worker.progress.connect(self._on_check_progress)
        self._check_worker.finished.connect(self._on_check_finished)
        self._check_worker.error.connect(self._on_check_error)
        self._check_worker.start()

    def _on_check_progress(self, current, total, present, absent):
        if total > 0:
            self.progress_bar.setMaximum(total)
            self.progress_bar.setValue(current)
        self.status_label.setText(
            f"Vérification… {current}/{total}  (présents : {present}, absents : {absent})"
        )

    def _on_check_finished(self, result):
        self.check_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.model.set_results(result["present"])
        self.status_label.setText(
            f"Terminé. {len(result['present'])} présent(s) dans la(les) cible(s), "
            f"{len(result['absent'])} absent(s), {len(result['errors'])} erreur(s)."
        )
        if result["present"]:
            self.move_btn.setEnabled(True)
            self.select_all_cb.setChecked(True)

    def _on_check_error(self, msg):
        self.check_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("Erreur.")
        QMessageBox.critical(self, "Erreur de vérification", msg)

    def _toggle_all(self, state):
        self.model.check_all(state == Qt.Checked)

    def _start_move(self):
        sources = self.model.checked_sources()
        if not sources:
            QMessageBox.information(self, "Aucune sélection", "Sélectionnez au moins un fichier.")
            return
        dest = self.dest_picker.path()

        answer = QMessageBox.question(
            self, "Confirmer le déplacement",
            f"Déplacer {len(sources)} fichier(s) vers {dest} ?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self.move_btn.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Déplacement des fichiers…")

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
        self.status_label.setText(f"{result['moved']} fichier(s) déplacé(s).")
        QMessageBox.information(
            self, "Terminé",
            f"{result['moved']} fichier(s) déplacé(s) vers {self.dest_picker.path()}.\n"
            f"Journal : {result['journal']}"
        )
        self._start_check()  # actualiser

    def _on_move_error(self, msg):
        self.progress_bar.setVisible(False)
        self.check_btn.setEnabled(True)
        self.move_btn.setEnabled(True)
        QMessageBox.critical(self, "Erreur de déplacement", msg)
