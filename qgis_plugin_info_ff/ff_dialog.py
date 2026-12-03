# -*- coding: utf-8 -*-
"""Fenêtre de fiche foncière (compatible Qt5 / Qt6 via qgis.PyQt)."""
import html

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QUrl, Qt
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFileDialog,
    QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)

from . import ff_schema as S
from .ff_utils import (
    evaluer_ligne, filtrer_sections, formater_nombre, lignes_hors_schema,
    masquer_vides_defaut, noms_champs_defaut,
)

MSG_ANONYME = "Pour afficher ces données, vous devez disposer des données non anonymisées."
DECALAGE_DETAIL_PX = 22      # retrait des libellés « … » (détail du champ précédent)
LARGEUR_MAX_FICHE = 960      # px : la fiche ne peut pas être étirée au-delà

# Documentation du Cerema (données, pas aide du plugin)
DOC_PRESENTATION = ("Présentation des Fichiers fonciers",
                    "https://datafoncier.cerema.fr/fichiers-fonciers")
DOC_PAR_MODE = {
    "parcelle": ("Documentation de la table parcelle (pnb10_parcelle)",
                 "https://doc-datafoncier.cerema.fr/doc/ff/pnb10_parcelle"),
    "local": ("Documentation de la table local (pb0010_local)",
              "https://doc-datafoncier.cerema.fr/doc/ff/pb0010_local"),
}
DOC_PROPRIO = ("Documentation de la table propriétaires (proprietaire_droit)",
               "https://doc-datafoncier.cerema.fr/doc/ff/proprietaire_droit")


class Options:
    """Options d'affichage lues dans les Réglages (onglet Général) à l'ouverture de la fiche."""

    def __init__(self):
        self.masquer_vides = masquer_vides_defaut()
        self.noms_champs = noms_champs_defaut()


def _titre(texte):
    """Texte d'onglet : '&' doublé pour ne pas être pris pour un raccourci clavier."""
    return texte.replace("&", "&&")


# ------------------------------------------------------------------------------
# Briques d'affichage
# ------------------------------------------------------------------------------
def _scroll(widget):
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setWidget(widget)
    return sa


def _message(texte):
    w = QWidget()
    lay = QVBoxLayout(w)
    lbl = QLabel(texte)
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.TextFormat.RichText)
    lay.addWidget(lbl)
    lay.addStretch()
    return w


def _cadre_mise_en_avant():
    cadre = QFrame()
    cadre.setFrameShape(QFrame.Shape.StyledPanel)
    cadre.setStyleSheet(
        "QFrame {"
        "  background-color: palette(alternate-base);"
        "  border: 1px solid palette(mid);"
        "  border-radius: 5px;"
        "  padding: 6px;"
        "}"
    )
    return cadre


def construire_page(enreg, sections, opts, note=None, forcer=False, scope=None):
    """
    Page défilante : sections (titre, lignes) évaluées sur `enreg`.
    Retourne None si rien à afficher (sauf forcer=True ou note).
    `scope` ('parcelle', 'local', 'proprio') : applique les champs décochés dans les réglages.
    """
    if scope:
        sections = filtrer_sections(scope, sections)
    nb_anon = 0
    blocs = []
    for titre, lignes in sections:
        rows = []
        for lg in lignes:
            statut, texte = evaluer_ligne(enreg, lg, opts.masquer_vides)
            if statut == "anon":
                nb_anon += 1
            elif statut == "ok":
                rows.append((lg, texte))
        if rows:
            blocs.append((titre, rows))
    if not blocs and not nb_anon and not note and not forcer:
        return None

    contenu = QWidget()
    lay = QVBoxLayout(contenu)
    lay.setSpacing(8)
    if note:
        n = QLabel(f"<i>{note}</i>")
        n.setWordWrap(True)
        n.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(n)
    if nb_anon:
        n = QLabel(f"<i>{MSG_ANONYME}</i>")
        n.setWordWrap(True)
        n.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(n)
    if not blocs and not note and not nb_anon:
        lay.addWidget(QLabel("<i>Aucune donnée renseignée dans cet onglet.</i>"))

    for titre, rows in blocs:
        entete = QLabel(f"<b>{html.escape(titre)}</b>")
        entete.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(entete)
        trait = QFrame()
        trait.setFrameShape(QFrame.Shape.HLine)
        trait.setFrameShadow(QFrame.Shadow.Sunken)
        lay.addWidget(trait)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(3)
        for lg, texte in rows:
            etiquette = f"{html.escape(lg['label'])} :"
            if opts.noms_champs:
                etiquette += (" <span style='color:gray'>(" +
                              html.escape(", ".join(lg["champs"])) + ")</span>")
            lbl = QLabel(etiquette)
            lbl.setTextFormat(Qt.TextFormat.RichText)
            lbl.setWordWrap(False)
            if lg["label"].lstrip().startswith("…"):
                # détail du champ précédent : libellé décalé vers la droite
                lbl.setContentsMargins(DECALAGE_DETAIL_PX, 0, 0, 0)
            lbl.setToolTip("Champ(s) : " + ", ".join(lg["champs"]))
            val = QLabel(texte)
            val.setTextFormat(Qt.TextFormat.RichText)
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(lbl, val)
        lay.addLayout(form)

    lay.addStretch()
    return _scroll(contenu)


