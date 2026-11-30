# Fiche Foncière FF

[![QGIS](https://img.shields.io/badge/QGIS-3.34%2B-green)](https://qgis.org/)
[![Qt6](https://img.shields.io/badge/Qt-5%20%2F%206-blue)](https://qgis.org/)

## Français

**Fiche Foncière FF** est une extension QGIS qui simplifie la consultation des informations liées aux **parcelles**, aux **locaux** et aux **propriétaires** issues des **Fichiers fonciers du Cerema**. Elle est accessible depuis **Extensions → Fichiers Fonciers** et depuis la barre d'outils dédiée.

Dans la version actuelle, l'extension s'appuie exclusivement sur **trois tables** des Fichiers fonciers (les autres tables du modèle Cerema ne sont pas chargées ni exploitées dans cette version, mais sont à l'étude) :

- **`pnb10_parcelle`** : parcelles (géométrie `geompar`) ;
- **`pb0010_local`** : locaux (géométrie `geomloc`) ;
- **`proprietaire_droit`** : droits et propriétaires (table attributaire non spatiale, facultative).

Dictionnaire de référence : [Documentation Datafoncier – Fichiers fonciers (Cerema)](https://doc-datafoncier.cerema.fr/doc/ff/).

### Fonctionnalités

- **Assistant de chargement PostgreSQL en lecture seule** :
  - Utilise uniquement une connexion PostgreSQL déjà enregistrée dans QGIS (aucune connexion n'est créée ni modifiée, aucune table ou donnée n'est altérée).
  - Aucune demande d'authentification avant la sélection explicite d'une connexion, avec indicateur visuel d'attente lors de la lecture des schémas et de l'analyse des tables.
  - Repère automatiquement les tables Cerema (`pnb10_parcelle`, `pb0010_local`, `proprietaire_droit`), même avec préfixes ou suffixes, et charge uniquement `geompar`, `geomloc` ainsi que la table non spatiale des propriétaires.
  - Regroupe les couches dans l'arbre des couches par **millésime** (saisi sur 4 chiffres) et évite les doublons si une couche de même source est déjà présente dans le projet.
  - Fonctionnement non bloquant si `proprietaire_droit` est absente ou inaccessible : la consultation des parcelles et des locaux reste pleinement disponible avec un message explicite.
- **Outils de consultation cartographique et sur sélection** :
  - **FF Parcelle** : clic sur une parcelle (`pnb10_parcelle`) pour ouvrir sa fiche détaillée.
  - **FF Local** : clic sur un local (`pb0010_local`) pour ouvrir sa fiche ; si plusieurs locaux sont superposés sous le clic, un bandeau de sélection dédié permet de naviguer facilement entre eux (**Liste déroulante + Précédent / Suivant**).
  - **Fiche de l'entité sélectionnée** : ouvre la fiche correspondant à la sélection courante de la couche active.
- **Fiches thématiques organisées en onglets** :
  - **Parcelle** : *Parcelle* (identification, localisation, adresse, contenance et caractéristiques), *Propriétaires*, *Bâti*, *Occupation du sol*, *Autres* (parcelle de référence, filiation, mutation, gestion fiscale et champs hors dictionnaire).
  - **Local** : *Local* (identification, position dans le bâtiment, localisation, adresse), *Propriétaires*, *Nature et occupation*, *Habitation et pièces*, *Surfaces*, *Construction*, *Fiscalité et mutation*, *Copropriété*, *Géocodage et RNB*, *Autres*.
  - **Propriétaires** : onglet *Synthèse* (résumé et tableau comparatif des droits) et onglet *Détail* avec bandeau de sélection mis en avant (**Liste déroulante + Précédent / Suivant**) pour parcourir les rubriques (*Identité*, *Droit*, *Adresse et administratif*, *Classification*).
- **Gestion de l'anonymisation et options d'affichage** :
  - Détection automatique des valeurs masquées dans les livraisons anonymisées du Cerema (`X`, `XXX...`) avec affichage d'un message d'information sur les données sensibles.
  - Option pour masquer ou afficher les champs vides, et option pour afficher les noms techniques des colonnes PostgreSQL à côté des libellés décodés.
- **Compatibilité** : QGIS **3.34+** et **QGIS 4** (Qt5 et Qt6).

### Installation

1. Téléchargez l'archive `.zip` de l'extension depuis la page des releases du dépôt.
2. Dans QGIS, ouvrez **Extensions → Installer/Gérer les extensions → Installer depuis un ZIP**.
3. Sélectionnez l'archive téléchargée et validez.

Aucune dépendance Python externe n'est requise en dehors de l'environnement standard de QGIS.

### Historique des versions

- **2.3.4** – Mise en avant de la sélection des locaux superposés (liste déroulante et boutons *Précédent* / *Suivant*), précision du périmètre des 3 tables dans les métadonnées et harmonisation de la documentation.
- **2.3.1** – Animation d'attente dès la sélection de la connexion PostgreSQL, mise en avant du sélecteur de droit dans l'onglet *Détail* (*Droit X sur Y* + navigation), déplacement de la *Gestion fiscale* dans l'onglet *Autres*, simplification de l'en-tête (parcelle et commune uniquement) et titre de fenêtre générique.
- **2.3.0** – Stabilisation de l'architecture modulaire (`fiche_ff.py`, `ff_dialog.py`, `ff_import_dialog.py`, `ff_schema.py`, `ff_utils.py`).
- **2.2.5** – Chargement de `proprietaire_droit` comme table PostgreSQL non spatiale afin de conserver les informations propriétaires lors des interrogations.
- **2.2.2** – Indicateur d'attente lors de l'analyse des tables, détection des tables Cerema avec préfixes/suffixes, reconnaissance de l'anonymisation `X` et icônes SVG.
- **2.2.1** – Absence de sollicitation des identifiants avant le choix explicite d'une connexion et saisie manuelle du millésime.

---

## English

**Fiche Foncière FF** is a QGIS plugin that simplifies querying information related to **land parcels**, **premises/buildings**, and **owners** from the **French Cerema Fichiers fonciers**. It is available from **Plugins → Fichiers Fonciers** and from the dedicated toolbar.

In the current version, the plugin relies exclusively on **three core tables** (other tables from the Cerema model are neither loaded nor queried in this release, though they are under consideration):

- **`pnb10_parcelle`**: parcels (`geompar` geometry);
- **`pb0010_local`**: premises / units (`geomloc` geometry);
- **`proprietaire_droit`**: ownership rights and owners (non-spatial attribute table, optional).

Reference data dictionary: [Datafoncier Documentation – Fichiers fonciers (Cerema)](https://doc-datafoncier.cerema.fr/doc/ff/).

### Features

- **Read-only PostgreSQL import wizard**:
  - Uses only an existing QGIS PostgreSQL connection (never creates or alters connections, tables, or database records).
  - No password prompt is triggered before explicitly selecting a connection, with visual progress feedback while reading schemas and scanning tables.
  - Automatically detects Cerema tables (`pnb10_parcelle`, `pb0010_local`, `proprietaire_droit`), including prefixed or suffixed table names, loading only `geompar`, `geomloc`, and the non-spatial owners table.
  - Groups loaded layers by **vintage year** (4-digit input) and prevents duplicate layers from the same data source.
  - Graceful fallback when `proprietaire_droit` is missing or inaccessible: parcel and premise queries remain fully operational with an informative notice.
- **Map identify and selection tools**:
  - **FF Parcelle**: click a parcel (`pnb10_parcelle`) to open its detailed form.
  - **FF Local**: click a premise (`pb0010_local`) to open its form; when multiple units overlap at the clicked location, a highlighted selector bar lets you switch between them (**dropdown + Previous / Next buttons**).
  - **Selected feature form**: opens the form for the currently selected feature in the active layer.
- **Thematic tabbed forms**:
  - **Parcel**: *Parcelle* (identification, location, address, area and characteristics), *Propriétaires* (owners), *Bâti* (buildings), *Occupation du sol* (land use), *Autres* (reference parcel, lineage, mutation, tax management and unmapped fields).
  - **Premise**: *Local*, *Propriétaires*, *Nature et occupation*, *Habitation et pièces*, *Surfaces*, *Construction*, *Fiscalité et mutation*, *Copropriété*, *Géocodage et RNB*, *Autres*.
  - **Owners**: *Synthèse* tab (summary and comparative table of rights) and *Détail* tab with a highlighted selector bar (**dropdown + Previous / Next buttons**) across *Identité*, *Droit*, *Adresse et administratif*, and *Classification*.
- **Anonymization handling and display toggles**:
  - Automatically detects masked values in anonymized Cerema datasets (`X`, `XXX...`) and displays a notice on restricted personal fields.
  - Toggle switches to hide/show empty fields and to display raw PostgreSQL field names alongside decoded labels.
- **Compatibility**: QGIS **3.34+** and **QGIS 4** (Qt5 and Qt6).

### Installation

1. Download the plugin `.zip` archive from the repository releases page.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the downloaded archive and install.

No external Python dependencies are required beyond standard QGIS libraries.

### Version history

- **2.3.4** – Highlighted selector bar for overlapping premises (dropdown + *Previous* / *Next* buttons), clarified 3-table scope in plugin metadata, and updated documentation.
- **2.3.1** – Added loading animation on PostgreSQL connection selection, highlighted right selector in the *Detail* tab (*Droit X sur Y* + navigation), moved *Tax management* into *Others*, simplified header (parcel and municipality only), and generic window title.
- **2.3.0** – Modular codebase architecture (`fiche_ff.py`, `ff_dialog.py`, `ff_import_dialog.py`, `ff_schema.py`, `ff_utils.py`).
- **2.2.5** – Restored loading `proprietaire_droit` as a non-spatial PostgreSQL table for owner lookups.
- **2.2.2** – Added table scanning progress indicator, prefixed/suffixed Cerema table matching, `X` anonymization detection, and SVG toolbar icons.
- **2.2.1** – Deferred credential prompts until explicit connection selection and manual 4-digit vintage input.

## Licence / License

GPL-2.0
