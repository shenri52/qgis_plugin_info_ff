# Fiche foncière FF

[![QGIS](https://img.shields.io/badge/QGIS-3.34%2B-green)](https://qgis.org/)
[![Qt6](https://img.shields.io/badge/Qt-5%20%2F%206-blue)](https://qgis.org/)

## Français

**Fiche foncière FF** est une extension QGIS qui simplifie la consultation des informations liées aux **parcelles**, aux **locaux** et aux **propriétaires** issues des **Fichiers fonciers du Cerema**. Elle est accessible depuis **Extensions → Fiche foncière FF** et depuis sa barre d'outils dédiée.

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
- **Outils de consultation cartographique** :
  - **FF Parcelle** : clic sur une parcelle (`pnb10_parcelle`) pour ouvrir sa fiche détaillée.
  - **FF Local** : clic sur un local (`pb0010_local`) pour ouvrir sa fiche ; si plusieurs locaux sont superposés sous le clic, un bandeau de sélection dédié permet de naviguer facilement entre eux (**liste déroulante + Précédent / Suivant**).
- **Fiches thématiques organisées en onglets** :
  - **Parcelle** : *Parcelle* (identification, localisation, adresse, contenance et caractéristiques), *Propriétaires*, *Bâti*, *Occupation du sol*, *Autres* (parcelle de référence, filiation, mutation, gestion fiscale et champs hors dictionnaire).
  - **Local** : *Local* (identification, position dans le bâtiment, localisation, adresse), *Propriétaires*, *Nature et occupation*, *Habitation et pièces*, *Surfaces*, *Construction*, *Fiscalité et mutation*, *Copropriété*, *Géocodage et RNB*, *Autres*.
  - **Propriétaires** : onglet *Synthèse* (résumé et tableau comparatif des droits) et onglet *Détail* avec bandeau de sélection mis en avant (**liste déroulante + Précédent / Suivant**) pour parcourir les rubriques (*Identité*, *Droit*, *Adresse et administratif*, *Classification*).
  - Les onglets sans donnée sont masqués. Les libellés sont alignés à gauche, les valeurs restent alignées en colonne, et les libellés commençant par « … » (détail du champ précédent) sont décalés vers la droite.
- **Réglages** (bouton **Réglages…** de la barre d'outils ou du menu) :
  - Onglets **Fiche Parcelle**, **Fiche Local** et **Sous-fiche Propriétaire** : cases à cocher pour choisir, champ par champ, les informations affichées dans les fiches (boutons *Tout cocher* / *Tout décocher*).
  - Onglet **Export** : champs des sorties CSV et PDF, inclusion et nombre maximum de propriétaires dans le PDF, paramètres de sortie (marge autour de la parcelle, opacité de l'orthophoto, mots-clés de repérage de l'orthophoto).
  - Les réglages sont mémorisés entre les sessions.
- **Exports prédéfinis** (boutons **Export CSV…** et **Fiche PDF…** de la fiche) :
  - **CSV** : séparateur `;`, UTF-8 avec BOM, une ligne par entité (tous les locaux sous le clic en mode Local), unités dans les en-têtes.
  - **PDF** (A4) : titre, carte, champs en deux colonnes, propriétaires numérotés, pied de page ; ouverture automatique à la fin de l'export.
  - Fond de carte du PDF, par ordre de priorité : orthophoto déjà chargée dans le projet, sinon flux WMS/WMTS, sinon vecteurs seuls avec la mention « Pas de fond disponible ».
  - Les noms anonymisés par le Cerema (`X`) sont remplacés par « Propriétaire anonymisé » ; si `proprietaire_droit` n'est pas chargée, une note l'indique.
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

- **2.5.0** – Version initiale
