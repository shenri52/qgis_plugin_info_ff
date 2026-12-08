# -*- coding: utf-8 -*-
"""Réglages du plugin.

Onglets : Général (affichage commun aux fiches) | Fiche Parcelle | Fiche Local | Propriétaires
(champs affichés dans les fiches, sous forme de cases à cocher) | Export (sorties CSV / PDF :
champs, propriétaires, paramètres, flux de fond de carte).
"""
import html

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QApplication, QCheckBox, QDoubleSpinBox, QDialog, QDialogButtonBox, QFrame,
    QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from . import ff_schema as S
from .ff_export import (
    VUE_URI_DEFAUT, WMS_URI_DEFAUT, champs_desactives, cle_ligne, enregistrer_flux,
    enregistrer_parametres, enregistrer_reglages, max_proprio_pdf, marge, mots_ortho,
    opacite_ortho, proprietaires_actifs, tester_flux, uri_flux_pdf, uri_flux_vue,
)
from .ff_utils import (
    champs_fiche_desactives, cle_fiche, enregistrer_affichage, enregistrer_champs_fiche,
    masquer_vides_defaut, noms_champs_defaut,
)

TITRES = {"parcelle": "Parcelle", "local": "Local"}                      # sorties d'export
TITRES_FICHE = {"parcelle": "Fiche Parcelle", "local": "Fiche Local",
                "proprio": "Sous-fiche Propriétaire"}                               # onglets de fiches
DETAIL_CSS = "margin-left: 18px;"       # libellés « … » : détail du champ précédent


def _scroll(widget):
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setWidget(widget)
    return sa


def _titre(texte):
    return texte.replace("&", "&&")


def _case(libelle, champs, coche, cle):
    case = QCheckBox(_titre(libelle))
    case.setChecked(coche)
    case.setToolTip("Champ(s) : " + ", ".join(champs))
    case.setProperty("cle", cle)
    if libelle.lstrip().startswith("…"):
        case.setStyleSheet(f"QCheckBox {{ {DETAIL_CSS} }}")
    return case


class ReglagesDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Réglages — Fichiers fonciers")
        self.setMinimumSize(420, 300)
        self.setMaximumWidth(720)
        self._centre = False
        self.cases_fiche = {scope: [] for scope in S.FICHE_REGLABLES}
        self.cases = {mode: [] for mode in S.EXPORTS}

        lay = QVBoxLayout(self)
        self.onglets = QTabWidget()
        self.onglets.setUsesScrollButtons(True)
        self.onglets.tabBar().setElideMode(Qt.TextElideMode.ElideRight)
        self.onglets.tabBar().setExpanding(False)
        self.onglets.addTab(self._page_general(), "Général")
        for scope, titre in TITRES_FICHE.items():
            self.onglets.addTab(self._page_fiche(scope), titre)
        self.onglets.addTab(_scroll(self._page_export()), "Export")
        lay.addWidget(self.onglets, 1)

        boutons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)

    # -- onglet « Général » ------------------------------------------------------
    def _page_general(self):
        page = QWidget()
        pl = QVBoxLayout(page)

        boite = QGroupBox("Affichage des fiches Parcelle et Local")
        bl = QVBoxLayout(boite)
        self.case_vides = QCheckBox("Masquer les champs vides")
        self.case_vides.setChecked(masquer_vides_defaut())
        self.case_vides.setToolTip(
            "Ne pas afficher les lignes dont la valeur est vide (ou à zéro).")
        bl.addWidget(self.case_vides)
        self.case_noms = QCheckBox("Afficher les noms techniques des champs")
        self.case_noms.setChecked(noms_champs_defaut())
        self.case_noms.setToolTip(
            "Affiche le nom du champ (ex. dcntpa) en gris à côté de chaque libellé.")
        bl.addWidget(self.case_noms)
        note = QLabel("<i>Ces options s'appliquent à l'ouverture de la prochaine fiche. "
                      "Le nom technique d'un champ reste toujours visible au survol de "
                      "son libellé.</i>")
        note.setWordWrap(True)
        note.setTextFormat(Qt.TextFormat.RichText)
        note.setStyleSheet("color: gray;")
        bl.addWidget(note)
        pl.addWidget(boite)
        pl.addStretch()
        return page

    # -- onglets « fiches » -----------------------------------------------------
    def _page_fiche(self, scope):
        off = champs_fiche_desactives(scope)
        page = QWidget()
        pl = QVBoxLayout(page)

        intro = QLabel(
            "Décochez les informations à <b>masquer</b> dans la fiche. "
            "Les réglages s'appliquent à l'ouverture de la prochaine fiche.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.TextFormat.RichText)
        pl.addWidget(intro)

        contenu = QWidget()
        cl = QVBoxLayout(contenu)
        for nom_onglet, sections in S.FICHE_REGLABLES[scope]:
            entete = QLabel(f"<b>{html.escape(nom_onglet)}</b>")
            entete.setTextFormat(Qt.TextFormat.RichText)
            cl.addWidget(entete)
            trait = QFrame()
            trait.setFrameShape(QFrame.Shape.HLine)
            trait.setFrameShadow(QFrame.Shadow.Sunken)
            cl.addWidget(trait)
            for titre, lignes in sections:
                boite = QGroupBox(_titre(titre))
                bl = QVBoxLayout(boite)
                bl.setSpacing(2)
                for lg in lignes:
                    cle = cle_fiche(scope, titre, lg)
                    case = _case(lg["label"], lg["champs"], cle not in off, cle)
                    bl.addWidget(case)
                    self.cases_fiche[scope].append(case)
                cl.addWidget(boite)
        cl.addStretch()
        pl.addWidget(_scroll(contenu), 1)

        outils = QHBoxLayout()
        btn_tout = QPushButton("Tout cocher")
        btn_tout.clicked.connect(lambda: self._cocher(self.cases_fiche[scope], True))
        btn_aucun = QPushButton("Tout décocher")
        btn_aucun.clicked.connect(lambda: self._cocher(self.cases_fiche[scope], False))
        outils.addWidget(btn_tout)
        outils.addWidget(btn_aucun)
        outils.addStretch()
        pl.addLayout(outils)
        return page

    # -- taille et position ------------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        if self._centre:
            return
        self._centre = True
        ecran = self.screen() or QApplication.primaryScreen()
        zone = ecran.availableGeometry()
        largeur = min(620, max(self.minimumWidth(), zone.width() - 80))
        hauteur = min(560, max(self.minimumHeight(), zone.height() - 120))
        self.resize(largeur, hauteur)
        parent = self.parentWidget()
        centre = parent.frameGeometry().center() if parent is not None else zone.center()
        x = max(zone.left(), min(centre.x() - self.width() // 2, zone.right() - self.width()))
        y = max(zone.top() + 30, min(centre.y() - self.height() // 2,
                                     zone.bottom() - self.height()))
        self.move(x, y)

    # -- onglet « Export » ------------------------------------------------------
    def _page_export(self):
        off = champs_desactives()
        page = QWidget()
        lay = QVBoxLayout(page)

        intro = QLabel("Décochez les informations à <b>retirer</b> du CSV et de la fiche PDF. "
                       "Les réglages s'appliquent immédiatement aux prochaines sorties.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(intro)

        sorties = QTabWidget()
        sorties.setMinimumHeight(170)
        for mode, lignes in S.EXPORTS.items():
            sous = QWidget()
            pl = QVBoxLayout(sous)
            for lg in lignes:
                cle = cle_ligne(mode, lg)
                case = _case(lg["label"], lg["champs"], cle not in off, cle)
                pl.addWidget(case)
                self.cases[mode].append(case)
            pl.addStretch()
            sorties.addTab(_scroll(sous), f"Sortie {TITRES[mode]}")
        lay.addWidget(sorties, 1)

        boite = QGroupBox("Propriétaires")
        bl = QVBoxLayout(boite)
        self.case_pro = QCheckBox("Inclure la liste des propriétaires (CSV et PDF)")
        self.case_pro.setChecked(proprietaires_actifs())
        bl.addWidget(self.case_pro)
        self.spin_max_pro = QSpinBox()
        self.spin_max_pro.setRange(0, 100)
        self.spin_max_pro.setValue(max_proprio_pdf())
        self.spin_max_pro.setToolTip(
            "Nombre maximum de propriétaires affichés dans la fiche PDF.")
        bl.addWidget(self._ligne_etiquette("Nombre maximum de propriétaires dans le PDF :",
                                           self.spin_max_pro))
        lay.addWidget(boite)

        params = QGroupBox("Paramètres des sorties PDF et CSV")
        g = QGridLayout(params)
        self.spin_marge = QDoubleSpinBox()
        self.spin_marge.setDecimals(2)
        self.spin_marge.setSingleStep(0.05)
        self.spin_marge.setRange(0.0, 5.0)
        self.spin_marge.setValue(marge())
        self.spin_marge.setToolTip(
            "Marge autour de la parcelle, en proportion de la largeur/hauteur "
            "(0.20 = 20 %).")
        g.addWidget(QLabel("Marge autour de la parcelle :"), 0, 0)
        g.addWidget(self.spin_marge, 0, 1)

        self.spin_opacite = QDoubleSpinBox()
        self.spin_opacite.setDecimals(2)
        self.spin_opacite.setSingleStep(0.05)
        self.spin_opacite.setRange(0.0, 1.0)
        self.spin_opacite.setValue(opacite_ortho())
        self.spin_opacite.setToolTip(
            "Opacité temporaire de l'orthophoto pendant le rendu du PDF "
            "(0.4 = 40 %).")
        g.addWidget(QLabel("Opacité de l'orthophoto :"), 1, 0)
        g.addWidget(self.spin_opacite, 1, 1)

        self.champ_mots = QLineEdit(", ".join(mots_ortho()))
        self.champ_mots.setToolTip(
            "Mots-clés (séparés par des virgules) pour repérer une orthophoto "
            "parmi les couches du projet (sans accent, insensible à la casse).")
        g.addWidget(QLabel("Mots-clés de l'orthophoto :"), 2, 0)
        g.addWidget(self.champ_mots, 2, 1)
        lay.addWidget(params)

        flux = QGroupBox("Flux de fond de carte (WMS / WMTS / XYZ)")
        fl = QVBoxLayout(flux)
        aide = QLabel(
            "Saisissez l'<b>URI de source</b> QGIS du flux (laisser vide = aucun fond). "
            "Astuce : dans QGIS, double-clic sur une couche raster &gt; onglet "
            "<i>Information</i> &gt; <i>Source</i>.")
        aide.setWordWrap(True)
        aide.setTextFormat(Qt.TextFormat.RichText)
        fl.addWidget(aide)
        self.champ_flux_pdf = self._ligne_flux(
            fl, "Fiche PDF (repli si aucune orthophoto du projet) :",
            uri_flux_pdf(), WMS_URI_DEFAUT)
        self.champ_flux_vue = self._ligne_flux(
            fl, "Vue aérienne (fenêtre de la fiche) :",
            uri_flux_vue(), VUE_URI_DEFAUT)
        lay.addWidget(flux)

        outils = QHBoxLayout()
        btn_tout = QPushButton("Tout cocher")
        btn_tout.clicked.connect(self._tout_cocher_export)
        outils.addWidget(btn_tout)
        outils.addStretch()
        lay.addLayout(outils)
        return _scroll(page)

    def _ligne_flux(self, parent_layout, libelle, valeur, defaut):
        parent_layout.addWidget(QLabel(libelle))
        h = QHBoxLayout()
        champ = QLineEdit(valeur)
        champ.setCursorPosition(0)
        champ.setToolTip("URI de source de données QGIS (WMS, WMTS ou XYZ).")
        h.addWidget(champ, 1)
        btn_test = QPushButton("Tester")
        btn_test.setToolTip("Vérifie que le flux répond (connexion réseau nécessaire).")
        btn_test.clicked.connect(lambda: self._tester(champ))
        btn_defaut = QPushButton("Défaut")
        btn_defaut.setToolTip("Rétablir le flux IGN (Géoplateforme) par défaut.")
        btn_defaut.clicked.connect(lambda: (champ.setText(defaut), champ.setCursorPosition(0)))
        h.addWidget(btn_test)
        h.addWidget(btn_defaut)
        parent_layout.addLayout(h)
        return champ

    def _tester(self, champ):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ok, message = tester_flux(champ.text())
        finally:
            QApplication.restoreOverrideCursor()
        if ok:
            QMessageBox.information(self, "Test du flux", message)
        else:
            QMessageBox.warning(self, "Test du flux", message)

    # -- utilitaires -------------------------------------------------------------
    @staticmethod
    def _ligne_etiquette(texte, widget):
        h = QHBoxLayout()
        h.addWidget(QLabel(texte))
        h.addWidget(widget)
        h.addStretch()
        container = QWidget()
        container.setLayout(h)
        return container

    @staticmethod
    def _cocher(cases, etat):
        for c in cases:
            c.setChecked(etat)

    def _tout_cocher_export(self):
        for cases in self.cases.values():
            self._cocher(cases, True)
        self.case_pro.setChecked(True)

    def _valider(self):
        for mode, cases in self.cases.items():
            if cases and not any(c.isChecked() for c in cases):
                QMessageBox.warning(
                    self, "Réglages",
                    f"Export : conservez au moins une information pour la sortie « {TITRES[mode]} ».")
                self.onglets.setCurrentIndex(self.onglets.count() - 1)
                return

        for nom, champ in (("Fiche PDF", self.champ_flux_pdf),
                           ("Vue aérienne", self.champ_flux_vue)):
            uri = champ.text().strip()
            if uri and "url=" not in uri:
                QMessageBox.warning(
                    self, "Réglages",
                    f"Flux « {nom} » : l'URI ne contient pas « url= ». "
                    "Copiez la source d'une couche raster QGIS ou cliquez sur « Défaut ».")
                self.onglets.setCurrentIndex(self.onglets.count() - 1)
                return

        # Affichage général
        enregistrer_affichage(self.case_vides.isChecked(), self.case_noms.isChecked())
        enregistrer_flux(self.champ_flux_pdf.text(), self.champ_flux_vue.text())

        # Fiches
        for scope, cases in self.cases_fiche.items():
            enregistrer_champs_fiche(
                scope, {c.property("cle") for c in cases if not c.isChecked()})

        # Export
        desactives = {c.property("cle") for cases in self.cases.values()
                      for c in cases if not c.isChecked()}
        enregistrer_reglages(desactives, self.case_pro.isChecked())
        enregistrer_parametres(
            marge_v=self.spin_marge.value(),
            opacite_v=self.spin_opacite.value(),
            mots_v=self.champ_mots.text(),
            max_proprio_v=self.spin_max_pro.value(),
        )
        self.accept()


ReglagesExportDialog = ReglagesDialog     # compatibilité avec l'ancien nom