def _tableau(enregs, colonnes):
    """Tableau en lecture seule ; les colonnes entièrement vides sont masquées."""
    cols = []
    for titre, champs, sens, unite in colonnes:
        vals = [e.premier(champs, ignorer_anonyme=sens) for e in enregs]
        if any(v is not None for v in vals):
            cols.append((titre, vals, unite))
    t = QTableWidget(len(enregs), len(cols))
    t.setHorizontalHeaderLabels([c[0] for c in cols])
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.verticalHeader().setVisible(False)
    for j, (_titre, vals, unite) in enumerate(cols):
        for i, v in enumerate(vals):
            txt = "" if v is None else ((formater_nombre(v) + unite) if unite else v)
            t.setItem(i, j, QTableWidgetItem(txt))
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class PanneauDroits(QWidget):
    """
    Propriétaires : deux onglets principaux, « Synthèse » (résumé + liste des droits)
    et « Détail » (sélecteur mis en avant + navigation + rubriques détaillées).
    """

    def __init__(self, enregs, fn_libelle, colonnes, fn_details, page_resume,
                 choix=0, sous=0, parent=None):
        super().__init__(parent)
        self.enregs = enregs
        self.fn_details = fn_details
        nb = len(enregs)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)

        # --- Onglet 1 : Synthèse ---
        synth = QWidget()
        sl = QVBoxLayout(synth)
        if page_resume is not None:
            sl.addWidget(page_resume, 3)
        sl.addWidget(QLabel(
            "<b>Droits de propriété</b> <span style='color:gray'>"
            "(double-clic sur une ligne pour ouvrir le détail)</span>"))
        self.table = _tableau(enregs, colonnes)
        self.table.cellDoubleClicked.connect(self._ouvrir_ligne)
        sl.addWidget(self.table, 2)
        self.tabs.addTab(synth, "Synthèse")

        # --- Onglet 2 : Détail ---
        page_details = QWidget()
        dl = QVBoxLayout(page_details)
        dl.setContentsMargins(6, 6, 6, 6)
        dl.setSpacing(6)

        self.zone_choix = _cadre_mise_en_avant()
        cadre_lay = QVBoxLayout(self.zone_choix)
        cadre_lay.setContentsMargins(8, 6, 8, 6)
        cadre_lay.setSpacing(4)

        entete_choix = QHBoxLayout()
        lbl_titre = QLabel("<b>Droit / propriétaire sélectionné :</b>")
        lbl_titre.setTextFormat(Qt.TextFormat.RichText)
        entete_choix.addWidget(lbl_titre)

        self.lbl_position = QLabel()
        self.lbl_position.setStyleSheet("color: gray; font-weight: bold;")
        entete_choix.addWidget(self.lbl_position)
        entete_choix.addStretch()
        cadre_lay.addLayout(entete_choix)

        ligne_combo = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.combo.setMinimumHeight(26)
        for i, e in enumerate(enregs):
            self.combo.addItem(fn_libelle(e, i))
        ligne_combo.addWidget(self.combo, 1)

        self.btn_prec = QPushButton("◀ Précédent")
        self.btn_prec.setToolTip("Afficher le droit précédent")
        self.btn_prec.clicked.connect(
            lambda: self.combo.setCurrentIndex(max(0, self.combo.currentIndex() - 1))
        )

        self.btn_suiv = QPushButton("Suivant ▶")
        self.btn_suiv.setToolTip("Afficher le droit suivant")
        self.btn_suiv.clicked.connect(
            lambda: self.combo.setCurrentIndex(min(nb - 1, self.combo.currentIndex() + 1))
        )

        if nb > 1:
            ligne_combo.addWidget(self.btn_prec)
            ligne_combo.addWidget(self.btn_suiv)
        else:
            self.btn_prec.hide()
            self.btn_suiv.hide()

        cadre_lay.addLayout(ligne_combo)

        if nb > 1:
            lbl_aide = QLabel(
                "<i>Changez de droit ou utilisez Précédent / Suivant pour mettre à jour "
                "les informations détaillées ci-dessous.</i>"
            )
            lbl_aide.setTextFormat(Qt.TextFormat.RichText)
            lbl_aide.setWordWrap(True)
            lbl_aide.setStyleSheet("color: gray;")
            cadre_lay.addWidget(lbl_aide)

        dl.addWidget(self.zone_choix)

        self.tabs_detail = QTabWidget()
        dl.addWidget(self.tabs_detail, 1)
        self.tabs.addTab(page_details, "Détail")

        self.combo.setCurrentIndex(min(max(choix, 0), nb - 1))
        self._maj_navigation()
        self._remplir_details()
        self.tabs.setCurrentIndex(min(max(sous, 0), self.tabs.count() - 1))

        self.combo.currentIndexChanged.connect(self._changer_choix)

    def choix(self):
        return self.combo.currentIndex()

    def sous(self):
        return self.tabs.currentIndex()

    def _maj_navigation(self):
        idx = self.combo.currentIndex()
        nb = len(self.enregs)
        self.lbl_position.setText(f"Droit {idx + 1} sur {nb}")
        self.btn_prec.setEnabled(idx > 0)
        self.btn_suiv.setEnabled(idx < nb - 1)

    def _remplir_details(self):
        i = self.combo.currentIndex()
        while self.tabs_detail.count():
            w = self.tabs_detail.widget(0)
            self.tabs_detail.removeTab(0)
            w.deleteLater()
        if i >= 0:
            for titre, widget in self.fn_details(self.enregs[i]):
                self.tabs_detail.addTab(widget, _titre(titre))

    def _changer_choix(self, _index):
        self._maj_navigation()
        rubrique = self.tabs_detail.currentIndex()
        self._remplir_details()
        self.tabs_detail.setCurrentIndex(min(max(rubrique, 0), self.tabs_detail.count() - 1))

    def _ouvrir_ligne(self, ligne, _colonne):
        self.combo.setCurrentIndex(ligne)
        self.tabs.setCurrentIndex(1)


