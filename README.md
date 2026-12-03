# Fiche Fichier Foncier

[![QGIS](https://img.shields.io/badge/QGIS-3.34%2B-green)](https://qgis.org/)
[![Qt6](https://img.shields.io/badge/Qt-5%20%2F%206-blue)](https://qgis.org/)

## Français

**Fiche Fichier Foncier** est une extension QGIS qui simplifie la consultation des informations liées aux **parcelles**, aux **locaux** et aux **propriétaires** issues des **Fichiers fonciers du Cerema**. Elle est accessible depuis **Extensions → Fiche foncière FF** et depuis sa barre d'outils dédiée.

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
  - Le **nom technique** de chaque champ (par exemple `dcntpa`) s'affiche en infobulle au survol de son libellé.
  - La largeur de la fenêtre de fiche est limitée (960 px maximum) ; sa hauteur reste libre et le contenu défile.
- **Documentation du Cerema** : en bas de chaque fiche, trois boutons ouvrent la documentation dans le navigateur :
  - **Doc générale** : présentation des [Fichiers fonciers](https://datafoncier.cerema.fr/fichiers-fonciers) ;
  - **Doc parcelle** ou **Doc local** (selon la fiche) : documentation de la table [`pnb10_parcelle`](https://doc-datafoncier.cerema.fr/doc/ff/pnb10_parcelle) ou [`pb0010_local`](https://doc-datafoncier.cerema.fr/doc/ff/pb0010_local) ;
  - **Doc propriétaires** : documentation de la table [`proprietaire_droit`](https://doc-datafoncier.cerema.fr/doc/ff/proprietaire_droit), commune aux deux fiches.
- **Vue aérienne intégrée à QGIS** : le bouton **Vue aérienne** de la fiche ouvre une fenêtre non modale avec une mini-carte QGIS centrée sur la parcelle (contour de la parcelle, marqueur ou emprise du local, parcelles voisines). Par défaut, le fond est l'**orthophoto de l'IGN (Géoplateforme)**, gratuite et sans clé. Le zoom et le déplacement sont volontairement **limités** autour de la parcelle ; des boutons **＋ / －**, **Recentrer** et **Fermer** sont disponibles. Le flux est modifiable dans les réglages.
- **Réglages** (bouton **Réglages…** de la barre d'outils ou du menu) :
  - Onglet **Général** : options d'affichage communes aux fiches Parcelle et Local — **masquer les champs vides** et **afficher les noms techniques des champs** à côté des libellés. Ces options s'appliquent à l'ouverture de la prochaine fiche.
  - Onglets **Fiche Parcelle**, **Fiche Local** et **Sous-fiche Propriétaire** : cases à cocher pour choisir, champ par champ, les informations affichées dans les fiches (boutons *Tout cocher* / *Tout décocher*).
  - Onglet **Export** : champs des sorties CSV et PDF, inclusion et nombre maximum de propriétaires dans le PDF, paramètres de sortie (marge autour de la parcelle, opacité de l'orthophoto, mots-clés de repérage de l'orthophoto) et **flux de fond de carte** (voir ci-dessous).
  - Les réglages sont mémorisés entre les sessions. La fenêtre peut être réduite en hauteur (le contenu défile) et sa largeur est limitée.
- **Flux de fond de carte réglables** (onglet **Export** des réglages) : deux champs permettent de saisir l'**URI de source QGIS** (WMS, WMTS ou XYZ) utilisée pour :
  - la **fiche PDF** (flux de repli, utilisé si aucune orthophoto n'est trouvée dans le projet) ;
  - la **vue aérienne** de la fiche.

  Chaque champ dispose d'un bouton **Tester** (vérifie que le flux répond) et d'un bouton **Défaut** (rétablit l'orthophoto IGN). Un champ vide signifie « aucun fond ». Astuce : l'URI d'une couche raster du projet se trouve dans ses *Propriétés → Information → Source*.
- **Exports prédéfinis** (boutons **Export CSV…** et **Fiche PDF…** de la fiche) :
  - **CSV** : séparateur `;`, UTF-8 avec BOM, une ligne par entité (tous les locaux sous le clic en mode Local), unités dans les en-têtes.
  - **PDF** (A4) : titre, carte, champs en deux colonnes, propriétaires numérotés, pied de page ; ouverture automatique à la fin de l'export.
  - Fond de carte du PDF, par ordre de priorité : orthophoto déjà chargée dans le projet, sinon flux WMS/WMTS/XYZ défini dans les réglages, sinon vecteurs seuls avec la mention « Pas de fond disponible ».
  - Les noms anonymisés par le Cerema (`X`) sont remplacés par « Propriétaire anonymisé » ; si `proprietaire_droit` n'est pas chargée, une note l'indique.
- **Gestion de l'anonymisation** : détection automatique des valeurs masquées dans les livraisons anonymisées du Cerema (`X`, `XXX...`) avec affichage d'un message d'information sur les données sensibles.
- **Compatibilité** : QGIS **3.34+** et **QGIS 4** (Qt5 et Qt6).

### Installation

1. Téléchargez l'archive `.zip` de l'extension depuis la page des releases du dépôt.
2. Dans QGIS, ouvrez **Extensions → Installer/Gérer les extensions → Installer depuis un ZIP**.
3. Sélectionnez l'archive téléchargée et validez.

Aucune dépendance Python externe n'est requise en dehors de l'environnement standard de QGIS. La vue aérienne et le fond du PDF par défaut nécessitent une connexion internet (flux IGN).

### Historique des versions

- **2.6.1** – Trois boutons de documentation séparés (générale, parcelle ou local, propriétaires) ; largeur maximale de la fiche portée à 960 px.
- **2.6.0** – Liens vers la documentation du Cerema sur les fiches ; vue aérienne intégrée à QGIS (flux IGN réglable) ; nouvel onglet **Général** dans les réglages (champs vides, noms techniques, déplacés depuis le bas des fiches) ; flux de fond de carte du PDF et de la vue aérienne réglables ; largeurs maximales des fenêtres et réglages plus compacts ; SCR de repli corrigé (Lambert-93, EPSG:2154).
- **2.5.1** – Ajout du fichier LICENSE (GPL v2) ; compatibilité QGIS 4 déclarée via `qgisMaximumVersion` ; correction des énumérations Qt6 ; erreurs journalisées au lieu d'être ignorées ; renommage de variables ambiguës.
- **2.5.0** – Version initiale.
