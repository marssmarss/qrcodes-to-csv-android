# QR Codes to CSV (Android)

Application mobile et tablette Android permettant de scanner des QR codes d'inventaire en rafale via la caméra, de vérifier ou modifier chaque ligne enregistrée et d'exporter l'ensemble au format CSV (séparateur point-virgule, encodage UTF-8 avec BOM pour Excel).

## Fonctionnalités

- **Scan en continu par caméra** :
  - Détection temps réel avec `ZBar` (`pyzbar`) et signal sonore de validation ou d'erreur.
  - Protection anti-doublon automatique sur les éléments déjà ajoutés à la liste.
  - Bascule entre la caméra arrière et la caméra frontale directement depuis l'interface.
- **Format CSV d'inventaire à 7 colonnes** :
  - Structure attendue dans chaque QR code (séparée par `;`) et générée à l'export :
    `CELLULE DETENTRICE;DESIGNATION;MARQUE OU CONSTRUCTEUR;MODELE REFERENCE ( RA );NUMERO DE SERIE;EMPLACEMENT;VERIFICATION OBSERVATION`
  - Exemple de contenu encodé : `REMATIS;Visseuse;AEG;AEG-VIS14;3021357;ATELIER;HS`
- **Édition avant export** :
  - Suppression individuelle ou modification champ par champ d'une ligne scannée.
  - Champ **Observation globale** permettant de remplacer d'un seul coup la 7e colonne (`VERIFICATION OBSERVATION`) sur toutes les lignes exportées.
- **Ergonomie et personnalisation** :
  - Adaptation automatique en mode Portrait (smartphone) et Paysage (tablette).
  - Arrière-plan personnalisable depuis la galerie ou le dossier `Download` (avec respect du ratio d'image).
  - Export direct dans `/storage/emulated/0/Download` avec choix du nom de fichier.

## Structure du dépôt

- `main.py` : Code source principal développé avec **Python 3.11** et **Kivy 2.3.0**.
- `buildozer.spec` : Configuration de compilation Android (`minapi = 24`, `api = 35`, NDK `25b`).
- `icon.png` : Icône de l'application (générée automatiquement lors du build si absente).
- `.github/workflows/build-apk.yml` : Workflow GitHub Actions compilant deux APK distincts en parallèle (`armeabi-v7a` 32 bits et `arm64-v8a` 64 bits).

## Compiler une nouvelle version de l'APK

1. Modifiez les fichiers souhaités sur GitHub et validez (**Commit changes**).
2. Ouvrez l'onglet **Actions** du dépôt puis sélectionnez **Compiler APK Android (32b et 64b)**.
3. Cliquez sur **Run workflow**.
4. Téléchargez l'archive `.zip` correspondant à votre appareil dans la section **Artifacts** en bas de page (`32-bit` ou `64-bit`).

## Installation et autorisations sur Android

1. Décompressez l'archive `.zip` et installez le fichier `.apk` (désinstallez toute ancienne version au préalable).
2. Accordez l'autorisation **Appareil photo** au premier lancement.
3. Sur **Android 11 à 15**, autorisez l'**Accès à tous les fichiers** lorsque l'écran système s'ouvre (ou via **Paramètres > Applications > Accès spécial > Accès à tous les fichiers**) afin d'enregistrer les fichiers CSV dans le dossier `Download`.