# ------------------------------------------------------------------------------
# Fenêtre principale
# ------------------------------------------------------------------------------
class FicheFFDialog(QDialog):
    def __init__(self, parent, ctx):
        super().__init__(parent)
        self.ctx = ctx
        self.opts = Options()
        self.panneau_pro = None
        self._bases = []
        self.vue = None
        self.resize(820, 680)
        self.setMaximumWidth(LARGEUR_MAX_FICHE)

        lay = QVBoxLayout(self)

        # En-tête : parcelle et commune uniquement (sans contenance) ; titre sans n° de parcelle
        self.entete = QLabel()
        self.entete.setTextFormat(Qt.TextFormat.RichText)
        self.entete.setWordWrap(True)
        lay.addWidget(self.entete)

        # Sélecteur de local mis en avant sous l'en-tête quand plusieurs locaux sont trouvés
        nb_loc = len(ctx.entites)
        self.zone_entites = _cadre_mise_en_avant()
        ent_lay = QVBoxLayout(self.zone_entites)
        ent_lay.setContentsMargins(8, 6, 8, 6)
        ent_lay.setSpacing(4)

        ent_haut = QHBoxLayout()
        lbl_ent = QLabel("<b>Local sélectionné :</b>")
        lbl_ent.setTextFormat(Qt.TextFormat.RichText)
        ent_haut.addWidget(lbl_ent)

        self.lbl_pos_local = QLabel()
        self.lbl_pos_local.setStyleSheet("color: gray; font-weight: bold;")
        ent_haut.addWidget(self.lbl_pos_local)
        ent_haut.addStretch()
        ent_lay.addLayout(ent_haut)

        ent_ligne = QHBoxLayout()
        self.combo_entite = QComboBox()
        self.combo_entite.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.combo_entite.setMinimumHeight(26)
        for i, e in enumerate(ctx.entites):
            self.combo_entite.addItem(self._libelle_local(e, i))
        self.combo_entite.currentIndexChanged.connect(self._changer_entite)
        ent_ligne.addWidget(self.combo_entite, 1)

        self.btn_loc_prec = QPushButton("◀ Précédent")
        self.btn_loc_prec.setToolTip("Afficher le local précédent")
        self.btn_loc_prec.clicked.connect(
            lambda: self.combo_entite.setCurrentIndex(max(0, self.combo_entite.currentIndex() - 1))
        )

        self.btn_loc_suiv = QPushButton("Suivant ▶")
        self.btn_loc_suiv.setToolTip("Afficher le local suivant")
        self.btn_loc_suiv.clicked.connect(
            lambda: self.combo_entite.setCurrentIndex(min(nb_loc - 1, self.combo_entite.currentIndex() + 1))
        )

        ent_ligne.addWidget(self.btn_loc_prec)
        ent_ligne.addWidget(self.btn_loc_suiv)
        ent_lay.addLayout(ent_ligne)

        lbl_aide_loc = QLabel(
            "<i>Changez de local ou utilisez Précédent / Suivant pour mettre à jour "
            "les informations affichées ci-dessous.</i>"
        )
        lbl_aide_loc.setTextFormat(Qt.TextFormat.RichText)
        lbl_aide_loc.setWordWrap(True)
        lbl_aide_loc.setStyleSheet("color: gray;")
        ent_lay.addWidget(lbl_aide_loc)

        self.zone_entites.setVisible(ctx.mode == "local" and nb_loc > 1)
        lay.addWidget(self.zone_entites)

        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)

        bas = QHBoxLayout()
        courts = {"parcelle": "Doc parcelle", "local": "Doc local"}
        boutons_doc = [
            ("Doc générale", DOC_PRESENTATION),
            (courts[ctx.mode], DOC_PAR_MODE[ctx.mode]),
            ("Doc propriétaires", DOC_PROPRIO),
        ]
        for texte, (libelle, url) in boutons_doc:
            btn_doc = QPushButton(texte)
            btn_doc.setToolTip(f"{libelle} (navigateur)")
            btn_doc.clicked.connect(lambda _checked=False, u=url: self._ouvrir_url(u))
            bas.addWidget(btn_doc)
        btn_aerien = QPushButton("Vue aérienne")
        btn_aerien.setToolTip("Orthophoto centrée sur la parcelle, dans QGIS "
                              "(flux réglable dans Réglages > Export)")
        btn_aerien.clicked.connect(self._vue_aerienne)
        bas.addWidget(btn_aerien)
        bas.addStretch()
        btn_csv = QPushButton("Export CSV…")
        btn_csv.setToolTip("Sortie prédéfinie légère (~15 champs) au format CSV")
        btn_csv.clicked.connect(self._export_csv)
        btn_pdf = QPushButton("Fiche PDF…")
        btn_pdf.setToolTip("Sortie prédéfinie (~15 champs) avec carte, au format PDF")
        btn_pdf.clicked.connect(self._export_pdf)
        bas.addWidget(btn_csv)
        bas.addWidget(btn_pdf)
        btn = QPushButton("Fermer")
        btn.clicked.connect(self.close)
        bas.addWidget(btn)
        lay.addLayout(bas)

        self._maj_navigation_local()
        self._construire(None, (0, 0))

    # -- documentation, vue aérienne -----------------------------------------
    @staticmethod
    def _ouvrir_url(url):
        QDesktopServices.openUrl(QUrl(url))

    def _vue_aerienne(self):
        from .ff_vue import VueAerienneDialog
        if self.vue is not None and not sip.isdeleted(self.vue):
            self.vue.close()
        self.vue = None
        try:
            self.vue = VueAerienneDialog(self, self.ctx)
        except ValueError as err:
            QMessageBox.information(self, "Vue aérienne", str(err))
            return
        self.vue.show()
        self.vue.raise_()

    # -- sorties prédéfinies --------------------------------------------------
    def _choisir_fichier(self, titre, filtre, extension):
        from .ff_export import nom_fichier_defaut
        chemin, _ = QFileDialog.getSaveFileName(
            self, titre, nom_fichier_defaut(self.ctx, extension), filtre)
        if chemin and not chemin.lower().endswith(extension):
            chemin += extension
        return chemin

    def _export_csv(self):
        from .ff_export import exporter_csv
        chemin = self._choisir_fichier("Exporter en CSV", "CSV (*.csv)", ".csv")
        if not chemin:
            return
        try:
            n = exporter_csv(self.ctx, chemin)
        except Exception as err:
            QMessageBox.critical(self, "Export CSV", f"Échec de l'export : {err}")
            return
        QMessageBox.information(self, "Export CSV", f"{n} ligne(s) exportée(s) :\n{chemin}")

    def _export_pdf(self):
        from .ff_export import fiche_pdf
        chemin = self._choisir_fichier("Fiche PDF", "PDF (*.pdf)", ".pdf")
        if not chemin:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            avert = fiche_pdf(self.ctx, chemin)
        except Exception as err:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Fiche PDF", f"Échec de l'export : {err}")
            return
        QApplication.restoreOverrideCursor()
        QDesktopServices.openUrl(QUrl.fromLocalFile(chemin))   # ouverture automatique
        if avert:
            QMessageBox.information(
                self, "Fiche PDF",
                f"Fiche enregistrée :\n{chemin}\n\n" + "\n".join(f"• {a}" for a in avert))

    # -- titres & navigation local ------------------------------------------
    def _maj_navigation_local(self):
        nb_loc = len(self.ctx.entites)
        idx = self.ctx.index
        self.lbl_pos_local.setText(f"Local {idx + 1} sur {nb_loc}")
        self.btn_loc_prec.setEnabled(idx > 0)
        self.btn_loc_suiv.setEnabled(idx < nb_loc - 1)

    def _maj_titres(self):
        e = self.ctx.entite()
        self.setWindowTitle("Fiche foncière")
        if self.ctx.mode == "parcelle":
            parts = [
                f"<b>Parcelle {html.escape(e.get('idpar') or '')}</b>",
                e.premier(["idcomtxt", "idcom"]),
            ]
        else:
            parts = [
                f"<b>Local {html.escape(e.get('idlocal') or '')}</b>",
                e.premier(["dteloctxt", "dteloc"]),
                e.premier(["idcomtxt", "idcom"]),
            ]
        self.entete.setText(" — ".join(p if p.startswith("<b>") else html.escape(p)
                                       for p in parts if p))

    @staticmethod
    def _libelle_local(e, i):
        morceaux = [
            e.get("idlocal") or f"Local n°{i + 1}",
            e.premier(["dteloctxt", "dteloc"]),
            f"niveau {e.get('dniv')}" if e.get("dniv") else None,
            " ".join(x for x in (e.get("dnvoiri"), e.get("dindic"), e.get("dvoilib")) if x) or None,
        ]
        return " — ".join(m for m in morceaux if m)

    # -- reconstruction -----------------------------------------------------
    def _changer_entite(self, index):
        i = self.tabs.currentIndex()
        base = self._bases[i] if 0 <= i < len(self._bases) else None
        self.ctx.index = max(index, 0)
        self._maj_navigation_local()
        self._construire(base, (0, 0))

    def _construire(self, base_courante, etat_pro):
        while self.tabs.count():
            w = self.tabs.widget(0)
            self.tabs.removeTab(0)
            w.deleteLater()
        self.panneau_pro = None
        self._bases = []
        self._maj_titres()

        for base, titre, widget in self._onglets(etat_pro):
            self.tabs.addTab(widget, _titre(titre))
            self._bases.append(base)
        if base_courante in self._bases:
            self.tabs.setCurrentIndex(self._bases.index(base_courante))

    # -- liste des onglets selon le mode ------------------------------------
    def _onglets(self, etat_pro):
        c, e, o = self.ctx, self.ctx.entite(), self.opts
        res = []

        def ajouter(base, widget, titre=None):
            if widget is not None:
                res.append((base, titre or base, widget))

        if c.mode == "parcelle":
            ajouter("Parcelle", construire_page(e, S.PARCELLE_ONGLETS[0][1], o, forcer=True, scope="parcelle"))
            ajouter("Propriétaires", *self._onglet_proprios(e, etat_pro))
            ajouter("Bâti", construire_page(e, S.BATI_PARCELLE_SECTIONS, o, scope="parcelle"))
            ajouter("Occupation du sol", construire_page(e, S.OCCUPATION_SECTIONS, o, scope="parcelle"))
            connus = S.CHAMPS_PARCELLE
        else:
            nom0, sections0 = S.LOCAL_ONGLETS[0]
            ajouter(nom0, construire_page(e, sections0, o, forcer=True, scope="local"))
            ajouter("Propriétaires", *self._onglet_proprios(e, etat_pro))
            for nom, sections in S.LOCAL_ONGLETS[1:]:
                ajouter(nom, construire_page(e, sections, o, scope="local"))
            connus = S.CHAMPS_LOCAL

        sections_autres = list(S.PARCELLE_ONGLETS_AUTRES) if c.mode == "parcelle" else []
        extra = lignes_hors_schema(e, connus, o.masquer_vides)
        if extra:
            sections_autres.append(("Champs hors dictionnaire", extra))
        if sections_autres:
            ajouter("Autres", construire_page(e, sections_autres, o, scope=c.mode))
        return res

    # -- propriétaires (communs aux deux modes) -----------------------------
    @staticmethod
    def _libelle_droit(e, i):
        nom = e.premier(["ddenom", "dnomus"], ignorer_anonyme=True)
        droit = e.premier(["ccodrotxt", "ccodro"])
        compte = e.get("idprocpte")
        morceaux = [nom or f"Droit n°{i + 1}", droit, f"compte {compte}" if compte else None]
        return " — ".join(m for m in morceaux if m)

    def _details_droit(self, e):
        onglets = []
        for titre, sections in S.PROPRIO_ONGLETS:
            page = construire_page(e, sections, self.opts, scope="proprio")
            if page is not None:
                onglets.append((titre, page))
        extra = lignes_hors_schema(e, S.CHAMPS_PROPRIO, self.opts.masquer_vides)
        if extra:
            page = construire_page(e, [("Champs hors dictionnaire", extra)], self.opts)
            if page is not None:
                onglets.append(("Autres", page))
        if not onglets:
            onglets.append(("Détail", _message("<i>Aucune donnée renseignée pour ce droit.</i>")))
        return onglets

    def _onglet_proprios(self, e, etat):
        """Retourne (widget, titre)."""
        c = self.ctx
        sections = S.PROPRIO_PARCELLE_SECTIONS
        resume = construire_page(e, sections, self.opts, scope="proprio")

        def avec_note(note):
            page = construire_page(e, sections, self.opts, note=note, scope="proprio")
            return page, "Propriétaires"

        if not c.couches_pro:
            return avec_note("La table des propriétaires (<b>proprietaire_droit</b>) n'est pas "
                             "chargée dans le projet.")
        droits = c.droits()
        if not droits:
            return avec_note("Aucun droit trouvé dans la table des propriétaires pour le compte "
                             f"communal <b>{html.escape(e.get('idprocpte') or '?')}</b>.")

        colonnes = [
            ("Compte communal", ["idprocpte"], False, ""),
            ("Dénomination", ["ddenom"], True, ""),
            ("Droit", ["ccodrotxt", "ccodro"], False, ""),
            ("Démembrement / indivision", ["ccodemtxt", "ccodem"], False, ""),
            ("Type de droit", ["typedroit"], False, ""),
            ("Nature", ["dnatprtxt", "gtoper"], False, ""),
            ("Catégorie", ["catpro3txt", "catpro3"], False, ""),
            ("Localisation", ["locproptxt", "locprop"], False, ""),
        ]
        self.panneau_pro = PanneauDroits(
            droits, self._libelle_droit, colonnes, self._details_droit, resume,
            choix=etat[0], sous=etat[1])
        return self.panneau_pro, f"Propriétaires ({len(droits)})"
