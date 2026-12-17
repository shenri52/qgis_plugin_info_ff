# Fiche Fichier Foncier

Extension QGIS de consultation des **Fichiers fonciers du Cerema**. Elle permet d'identifier une parcelle ou un local depuis la carte et d'afficher une fiche détaillée, notamment ses caractéristiques cadastrales et ses propriétaires.

- **Données de référence :** https://doc-datafoncier.cerema.fr/doc/ff/
- **Dépôt GitHub :** https://github.com/shenri52/qgis_plugin_info_ff
- **Compatibilité :** QGIS 3.34 et versions ultérieures, y compris QGIS 4.
- **Licence :** GPL-2.0-or-later.

## Fonctionnalités

### Importer les Fichiers fonciers

L'assistant d'import permet de charger les couches depuis :

- une connexion PostgreSQL déjà enregistrée dans QGIS ;
- un ou plusieurs fichiers GeoPackage.

Pour PostgreSQL, le plugin réutilise la connexion choisie dans QGIS : il ne crée ni ne modifie de connexion et ne modifie aucune donnée en base.

Le plugin recherche les trois tables utilisées :

| Table | Contenu | Géométrie |
|---|---|---|
| `pnb10_parcelle` | Parcelles cadastrales | `geompar` dans PostgreSQL ; géométrie de la table dans un GeoPackage |
| `pb0010_local` | Locaux (logements, dépendances et locaux professionnels) | `geomloc` dans PostgreSQL ; géométrie de la table dans un GeoPackage |
| `proprietaire_droit` | Droits et informations sur les propriétaires | Table attributaire, sans géométrie nécessaire |

La reconnaissance tient compte des noms de tables usuels, y compris lorsqu'ils sont abrégés ou précédés/suivis d'un préfixe ou d'un suffixe. Lorsque le nom ne suffit pas, le plugin peut examiner les champs pour identifier le rôle de la table.

Le millésime (quatre chiffres, par exemple 2024) est à saisir. Le champ **Département** est facultatif : s'il est renseigné (par exemple `75`, `2A` ou `971`), les couches sont classées dans un sous-groupe `année/département` ; s'il reste vide, elles sont directement placées dans le groupe du millésime. L'absence de code département ne bloque donc pas l'import. L'import évite de recharger une couche déjà présente depuis la même source. La table des propriétaires est facultative : son absence ne bloque pas la consultation des parcelles et des locaux.

> **Note :** l'import par l'assistant n'est pas obligatoire. Les fiches interrogent toute couche du projet qui contient les champs attendus (par exemple `idpar`, `idlocal`, `idprocpte`), qu'elle ait été importée par l'extension ou ajoutée autrement.

### Consulter les fiches depuis la carte

Après le chargement des couches, activer l'outil **Parcelle** ou **Local** dans la barre d'outils **Fiche Fichier Foncier**, puis cliquer sur la carte. Les propriétaires sont consultables depuis les onglets de la fiche.

- **Fiche Parcelle** : identification cadastrale, localisation, adresse, contenance, propriétaires, bâti, occupation du sol et autres informations disponibles.
- **Fiche Local** : identification et adresse, propriétaires, nature et occupation, habitation et pièces, surfaces, construction, fiscalité, mutation, copropriété, géocodage et RNB.
- **Propriétaires** (onglet des fiches Parcelle et Local) : synthèse des droits et consultation détaillée des informations disponibles pour chaque propriétaire.

Lorsque plusieurs locaux se trouvent sous le clic, un sélecteur permet de passer de l'un à l'autre. Dans l'onglet Propriétaires, le double-clic sur une ligne de la synthèse ouvre le détail du propriétaire correspondant.

Les onglets sans donnée sont masqués. Les champs absents du dictionnaire sont regroupés dans l'onglet **Autres**. Le nom technique d'un champ peut être consulté au survol de son libellé.

### Vue aérienne

Le bouton **Vue aérienne** ouvre une mini-carte QGIS centrée sur la parcelle ou le local sélectionné. Le fond IGN est proposé par défaut. Le flux peut être modifié dans les réglages.

### Exports

