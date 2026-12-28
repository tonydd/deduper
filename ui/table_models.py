"""Modèles de tableau lazy (QAbstractTableModel) pour les grandes listes.

Contrairement à QTableWidget qui crée un widget pour chaque cellule,
ces modèles ne stockent que les données et ne créent les items qu'à la
visibilité — essentiel pour les listes de plusieurs milliers d'entrées.
"""

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from core.hasher import human_size


class DuplicatesTableModel(QAbstractTableModel):
    """Modèle lazy pour les groupes de doublons.

    Colonnes : [checkbox, taille, copies, chemin exemple]
    """

    HEADERS = ["", "Taille", "Copies", "Chemin exemple"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._groups = []       # list of duplicate group dicts
        self._checked = set()   # set of row indices that are checked

    def set_groups(self, groups: list):
        self.beginResetModel()
        self._groups = groups
        self._checked = set(range(len(groups)))  # all checked by default
        self.endResetModel()

    def get_group(self, row: int) -> dict:
        return self._groups[row]

    def checked_groups(self) -> list:
        return [self._groups[i] for i in sorted(self._checked)]

    def check_all(self, checked: bool):
        self._checked = set(range(len(self._groups))) if checked else set()
        if self._groups:
            top_left = self.index(0, 0)
            bottom_right = self.index(len(self._groups) - 1, 0)
            self.dataChanged.emit(top_left, bottom_right, [Qt.CheckStateRole])

    # --- QAbstractTableModel interface ---

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self._groups)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self.HEADERS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.HEADERS[section]
        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlags:
        if not index.isValid():
            return Qt.NoItemFlags
        if index.column() == 0:
            return Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        row, col = index.row(), index.column()
        if row >= len(self._groups):
            return None

        group = self._groups[row]

        if role == Qt.CheckStateRole and col == 0:
            return Qt.Checked if row in self._checked else Qt.Unchecked

        if role == Qt.DisplayRole:
            if col == 1:
                return human_size(group["size"])
            if col == 2:
                return str(len(group["files"]))
            if col == 3:
                return group["files"][0]

        if role == Qt.ToolTipRole and col == 3:
            return "\n".join(group["files"])

        if role == Qt.UserRole and col == 1:
            return group["size"]

        return None

    def setData(self, index: QModelIndex, value, role: int = Qt.EditRole) -> bool:
        if not index.isValid() or index.column() != 0:
            return False
        if role == Qt.CheckStateRole:
            row = index.row()
            if value == Qt.Checked:
                self._checked.add(row)
            else:
                self._checked.discard(row)
            self.dataChanged.emit(index, index, [Qt.CheckStateRole])
            return True
        return False


class CrossCheckTableModel(QAbstractTableModel):
    """Modèle lazy pour les résultats de crosscheck.

    Colonnes : [checkbox, fichier source (A), trouvé dans (B)]
    """

    HEADERS = ["", "Fichier source (A)", "Trouvé dans (B)"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._present = []      # list of (source_path, target_path)
        self._checked = set()

    def set_results(self, present: list):
        self.beginResetModel()
        self._present = present
        self._checked = set(range(len(present)))
        self.endResetModel()

    def checked_sources(self) -> list:
        return [self._present[i][0] for i in sorted(self._checked)]

    def check_all(self, checked: bool):
        self._checked = set(range(len(self._present))) if checked else set()
        if self._present:
            top_left = self.index(0, 0)
            bottom_right = self.index(len(self._present) - 1, 0)
            self.dataChanged.emit(top_left, bottom_right, [Qt.CheckStateRole])

    # --- QAbstractTableModel interface ---

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self._present)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self.HEADERS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.HEADERS[section]
        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlags:
        if not index.isValid():
            return Qt.NoItemFlags
        if index.column() == 0:
            return Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        row, col = index.row(), index.column()
        if row >= len(self._present):
            return None

        src, tgt = self._present[row]

        if role == Qt.CheckStateRole and col == 0:
            return Qt.Checked if row in self._checked else Qt.Unchecked

        if role == Qt.DisplayRole:
            if col == 1:
                return src
            if col == 2:
                return tgt

        return None

    def setData(self, index: QModelIndex, value, role: int = Qt.EditRole) -> bool:
        if not index.isValid() or index.column() != 0:
            return False
        if role == Qt.CheckStateRole:
            row = index.row()
            if value == Qt.Checked:
                self._checked.add(row)
            else:
                self._checked.discard(row)
            self.dataChanged.emit(index, index, [Qt.CheckStateRole])
            return True
        return False
