# -*- coding: utf-8 -*-
"""Réglages des sorties prédéfinies : cases à cocher pour RETIRER des informations
et paramètres des sorties PDF et CSV."""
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

TITRES = {"parcelle": "Parcelle", "local": "Local"}


class ReglagesExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Réglages des exports (CSV et PDF)")
        self.resize(520, 620)
        off = champs_desactives()
        self.cases = {mode: [] for mode in S.EXPORTS}

        lay = QVBoxLayout(self)
        intro = QLabel("Décochez les informations à <b>retirer</b> du CSV et de la fiche PDF. "
                       "Les réglages s'appliquent immédiatement aux prochaines sorties.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(intro)

        onglets = QTabWidget()
        for mode, lignes in S.EXPORTS.items():
            page = QWidget()
            pl = QVBoxLayout(page)
            for lg in lignes:
                cle = cle_ligne(mode, lg)
                case = QCheckBox(lg["label"])
                case.setChecked(cle not in off)
                case.setToolTip("Champ(s) : " + ", ".join(lg["champs"]))
                case.setProperty("cle", cle)
                pl.addWidget(case)
                self.cases[mode].append(case)
            pl.addStretch()
            sa = QScrollArea()
            sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.Shape.NoFrame)
            sa.setWidget(page)
            onglets.addTab(sa, TITRES[mode])
        lay.addWidget(onglets, 1)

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
        bl.addWidget(self._ligne_etiquette("Maximum affiché dans le PDF :",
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
        btn_tout.clicked.connect(self._tout_cocher)
        outils.addWidget(btn_tout)
        outils.addStretch()
        lay.addLayout(outils)

        boutons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)

    @staticmethod
    def _ligne_etiquette(texte, widget):
        h = QHBoxLayout()
        h.addWidget(QLabel(texte))
        h.addWidget(widget)
        h.addStretch()
        container = QWidget()
        container.setLayout(h)
        return container

    def _tout_cocher(self):
        for cases in self.cases.values():
            for c in cases:
                c.setChecked(True)
        self.case_pro.setChecked(True)

    def _valider(self):
        for mode, cases in self.cases.items():
            if cases and not any(c.isChecked() for c in cases):
                QMessageBox.warning(
                    self, "Réglages des exports",
                    f"Conservez au moins une information pour la sortie « {TITRES[mode]} ».")
                return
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