- **Export CSV** : sortie prédéfinie d'une quinzaine de champs environ, pour la parcelle affichée ou pour tous les locaux sous le clic. Les champs exportés se règlent dans les réglages.
- **Fiche PDF** : génération d'une fiche A4 comprenant les informations principales, une carte et les propriétaires lorsque les données sont disponibles. Le PDF est ouvert automatiquement après sa création.

Le fond cartographique du PDF utilise, par ordre de priorité, une orthophoto déjà chargée dans le projet, puis le flux de repli configuré dans les réglages. Si aucun fond n'est disponible, la carte est produite sans fond.

### Réglages

Les réglages permettent notamment de :

- masquer les champs vides ;
- afficher ou non les noms techniques des champs ;
- choisir les informations affichées dans les fiches Parcelle, Local et Propriétaire ;
- choisir les champs exportés et régler les paramètres du PDF ;
- configurer les flux de fond de carte utilisés par le PDF et la vue aérienne.

Les préférences sont enregistrées dans le profil QGIS de l'utilisateur et conservées entre les sessions. Elles sont communes à tous les projets.

## Installation

1. Télécharger l'archive ZIP du plugin depuis les versions publiées du dépôt GitHub.
2. Dans QGIS, ouvrir **Extensions → Installer/Gérer les extensions → Installer depuis un ZIP**.
3. Sélectionner l'archive ZIP et valider.
4. Utiliser la barre d'outils **Fiche Fichier Foncier** ou le menu Extensions.

Aucune dépendance Python externe n'est requise en dehors de l'environnement standard de QGIS.

## Données et confidentialité

Les Fichiers fonciers peuvent contenir des informations relatives aux propriétaires. Certaines livraisons sont anonymisées : les noms peuvent notamment être remplacés par `X`. Le plugin signale les valeurs anonymisées lorsqu'elles sont rencontrées.

L'accès, la conservation et l'utilisation des données doivent respecter les conditions de mise à disposition du Cerema et les règles applicables aux données personnelles.

## Documentation

- [Documentation des Fichiers fonciers – Cerema](https://doc-datafoncier.cerema.fr/doc/ff/)
- [Dépôt et historique du projet](https://github.com/shenri52/qgis_plugin_info_ff)
- [Signaler un problème](https://github.com/shenri52/qgis_plugin_info_ff/issues)
- [Fiche LOVAC](https://github.com/shenri52/qgis_fiche_lovac)

## Historique

### 2.7.2
- Import : champ Département facultatif pour classer les couches dans un sous-groupe du millésime ; sans code, les couches restent directement dans le groupe de l'année.

### 2.7.1
- Un champ sensible vide (SIREN, date de naissance…) n'est plus affiché comme anonymisé : seules les valeurs d'anonymisation (« X »…) le sont.
- Nom du plugin unifié « Fiche Fichier Foncier » (menu, barre d'outils, journal, messages, PDF).
- Fenêtre des réglages adaptée aux petits écrans : page Export défilante, fenêtre centrée dans l'écran.
- Liens du dépôt corrigés dans les métadonnées ; description alignée sur le fonctionnement réel : les couches du projet sont utilisables même si elles n'ont pas été importées par l'extension.

### 2.7.0
- Assistant d'import avec choix de la source PostgreSQL ou GeoPackage.
- Recherche des tables utiles dans un ou plusieurs GeoPackage.
- Reconnaissance des tables par leur nom puis, si nécessaire, par les champs.
- Chargement de toutes les couches utiles trouvées.

### 2.6.1
- Boutons distincts vers la documentation générale, celle de la parcelle ou du local, et celle des propriétaires.
- Suppression du bouton Street View.

### 2.6.0
- Documentation Cerema accessible depuis les fiches.
- Vue aérienne intégrée à QGIS et flux IGN réglable.
- Réglages généraux pour les champs vides et les noms techniques.
- Paramétrage des fonds cartographiques du PDF et de la vue aérienne.
- Fenêtres et réglages redimensionnés pour une utilisation plus confortable.

### 2.5.1
- Ajout de la licence GPL.
- Compatibilité QGIS 4 et corrections Qt6.
- Journalisation des erreurs.

### 2.5.0
- Première version.
