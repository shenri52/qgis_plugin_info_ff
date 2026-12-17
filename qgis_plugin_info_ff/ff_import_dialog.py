# -*- coding: utf-8 -*-
"""Chargement des couches Fichiers fonciers depuis une connexion PostgreSQL QGIS existante."""
import os
import re
import sqlite3

from qgis.PyQt.QtCore import Qt, QThread, QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar,
    QPushButton, QRadioButton, QScrollArea, QVBoxLayout, QWidget,
)
from qgis.core import (
    Qgis, QgsDataSourceUri, QgsProject, QgsProviderRegistry, QgsVectorLayer,
)

from .ff_utils import journaliser, role_couche

TABLES_FF_OBLIGATOIRES = {
    "pnb10_parcelle": {"label": "Parcelles", "geom": "geompar"},
    "pb0010_local": {"label": "Locaux", "geom": "geomloc"},
}
TABLE_PROPRIETAIRES = "proprietaire_droit"
TABLES_FF = {**TABLES_FF_OBLIGATOIRES, TABLE_PROPRIETAIRES: {"label": "Propriétaires"}}


class _LectureSchemasThread(QThread):
    """Lecture des schémas en arrière-plan après choix de la connexion."""
    terminee = pyqtSignal(list)
    erreur = pyqtSignal(str)

    def __init__(self, connexion):
        super().__init__()
        self.connexion = connexion

    def run(self):
        try:
            schemas = self.connexion.schemas()
            noms = sorted({_nom_schema(s) for s in schemas}, key=str.casefold)
            self.terminee.emit(noms)
        except Exception as exc:
            self.erreur.emit(str(exc))


class _LectureTablesThread(QThread):
    """Lecture des métadonnées en arrière-plan pour garder l'interface animée."""
    terminee = pyqtSignal(object)
    erreur = pyqtSignal(str)

    def __init__(self, connexion, schema):
        super().__init__()
        self.connexion = connexion
        self.schema = schema

    def run(self):
        try:
            couches = []
            proprietaires_accessibles = False
            for prop in self.connexion.tables(self.schema):
                try:
                    table = prop.tableName()
                    base = _base_table(table)
                    if base is None:
                        continue
                    try:
                        geom = prop.geometryColumn() or ""
                    except Exception:
                        geom = ""
                    try:
                        pks = list(prop.primaryKeyColumns() or [])
                    except Exception:
                        pks = []

                    if base == TABLE_PROPRIETAIRES:
                        proprietaires_accessibles = True
                        if not pks:
                            cle = self._champ_cle(
                                table, ("idprocpte", "idproprietaire", "idpk", "fid", "ogc_fid"))
                            pks = [cle] if cle else []
                        couches.append({"schema": self.schema, "table": table, "geom": "",
                                        "pk": pks[0] if pks else "", "year": "", "base": base})
                        continue

                    geom_attendue = TABLES_FF_OBLIGATOIRES[base]["geom"]
                    if geom.lower() != geom_attendue:
                        continue
                    if not pks:
                        cle = self._champ_cle(table, ("idlocal", "idpar", "fid", "ogc_fid"))
                        pks = [cle] if cle else []
                    couches.append({"schema": self.schema, "table": table, "geom": geom,
                                    "pk": pks[0] if pks else "", "year": "", "base": base})
                except Exception as err:
                    journaliser(f"Table ignorée lors de la lecture du schéma : {err}")
                    continue
            self.terminee.emit({"couches": couches, "proprietaires_accessibles": proprietaires_accessibles})
        except Exception as exc:
            self.erreur.emit(str(exc))

    def _champ_cle(self, table, candidats):
        """Premier champ candidat présent dans la table (clé de repli), sinon ''."""
        try:
            noms = {f.name().lower() for f in self.connexion.fields(self.schema, table)}
        except Exception as err:
            journaliser(f"Champs illisibles pour {table} : {err}")
            return ""
        return next((c for c in candidats if c in noms), "")


def _base_table(table_name):
    """Repère le nom Cerema même s'il est précédé/suivi d'un préfixe ou suffixe."""
    name = (table_name or "").lower()
    for base in sorted(TABLES_FF, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(base)}(?![a-z0-9])", name):
            return base
    return None




