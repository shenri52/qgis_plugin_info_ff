# -*- coding: utf-8 -*-
"""Chargement des couches Fichiers fonciers depuis une connexion PostgreSQL QGIS existante."""
import re

from qgis.PyQt.QtCore import Qt, QThread, QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QLineEdit, QMessageBox, QProgressBar, QScrollArea, QVBoxLayout,
)
from qgis.core import (
    QgsDataSourceUri, QgsProject, QgsProviderRegistry, QgsVectorLayer,
)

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
                            try:
                                noms_champs = {f.name().lower() for f in self.connexion.fields(self.schema, table)}
                                for candidat in ("idprocpte", "idproprietaire", "idpk", "fid", "ogc_fid"):
                                    if candidat in noms_champs:
                                        pks = [candidat]
                                        break
                            except Exception:
                                pass
                        couches.append({"schema": self.schema, "table": table, "geom": "",
                                        "pk": pks[0] if pks else "", "year": "", "base": base})
                        continue

                    geom_attendue = TABLES_FF_OBLIGATOIRES[base]["geom"]
                    if geom.lower() != geom_attendue:
                        continue
                    if not pks:
                        try:
                            noms_champs = {f.name().lower() for f in self.connexion.fields(self.schema, table)}
                            for candidat in ("idlocal", "idpar", "fid", "ogc_fid"):
                                if candidat in noms_champs:
                                    pks = [candidat]
                                    break
                        except Exception:
                            pass
                    couches.append({"schema": self.schema, "table": table, "geom": geom,
                                    "pk": pks[0] if pks else "", "year": "", "base": base})
                except Exception:
                    continue
            self.terminee.emit({"couches": couches, "proprietaires_accessibles": proprietaires_accessibles})
        except Exception as exc:
            self.erreur.emit(str(exc))


def _base_table(table_name):
    """Repère le nom Cerema même s'il est précédé/suivi d'un préfixe ou suffixe."""
    name = (table_name or "").lower()
    for base in sorted(TABLES_FF, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(base)}(?![a-z0-9])", name):
            return base
    return None


def _nom_schema(schema):
    if isinstance(schema, str):
        return schema
    for attr in ("name", "schemaName"):
        value = getattr(schema, attr, None)
        if callable(value):
            try:
                return value()
            except Exception:
                pass
        elif value:
            return str(value)
    return str(schema)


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

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Sélectionnez une connexion PostgreSQL déjà enregistrée dans QGIS. "
            "Si elle n'existe pas, créez-la d'abord dans le gestionnaire "
            "des sources de données de QGIS. Ce plugin ne crée ni ne modifie "
            "aucune connexion ou donnée PostgreSQL."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        self.combo_connexion = QComboBox()
        self.combo_connexion.currentIndexChanged.connect(self._charger_schemas)
        form.addRow("Connexion PostgreSQL :", self.combo_connexion)

        self.combo_schema = QComboBox()
        self.combo_schema.currentIndexChanged.connect(self._analyser_tables)
        form.addRow("Schéma :", self.combo_schema)

        self.edit_millesime = QLineEdit()
        self.edit_millesime.setPlaceholderText("Ex. : 2024")
        self.edit_millesime.setMaxLength(4)
        self.edit_millesime.setToolTip(
            "Saisissez le millésime des Fichiers fonciers à charger."
        )
        self.edit_millesime.textChanged.connect(self._actualiser_resume)
        form.addRow("Millésime (obligatoire) :", self.edit_millesime)
        layout.addLayout(form)

        self.lbl_resultat = QLabel("Sélectionnez une connexion.")
        self.lbl_resultat.setWordWrap(True)
        self.lbl_resultat.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_resultat = QScrollArea()
        self.scroll_resultat.setWidgetResizable(True)
        try:
            self.scroll_resultat.setFrameShape(QScrollArea.Shape.NoFrame)
        except AttributeError:
            self.scroll_resultat.setFrameShape(QScrollArea.NoFrame)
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
        self.setFixedHeight(self.sizeHint().height())
        self._lister_connexions()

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

    def _tables_lues(self, resultat):
        self._tables = resultat.get("couches", [])
        self._proprietaires_accessibles = bool(resultat.get("proprietaires_accessibles", False))
        self._fin_attente()
        if not self._tables:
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
        found = {t["base"] for t in self._tables}
        lignes = []
        for base, info in TABLES_FF_OBLIGATOIRES.items():
            statut = "OK" if base in found else "Absent"
            lignes.append(f"{info['label']} ({info['geom']}) : {statut}")
        lignes.append(
            "Propriétaires : OK" if self._proprietaires_accessibles
            else "Propriétaires : Pas d'accès aux informations des propriétaires"
        )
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
                "Aucune couche geompar ou geomloc n'a été trouvée dans le schéma sélectionné."
            )
            return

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
        group = root.findGroup(group_name) or root.addGroup(group_name)
        added, skipped, errors = [], [], []
        existing_sources = {layer.source() for layer in project.mapLayers().values()}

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
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        QApplication.processEvents()

        tables.sort(key=lambda t: (t["base"], t["geom"]))
        for numero, item in enumerate(tables, start=1):
            self.progress.setValue(numero)
            self.lbl_attente.setText(
                f"Ajout des couches dans le projet… ({numero}/{len(tables)})"
            )
            QApplication.processEvents()
            try:
                uri = QgsDataSourceUri(base_uri)
                uri.setDataSource(
                    item["schema"], item["table"], item["geom"], "", item["pk"]
                )
                source = uri.uri(False)
                if source in existing_sources:
                    skipped.append(item)
                    continue
                label = item["table"]
                if item["geom"]:
                    label += "_" + item["geom"]
                else:
                    label += "_table"
                label += "_" + year
                layer = QgsVectorLayer(source, label, "postgres")
                if not layer.isValid():
                    errors.append(
                        f"{label} : couche PostgreSQL invalide "
                        "(géométrie ou clé primaire à vérifier)."
                    )
                    continue
                project.addMapLayer(layer, False)
                group.addLayer(layer)
                existing_sources.add(source)
                added.append(item)
            except Exception as exc:
                errors.append(
                    f"{item['table']} ({item['geom'] or 'sans géométrie'}) : {exc}"
                )

        self._fin_attente()

        summary = []
        if added:
            summary.append(
                f"{len(added)} couche(s) ajoutée(s) dans le groupe « {group_name} »"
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