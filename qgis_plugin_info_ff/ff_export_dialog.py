# -*- coding: utf-8 -*-
"""Réglages du plugin.

Onglets : Fiche Parcelle | Fiche Local | Propriétaires (champs affichés dans les fiches,
sous forme de cases à cocher) | Export (sorties CSV / PDF : champs, propriétaires, paramètres).
"""
import html

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QDialog, QDialogButtonBox, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from . import ff_schema as S
from .ff_export import (
    champs_desactives, cle_ligne, enregistrer_parametres, enregistrer_reglages,
    max_proprio_pdf, marge, mots_ortho, opacite_ortho, proprietaires_actifs,
)
from .ff_utils import champs_fiche_desactives, cle_fiche, enregistrer_champs_fiche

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
        self.resize(660, 740)
        self.cases_fiche = {scope: [] for scope in S.FICHE_REGLABLES}
        self.cases = {mode: [] for mode in S.EXPORTS}

        lay = QVBoxLayout(self)
        self.onglets = QTabWidget()
        for scope, titre in TITRES_FICHE.items():
            self.onglets.addTab(self._page_fiche(scope), titre)
        self.onglets.addTab(self._page_export(), "Export")
        lay.addWidget(self.onglets, 1)

        boutons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)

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

        outils = QHBoxLayout()
        btn_tout = QPushButton("Tout cocher")
        btn_tout.clicked.connect(self._tout_cocher_export)
        outils.addWidget(btn_tout)
        outils.addStretch()
        lay.addLayout(outils)
        return page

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