def _base_table_gpkg(table_name):
    """Reconnaît les noms FF usuels et abrégés, uniquement pour les GeoPackage."""
    base = _base_table(table_name)
    if base:
        return base
    name = (table_name or "").lower()
    motifs = ((TABLE_PROPRIETAIRES, r"(?:proprietaire_droit|proprietaires?|proprio|prop_droit|prop)"),
              ("pnb10_parcelle", r"(?:pnb10_parcelle|parcelle|parc|pnb10|pnb)"),
              ("pb0010_local", r"(?:pb0010_local|local|loc|pb0010|pb)"))
    for role, motif in motifs:
        if re.search(rf"(?<![a-z0-9]){motif}(?![a-z0-9])", name):
            return role
    return None

def _nom_schema(schema):
    if isinstance(schema, str):
        return schema
    for attr in ("name", "schemaName"):
        value = getattr(schema, attr, None)
        if callable(value):
            try:
                return value()
            except Exception as err:
                journaliser(f"Nom de schéma illisible ({attr}) : {err}")
        elif value:
            return str(value)
    return str(schema)


# Rôle (ff_utils.role_couche) -> nom de table Cerema
ROLE_VERS_TABLE = {"parcelle": "pnb10_parcelle", "local": "pb0010_local",
                   "proprio": TABLE_PROPRIETAIRES}


def _cle_source(source):
    """Forme comparable d'une source (chemins Windows / Linux, casse)."""
    return (source or "").replace("\\", "/").lower()


def _sous_couches_gpkg(chemin):
    """Énumère toutes les tables du GeoPackage via gpkg_contents."""
    try:
        with sqlite3.connect(chemin) as db:
            noms = [r[0] for r in db.execute(
                "SELECT table_name FROM gpkg_contents "
                "WHERE data_type IN ('features', 'attributes') ORDER BY table_name")]
        if noms:
            return [_SousCoucheGpkg(chemin, nom) for nom in noms]
    except Exception as err:
        journaliser(f"Lecture gpkg_contents impossible ({chemin}) : {err}")

    # Repli QGIS/OGR pour les fichiers non standards.
    registre = QgsProviderRegistry.instance()
    drapeau = getattr(getattr(Qgis, "SublayerQueryFlag", None), "FastScan", None)
    details = None
    if drapeau is not None:
        try:
            details = registre.querySublayers(chemin, drapeau)
        except Exception:
            details = None
    if details is None:
        details = registre.querySublayers(chemin)
    return [d for d in details if d.providerKey() == "ogr"]


class _SousCoucheGpkg:
    """Descripteur OGR minimal pour une table d'un GeoPackage."""
    def __init__(self, chemin, nom):
        self._chemin = chemin
        self._nom = nom

    def name(self):
        return self._nom

    def uri(self):
        return f"{self._chemin}|layername={self._nom}"

    def providerKey(self):
        return "ogr"


def lire_geopackages(chemins):
    """
    Repère dans un ou plusieurs GeoPackage les couches utiles du plugin.
    1) par le nom de la table (même règle que pour PostgreSQL) ;
    2) à défaut, par les champs de la couche (ff_utils.role_couche).
    Toutes les couches utiles trouvées sont retournées (millésimes ou territoires multiples).
    Format identique à celui de la lecture PostgreSQL.
    """
    couches, proprietaires = [], False
    for chemin in chemins:
        stem = os.path.splitext(os.path.basename(chemin))[0]
        try:
            sous_couches = _sous_couches_gpkg(chemin)
        except Exception as err:
            journaliser(f"GeoPackage illisible ({chemin}) : {err}")
            continue
        inconnues = []
        for d in sous_couches:
            base = _base_table_gpkg(d.name())
            if base is None:
                inconnues.append(d)
                continue
            elt = _element_gpkg(d, base, chemin, stem)
            if elt is not None:
                couches.append(elt)
        # Repli : reconnaissance par les champs pour les tables au nom inattendu
        for d in inconnues:
            try:
                essai = QgsVectorLayer(d.uri(), d.name(), "ogr")
                role = role_couche(essai) if essai.isValid() else None
            except Exception as err:
                journaliser(f"Couche {d.name()} ignorée : {err}")
                continue
            base = ROLE_VERS_TABLE.get(role)
            if base is None:
                continue
            elt = _element_gpkg(d, base, chemin, stem)
            if elt is not None:
                couches.append(elt)
    proprietaires = any(c["base"] == TABLE_PROPRIETAIRES for c in couches)
    return {"couches": couches, "proprietaires_accessibles": proprietaires}


