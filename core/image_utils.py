"""Utilitaires pour la détection et le chargement d'images."""

import os

# Extensions d'images supportées par Qt
IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp",
    ".webp", ".tiff", ".tif", ".svg", ".ico",
}


def is_image(path: str) -> bool:
    """Vérifie si un fichier est une image d'après son extension."""
    return os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS


def load_pixmap(path: str, max_width: int = 200, max_height: int = 200):
    """Charge une image et la redimensionne pour la preview.

    Args:
        path: Chemin vers le fichier image.
        max_width: Largeur maximale de la preview.
        max_height: Hauteur maximale de la preview.

    Returns:
        QPixmap redimensionnée, ou None si le chargement échoue.
    """
    from PySide6.QtGui import QPixmap

    if not is_image(path):
        return None
    pixmap = QPixmap(path)
    if pixmap.isNull():
        return None
    return pixmap.scaled(
        max_width, max_height,
        aspectRatioMode=1,  # Qt.KeepAspectRatio
        transformMode=1,    # Qt.SmoothTransformation
    )
