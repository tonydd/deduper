# Deduper

Gestionnaire de fichiers doublons multiplateforme (Linux + Windows) avec interface graphique moderne.

## Fonctionnalités

### 1. Trouver les doublons
Scanne un dossier ou un disque entier récursivement. Les doublons réels sont
détectés par hachage du contenu (SHA-1). Les copies supplémentaires sont
déplacées vers un dossier `_DUPLICATES` à la racine du scan, en préservant
leurs chemins relatifs d'origine. `_DUPLICATES` est exclu de tous les scans
futurs.

### 2. Vérifier B dans A
Fournit un dossier source (A) et un ou plusieurs dossiers cibles (B). L'outil
vérifie récursivement quels fichiers de A existent déjà (par contenu) dans
n'importe quel dossier B. Les résultats sont listés avec des cases à cocher —
sélectionnez des fichiers et déplacez-les vers un dossier de destination choisi.

## Installation

Nécessite Python 3.10+.

```bash
pip install -r requirements.txt
```

## Utilisation

```bash
python app.py
```

## Structure du projet

```
├── app.py                  # Point d'entrée
├── core/
│   ├── hasher.py           # Hachage SHA-1 (partiel + complet)
│   ├── scanner.py          # Parcours récursif avec exclusions
│   ├── duplicates.py       # Moteur de détection de doublons
│   ├── crosscheck.py       # Moteur « Vérifier B dans A »
│   └── mover.py            # Opérations de déplacement avec journal d'annulation
├── ui/
│   ├── main_window.py      # Fenêtre principale (à onglets)
│   ├── duplicates_tab.py   # Onglet 1 : Trouver les doublons
│   ├── crosscheck_tab.py   # Onglet 2 : Vérifier B dans A
│   └── widgets.py          # Widgets partagés
├── workers/
│   └── scan_worker.py      # Workers QThread en arrière-plan
├── resources/
│   └── style.qss           # Thème sombre
└── tests/                  # Tests unitaires pytest
```

## Exécution des tests

```bash
python -m pytest tests/ -v
```

## Construction des binaires de release

### Automatique (GitHub Actions)

Poussez un tag de version pour déclencher les builds automatiques pour Linux et Windows :

```bash
git tag v1.0.0
git push origin v1.0.0
```

Les binaires sont joints à la release GitHub. Vous pouvez aussi déclencher un
build manuellement depuis l'onglet Actions sans taguer.

### Manuelle (locale)

```bash
pip install pyinstaller
pyinstaller deduper.spec --clean --noconfirm
```

Le binaire est produit dans `dist/Deduper` (Linux) ou `dist/Deduper.exe` (Windows).

> **Note :** PyInstaller ne peut pas faire de compilation croisée. Compilez sur
> chaque OS nativement, ou utilisez le workflow GitHub Actions ci-dessus.

## Sécurité

- Chaque opération de déplacement écrit un journal JSONL. Les fichiers peuvent
  être restaurés avec la fonction `undo()` dans `core/mover.py`.
- Avant chaque déplacement, le SHA-1 du fichier source est revérifié contre la
  copie conservée.
- Les liens symboliques, les liens physiques et les répertoires système
  (`$RECYCLE.BIN`, `System Volume Information`, etc.) sont ignorés lors du scan.