def _element_gpkg(d, base, chemin, stem):
    """Élément de chargement pour une sous-couche GeoPackage (None si inutilisable)."""
    try:
        essai = QgsVectorLayer(d.uri(), d.name(), "ogr")
        if not essai.isValid():
            return None
        if base in TABLES_FF_OBLIGATOIRES and not essai.isSpatial():
            return None            # parcelles et locaux : géométrie indispensable
    except Exception as err:
        journaliser(f"Couche {d.name()} ignorée : {err}")
        return None
    return {"gpkg": True, "fichier": chemin, "stem": stem, "table": d.name(), "uri": d.uri(),
            "geom": "", "schema": "", "pk": "", "year": "", "base": base}


class ImportFFDialog(QDialog):
    """Sélectionne une connexion existante, puis charge les tables trouvées."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Importer les couches des Fichiers fonciers")
        self.setMinimumWidth(560)
        self.setWindowFlag(Qt.WindowType.Window, True)
        self._metadata = QgsProviderRegistry.instance().providerMetadata("postgres")
        self._connections = {}
        self._tables = []
        self._proprietaires_accessibles = False
        self._schemas_thread = None
        self._lecture_thread = None
        self._fichiers = []

        layout = QVBoxLayout(self)

        # Source des données : PostgreSQL ou GeoPackage
        ligne_source = QHBoxLayout()
        ligne_source.addWidget(QLabel("Source des données :"))
        self.radio_pg = QRadioButton("PostgreSQL")
        self.radio_gpkg = QRadioButton("GeoPackage")
        self.radio_pg.setChecked(True)
        self.groupe_source = QButtonGroup(self)
        self.groupe_source.addButton(self.radio_pg)
        self.groupe_source.addButton(self.radio_gpkg)
        ligne_source.addWidget(self.radio_pg)
        ligne_source.addWidget(self.radio_gpkg)
        ligne_source.addStretch()
        layout.addLayout(ligne_source)

        self.intro = QLabel()
        self.intro.setWordWrap(True)
        layout.addWidget(self.intro)

        # Zone PostgreSQL
        self.zone_pg = QWidget()
        form = QFormLayout(self.zone_pg)
        form.setContentsMargins(0, 0, 0, 0)
        self.combo_connexion = QComboBox()
        self.combo_connexion.currentIndexChanged.connect(self._charger_schemas)
        form.addRow("Connexion PostgreSQL :", self.combo_connexion)

        self.combo_schema = QComboBox()
        self.combo_schema.currentIndexChanged.connect(self._analyser_tables)
        form.addRow("Schéma :", self.combo_schema)
        layout.addWidget(self.zone_pg)

        # Zone GeoPackage
        self.zone_gpkg = QWidget()
        ligne_gpkg = QHBoxLayout(self.zone_gpkg)
        ligne_gpkg.setContentsMargins(0, 0, 0, 0)
        ligne_gpkg.addWidget(QLabel("Fichier(s) GeoPackage :"))
        self.edit_gpkg = QLineEdit()
        self.edit_gpkg.setReadOnly(True)
        self.edit_gpkg.setPlaceholderText("Choisissez un ou plusieurs fichiers .gpkg")
        ligne_gpkg.addWidget(self.edit_gpkg, 1)
        self.btn_gpkg = QPushButton("Parcourir…")
        self.btn_gpkg.clicked.connect(self._parcourir_gpkg)
        ligne_gpkg.addWidget(self.btn_gpkg)
        layout.addWidget(self.zone_gpkg)
        self.zone_gpkg.hide()

        form = QFormLayout()
        self.edit_millesime = QLineEdit()
        self.edit_millesime.setPlaceholderText("Ex. : 2024")
        self.edit_millesime.setMaxLength(4)
        self.edit_millesime.setToolTip(
            "Saisissez le millésime des Fichiers fonciers à charger."
        )
        self.edit_millesime.textChanged.connect(self._actualiser_resume)
        form.addRow("Millésime (obligatoire) :", self.edit_millesime)
        self.edit_departement = QLineEdit()
        self.edit_departement.setPlaceholderText("Ex. : 75, 2A, 971 (facultatif)")
        self.edit_departement.setMaxLength(3)
        self.edit_departement.setToolTip(
            "Code du département pour classer les couches dans un sous-groupe. "
            "Laissez vide pour les classer directement dans le groupe du millésime."
        )
        form.addRow("Département (facultatif) :", self.edit_departement)
        layout.addLayout(form)

        self.lbl_resultat = QLabel("Sélectionnez une connexion.")
        self.lbl_resultat.setWordWrap(True)
        self.lbl_resultat.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_resultat = QScrollArea()
        self.scroll_resultat.setWidgetResizable(True)
        self.scroll_resultat.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_resultat.setWidget(self.lbl_resultat)
        self.scroll_resultat.setMinimumHeight(110)
        layout.addWidget(self.scroll_resultat, 1)

        self.lbl_attente = QLabel("Connexion et lecture en cours…")
        self.lbl_attente.hide()
        layout.addWidget(self.lbl_attente)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet("QProgressBar { min-height: 9px; } QProgressBar::chunk { width: 28px; }")
        self.progress.hide()
        layout.addWidget(self.progress)
        self._animation = 0
        self._timer_animation = QTimer(self)
        self._timer_animation.setInterval(90)
        self._timer_animation.timeout.connect(self._animer_attente)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Charger dans QGIS")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annuler")
        self.buttons.accepted.connect(self._valider)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.setSizeGripEnabled(False)
        self.setFixedWidth(600)
        self.radio_pg.toggled.connect(self._changer_source)
        self._lister_connexions()
        self._maj_intro()
        self.setFixedHeight(self.sizeHint().height())

    # -- source PostgreSQL / GeoPackage -----------------------------------------
    def _mode_gpkg(self):
        return self.radio_gpkg.isChecked()

    def _maj_intro(self):
        if self._mode_gpkg():
            self.intro.setText(
                "Sélectionnez un ou plusieurs fichiers GeoPackage des Fichiers fonciers. "
                "Toutes les couches utiles qu'ils contiennent (parcelles, locaux, "
                "propriétaires) sont repérées et chargées. Les fichiers ne sont pas modifiés."
            )
        else:
            self.intro.setText(
                "Sélectionnez une connexion PostgreSQL déjà enregistrée dans QGIS. "
                "Si elle n'existe pas, créez-la d'abord dans le gestionnaire "
                "des sources de données de QGIS. Ce plugin ne crée ni ne modifie "
                "aucune connexion ou donnée PostgreSQL."
            )

    def _changer_source(self, *_):
        self._tables = []
        self._proprietaires_accessibles = False
        self.edit_millesime.clear()
        gpkg = self._mode_gpkg()
        self.zone_pg.setVisible(not gpkg)
        self.zone_gpkg.setVisible(gpkg)
        self._maj_intro()
        if gpkg:
            self.lbl_resultat.setText("Choisissez un ou plusieurs fichiers GeoPackage.")
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        else:
            self._charger_schemas()
        self.setFixedHeight(self.sizeHint().height())

    def _parcourir_gpkg(self):
        chemins, _ = QFileDialog.getOpenFileNames(
            self, "Choisir des fichiers GeoPackage", "", "GeoPackage (*.gpkg)")
        if not chemins:
            return
        self._fichiers = list(chemins)
        self.edit_gpkg.setText("; ".join(os.path.basename(c) for c in chemins))
        self.edit_gpkg.setToolTip("\n".join(chemins))
        self.edit_millesime.clear()
        self.lbl_resultat.setText("Lecture des GeoPackage…")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            resultat = lire_geopackages(self._fichiers)
        except Exception as err:
            QApplication.restoreOverrideCursor()
            self._tables = []
            self._proprietaires_accessibles = False
            self.lbl_resultat.setText(f"Impossible de lire ce GeoPackage. Détail : {err}")
            self._actualiser_resume()
            return
        QApplication.restoreOverrideCursor()
        self._tables_lues(resultat)

    def _demarrer_attente(self, message):
        self.lbl_attente.setText(message)
        self.lbl_attente.show()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.show()
        self._animation = 0
        self.progress.setValue(0)
        self._timer_animation.start()
        self.combo_connexion.setEnabled(False)
        self.combo_schema.setEnabled(False)
        self.edit_millesime.setEnabled(False)
        self.radio_pg.setEnabled(False)
        self.radio_gpkg.setEnabled(False)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)

    def _lister_connexions(self):
        self.combo_connexion.clear()
        self._connections = {}
        if self._metadata is None:
            self.lbl_resultat.setText("Le fournisseur PostgreSQL de QGIS n'est pas disponible.")
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            return
        try:
            self._connections = dict(self._metadata.connections(False))
        except Exception as exc:
            self.lbl_resultat.setText(f"Impossible de lire les connexions PostgreSQL de QGIS : {exc}")
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            return
        self.combo_connexion.addItem("— Sélectionner une connexion —", None)
        for name in sorted(self._connections, key=str.casefold):
            self.combo_connexion.addItem(name, name)
        self.combo_connexion.setCurrentIndex(0)
        if not self._connections:
            self.lbl_resultat.setText(
                "Aucune connexion PostgreSQL enregistrée dans QGIS. "
                "Créez d'abord la connexion dans le gestionnaire des sources "
                "de données de QGIS, puis relancez cet outil."
            )
        else:
            self.lbl_resultat.setText(
                "Choisissez une connexion PostgreSQL. "
                "Aucune demande de mot de passe ne sera faite avant ce choix."
            )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)

    def _connexion(self):
        name = self.combo_connexion.currentData()
        return self._connections.get(name)

    def _charger_schemas(self, *_):
        self.combo_schema.blockSignals(True)
        self.combo_schema.clear()
        self.combo_schema.blockSignals(False)
        self._tables = []
        self._proprietaires_accessibles = False
        self.edit_millesime.clear()

        conn = self._connexion()
        if conn is None:
            self.lbl_resultat.setText("Choisissez une connexion PostgreSQL.")
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            return

        self.lbl_resultat.setText(
            "Connexion sélectionnée : lecture des schémas PostgreSQL… "
            "Si nécessaire, QGIS peut maintenant demander le mot de passe."
        )
        self._demarrer_attente("Connexion à la base PostgreSQL et lecture des schémas…")
        self._schemas_thread = _LectureSchemasThread(conn)
        self._schemas_thread.terminee.connect(self._schemas_lus)
        self._schemas_thread.erreur.connect(self._erreur_lecture_schemas)
        self._schemas_thread.start()

    def _schemas_lus(self, noms):
        self._fin_attente()
        self.combo_schema.blockSignals(True)
        self.combo_schema.clear()
        self.combo_schema.addItem("— Sélectionner un schéma —", None)
        for name in noms:
            self.combo_schema.addItem(name, name)
        self.combo_schema.blockSignals(False)

        if not noms:
            self.lbl_resultat.setText(
                "Aucun schéma accessible avec cette connexion. "
                "Vérifiez les droits de lecture."
            )
        else:
            self.lbl_resultat.setText(
                "Connexion OK. Sélectionnez le schéma contenant les Fichiers fonciers."
            )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)

    def _erreur_lecture_schemas(self, erreur):
        self._fin_attente()
        self.lbl_resultat.setText(
            "Impossible de lire les schémas de cette connexion. "
            f"Vérifiez les identifiants et les droits de lecture. Détail : {erreur}"
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)

    def _animer_attente(self):
        self._animation = (self._animation + 7) % 100
        self.progress.setValue(self._animation)

    def _analyser_tables(self, *_):
        self._tables = []
        self._proprietaires_accessibles = False
        self.edit_millesime.clear()
        conn = self._connexion()
        schema = self.combo_schema.currentData()
        if conn is None or not schema:
            self.lbl_resultat.setText("Sélectionnez un schéma.")
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            return

        self.lbl_resultat.setText(f"Lecture des tables du schéma « {schema} »…")
        self._demarrer_attente(f"Analyse des tables du schéma « {schema} »…")
        self._lecture_thread = _LectureTablesThread(conn, schema)
        self._lecture_thread.terminee.connect(self._tables_lues)
        self._lecture_thread.erreur.connect(self._erreur_lecture_tables)
        self._lecture_thread.start()

    def _fin_attente(self):
        self._timer_animation.stop()
        self.progress.hide()
        self.lbl_attente.hide()
        self.combo_connexion.setEnabled(True)
        self.combo_schema.setEnabled(True)
        self.edit_millesime.setEnabled(True)
        self.radio_pg.setEnabled(True)
        self.radio_gpkg.setEnabled(True)
        self.btn_gpkg.setEnabled(True)

    def _tables_lues(self, resultat):
        self._tables = resultat.get("couches", [])
        self._proprietaires_accessibles = bool(resultat.get("proprietaires_accessibles", False))
        self._fin_attente()
        if not self._tables and self._mode_gpkg():
            self.lbl_resultat.setText(
                "Aucune couche reconnue dans ce GeoPackage : vérifiez la présence des tables "
                "pnb10_parcelle et pb0010_local (avec géométrie)."
            )
        elif not self._tables:
            self.lbl_resultat.setText(
                "Aucune couche spatiale reconnue : vérifiez la présence de pnb10_parcelle.geompar "
                "et pb0010_local.geomloc dans ce schéma."
            )
        else:
            self.lbl_resultat.setText("Tables spatiales repérées. Saisissez le millésime.")
        self._actualiser_resume()

    def _erreur_lecture_tables(self, erreur):
        self._fin_attente()
        self._tables = []
        self._proprietaires_accessibles = False
        self.lbl_resultat.setText(
            "Impossible de lire les tables de ce schéma. Vérifiez les droits PostgreSQL. "
            f"Détail : {erreur}"
        )
        self._actualiser_resume()

    def _tables_pour_millesime(self):
        return list(self._tables) if self.edit_millesime.text().strip() else []

    def _actualiser_resume(self, *_):
        year = self.edit_millesime.text().strip()
        nombre = {}
        for t in self._tables:
            nombre[t["base"]] = nombre.get(t["base"], 0) + 1
        lignes = []
        for base, info in TABLES_FF_OBLIGATOIRES.items():
            n = nombre.get(base, 0)
            statut = "Absent" if n == 0 else ("OK" if n == 1 else f"OK ({n} couches)")
            detail = "" if self._mode_gpkg() else f" ({info['geom']})"
            lignes.append(f"{info['label']}{detail} : {statut}")
        n_pro = nombre.get(TABLE_PROPRIETAIRES, 0)
        if self._proprietaires_accessibles:
            lignes.append("Propriétaires : OK" if n_pro <= 1 else f"Propriétaires : OK ({n_pro} couches)")
        else:
            lignes.append("Propriétaires : Pas d'accès aux informations des propriétaires")
        msg = "\n".join(lignes)
        if not year:
            msg += "\n\nSaisissez le millésime pour activer le chargement."
        elif not re.fullmatch(r"20\d{2}", year):
            msg += "\n\nLe millésime doit être saisi sur quatre chiffres (ex. : 2024)."
        self.lbl_resultat.setText(msg)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            bool(self._tables) and bool(re.fullmatch(r"20\d{2}", year))
        )

    def _valider(self):
        year = self.edit_millesime.text().strip()
        tables = self._tables_pour_millesime()
        if not re.fullmatch(r"20\d{2}", year):
            QMessageBox.warning(
                self, "Millésime incorrect",
                "Saisissez un millésime sur quatre chiffres (ex. : 2024)."
            )
            return

        if not tables:
            QMessageBox.warning(
                self, "Aucune couche spatiale",
                "Aucune couche exploitable n'a été trouvée dans la source sélectionnée."
            )
            return

        base_uri = None
        if not self._mode_gpkg():
            conn = self._connexion()
            try:
                base_uri = conn.uri()
                if not base_uri:
                    raise RuntimeError("La connexion sélectionnée ne fournit pas d'URI valide.")
            except Exception as exc:
                QMessageBox.critical(self, "Connexion PostgreSQL", str(exc))
                return

        project = QgsProject.instance()
        root = project.layerTreeRoot()
        group_name = year
        year_group = root.findGroup(group_name) or root.addGroup(group_name)
        departement = self.edit_departement.text().strip().upper()
        # Le département est facultatif : sans code, les couches restent directement
        # dans le groupe du millésime ; sinon, elles sont rangées dans son sous-groupe.
        group = (year_group.findGroup(departement) or year_group.addGroup(departement)
                 if departement else year_group)
        destination_name = f"{group_name}/{departement}" if departement else group_name
        added, skipped, errors = [], [], []
        existing_sources = {_cle_source(layer.source()) for layer in project.mapLayers().values()}
        plusieurs_fichiers = len({t.get("fichier") for t in tables if t.get("gpkg")}) > 1

        self.lbl_attente.setText("Ajout des couches dans le projet…")
        self.lbl_attente.show()
        self.progress.setRange(0, max(len(tables), 1))
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%p %")
        self.progress.show()
        self._timer_animation.stop()
        self.combo_connexion.setEnabled(False)
        self.combo_schema.setEnabled(False)
        self.edit_millesime.setEnabled(False)
        self.radio_pg.setEnabled(False)
        self.radio_gpkg.setEnabled(False)
        self.btn_gpkg.setEnabled(False)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        QApplication.processEvents()

        tables.sort(key=lambda t: (t["base"], t["geom"], t["table"]))
        for numero, item in enumerate(tables, start=1):
            self.progress.setValue(numero)
            self.lbl_attente.setText(
                f"Ajout des couches dans le projet… ({numero}/{len(tables)})"
            )
            QApplication.processEvents()
            try:
                if item.get("gpkg"):
                    source = item["uri"]
                    label = item["table"] + "_" + year
                    if plusieurs_fichiers:
                        label += "_" + item["stem"]
                    fournisseur = "ogr"
                else:
                    uri = QgsDataSourceUri(base_uri)
                    uri.setDataSource(
                        item["schema"], item["table"], item["geom"], "", item["pk"]
                    )
                    source = uri.uri(False)
                    label = item["table"]
                    if item["geom"]:
                        label += "_" + item["geom"]
                    else:
                        label += "_table"
                    label += "_" + year
                    fournisseur = "postgres"
                if _cle_source(source) in existing_sources:
                    skipped.append(item)
                    continue
                layer = QgsVectorLayer(source, label, fournisseur)
                if not layer.isValid():
                    errors.append(
                        f"{label} : couche {'GeoPackage' if fournisseur == 'ogr' else 'PostgreSQL'} "
                        "invalide (géométrie ou clé primaire à vérifier)."
                    )
                    continue
                project.addMapLayer(layer, False)
                group.addLayer(layer)
                existing_sources.add(_cle_source(source))
                added.append(item)
            except Exception as exc:
                errors.append(
                    f"{item['table']} ({item['geom'] or 'sans géométrie'}) : {exc}"
                )

        self._fin_attente()

        summary = []
        if added:
            summary.append(
                f"{len(added)} couche(s) ajoutée(s) dans le groupe « {destination_name} »"
            )
        if skipped:
            summary.append(
                f"{len(skipped)} couche(s) déjà présentes, non dupliquées"
            )
        if errors:
            summary.append("Échecs :\n" + "\n".join(errors))
        if not summary:
            summary.append("Aucune couche n'a été ajoutée.")
        QMessageBox.information(
            self, "Chargement des Fichiers fonciers", "\n\n".join(summary)
        )
        self.accept()