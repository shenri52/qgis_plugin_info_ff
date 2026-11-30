## 2.2.5
- Restaure le chargement de `proprietaire_droit` comme table PostgreSQL non spatiale afin de conserver les informations propriétaires dans les interrogations.
- Le statut OK / absent des propriétaires reste affiché ; seules les géométries `geompar` et `geomloc` sont chargées pour les couches spatiales.

# Fiche Foncière FF (v2.2.0)

Outil de consultation des **Fichiers fonciers du Cerema** dans QGIS.

## Chargement des couches depuis PostgreSQL

L'action **Importer les couches des Fichiers fonciers** utilise exclusivement une connexion PostgreSQL déjà enregistrée dans QGIS.

- Si la connexion n'existe pas, l'utilisateur doit la créer au préalable dans QGIS.
- Le plugin ne crée, ne modifie et ne supprime aucune connexion.
- Le plugin ne crée, ne modifie et ne supprime aucune table ou donnée PostgreSQL.
- Il lit les schémas et les tables accessibles, puis ajoute les couches au projet QGIS.
- Les couches sont regroupées par millésime. Le millésime est détecté dans le nom des tables lorsqu'il y figure ; sinon il peut être saisi dans la boîte de dialogue.
- Les couches déjà chargées depuis la même source ne sont pas ajoutées une seconde fois.
- Les droits effectifs restent ceux du compte PostgreSQL utilisé par la connexion : les comptes agents doivent être configurés en lecture seule côté PostgreSQL.

Tables recherchées : `pnb10_parcelle`, `pb0010_local`, `proprietaire_droit`.
Les colonnes géométriques trouvées dans PostgreSQL sont chargées séparément (par exemple `geompar` et `geomloc`). Les noms des tables, les géométries et le millésime sont conservés dans les noms des couches.

## Outils de consultation

- **FF Parcelle** : clic sur une parcelle (`pnb10_parcelle`) -> fiche parcelle.
- **FF Local** : clic sur un local (`pb0010_local`) -> fiche local.
- **Fiche de l'entité sélectionnée** : ouvre la fiche de la sélection courante.

Dans les fiches, les propriétaires (`proprietaire_droit`) sont lus via `idprocpte` si la table est chargée.

## Onglets

**Parcelle** : Parcelle | Propriétaires | Bâti | Filiation | Mutation | Gestion fiscale | Occupation du sol | Autres.

**Local** : Local | Propriétaires | Nature et occupation | Habitation et pièces | Surfaces | Construction | Fiscalité et mutation | Copropriété | Géocodage et RNB | Autres.

Les onglets sans donnée sont masqués. « Autres » = champs absents du dictionnaire Cerema 2025.

Dictionnaire : https://doc-datafoncier.cerema.fr/doc/ff/


## Version 2.2.1 (test)

- La liste des connexions s'affiche sans ouvrir de connexion ni demander de mot de passe.
- Les identifiants ne sont sollicités par QGIS qu'après sélection explicite d'une connexion.
- Le millésime est désormais saisi manuellement (quatre chiffres) ; la détection automatique est supprimée.
- Messages de diagnostic clarifiés lors de la lecture des schémas et tables.


## Version 2.2.2 (test)

- Ajout d'un indicateur d'attente pendant la lecture des tables du schéma PostgreSQL.
- Détection des tables FF à partir du nom Cerema présent dans le nom complet de la table, y compris avec préfixes/suffixes.
- Seules `pnb10_parcelle` et `pb0010_local` sont obligatoires.
- `proprietaire_droit` est facultative : les fiches Parcelle et Local restent disponibles sans cette table.
- Reconnaissance de la valeur `X` utilisée par le Cerema pour anonymiser les personnes physiques.
- Réorganisation de la barre d'outils : Importer, Parcelles, Local.
- Remplacement des icônes de la barre d'outils par des pictogrammes SVG plus explicites.


### Version 2.2.3
- Affichage synthétique sur trois lignes : Parcelles (geompar), Locaux (geomloc), propriétaires non chargés.
- Chargement limité aux deux couches spatiales geompar et geomloc ; aucune table propriétaire n'est chargée.
- Lecture des tables en arrière-plan avec barre d'attente animée.
- Correction de la validation du millésime et activation du chargement dès qu'au moins une couche cible est trouvée et que le millésime est valide.


### Version 2.2.4
- Affichage du statut d’accessibilité de `proprietaire_droit` (OK ou message d’absence d’accès), sans jamais charger cette table.


## Version 2.4.0 — sorties prédéfinies

Deux sorties distinctes (Parcelle : 11 champs, Local : 13 champs, définies dans `ff_schema.py`
: `EXPORT_PARCELLE`, `EXPORT_LOCAL`), accessibles par les boutons **Export CSV…** et **Fiche PDF…** de la fiche.

- **CSV** : séparateur `;`, UTF-8 avec BOM, une ligne par entité (tous les locaux sous le clic en mode Local), unités dans les en-têtes.
- **PDF** (A4) : titre, carte, champs en deux colonnes, propriétaires numérotés, pied de page. Le PDF s'ouvre automatiquement à la fin de l'export.

Fond de carte du PDF, par ordre de priorité :
1. orthophoto / vue aérienne déjà chargée dans le projet (nom contenant ortho, aérien, imagery, photo, satellite…), opacité abaissée à `0.4` pendant l'export puis restaurée ;
2. couche WMS/WMTS du projet, sinon flux configuré (clé `plugin_ff_info/wms_uri` des QSettings, valeur par défaut : orthophotos IGN) s'il répond ;
3. sinon, vecteurs seuls et filigrane « Pas de fond disponible ».

Cadrage : mode Parcelle = emprise de la parcelle + 20 % de sa largeur / hauteur ; mode Local = cadrage sur la parcelle (sans zoom sur le point), le local étant simplement marqué s'il a une géométrie valide.

SCR : celui du projet ; `EPSG:2193` sert de repli (projet ou couche sans SCR valide) ; reprojection automatique depuis le SCR de chaque couche.

**Propriétaires** : les deux sorties incluent les droits de la table `proprietaire_droit` (colonne « Propriétaires » du CSV, rubrique dédiée du PDF limitée à 8 lignes). Les noms anonymisés par le Cerema (`X`) sont remplacés par « Propriétaire anonymisé ». Si la table n'est pas chargée, une note l'indique.
