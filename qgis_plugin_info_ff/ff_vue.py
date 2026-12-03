# -*- coding: utf-8 -*-
"""Vue aérienne intégrée à QGIS (flux réglable, orthophoto IGN par défaut).

La vue aérienne est une mini-carte QGIS : zoom et déplacement sont volontairement
bornés autour de la parcelle. Le fond est un flux WMS / WMTS / XYZ défini dans
Réglages > Export (« Flux de la vue aérienne »).
"""
import html

from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsPointXY, QgsProject, QgsRasterLayer, QgsRectangle,
)
from qgis.gui import QgsMapCanvas, QgsMapToolPan

from .ff_export import (
    _couche_memoire, _symbole_local, _symbole_parcelle, _voisines,
    emprise_avec_marge, geometries_contexte, uri_flux_vue, vers_carte,
)
from .ff_utils import journaliser

FACTEUR_ZOOM_AVANT = 5      # on ne peut pas zoomer plus de 5× au-delà du cadrage initial
FACTEUR_ZOOM_ARRIERE = 6    # ni dézoomer plus de 6× en deçà
ECHELLE_MINI = 100          # 1:100 : inutile d'aller plus près (résolution du flux)
FACTEUR_DEPLACEMENT = 3     # déplacement limité à 3 fois la taille de la parcelle autour d'elle
DEPLACEMENT_MINI_M = 150


# ------------------------------------------------------------------------------
# Vue aérienne (fenêtre QGIS)
# ------------------------------------------------------------------------------
def _borner(x, mini, maxi):
    return min(max(x, mini), maxi)


class VueAerienneDialog(QDialog):
    """Mini-carte non modale centrée sur la parcelle ; zoom et déplacement bornés."""

    def __init__(self, parent, ctx):
        super().__init__(parent)
        parcelle, local, crs = geometries_contexte(ctx)
        if crs.isGeographic():                      # échelle et distances exploitables
            crs_vue = QgsCoordinateReferenceSystem("EPSG:3857")
            parcelle = vers_carte(parcelle, crs, crs_vue) if parcelle is not None else None
            local = vers_carte(local, crs, crs_vue) if local is not None else None
            crs = crs_vue
        base = parcelle if parcelle is not None else local
        if base is None:
            raise ValueError("Aucune géométrie disponible pour cette entité : "
                             "la vue aérienne est impossible.")

        e = ctx.entite()
        self.setWindowTitle("Vue aérienne")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(720, 560)
        self.setMinimumSize(420, 320)

        self._cadre = emprise_avec_marge(base.boundingBox(), crs)
        taille = max(self._cadre.width(), self._cadre.height())
        d = max(taille * FACTEUR_DEPLACEMENT, DEPLACEMENT_MINI_M)
        self._zone = QgsRectangle(self._cadre.xMinimum() - d, self._cadre.yMinimum() - d,
                                  self._cadre.xMaximum() + d, self._cadre.yMaximum() + d)
        self._proche = self._loin = None            # bornes d'échelle (fixées au 1er cadrage)
        self._garde = False

        # --- couches (la première est dessinée au-dessus) ---
        self._couches = []                          # références Python : durée de vie
        if local is not None:
            self._couches.append(_couche_memoire(local, crs, _symbole_local(local)))
        if parcelle is not None:
            self._couches.append(_couche_memoire(parcelle, crs, _symbole_parcelle()))
        self._couches += _voisines(True)
        fond, message_fond = self._charger_fond()
        if fond is not None:
            self._couches.append(fond)

        # --- interface ---
        lay = QVBoxLayout(self)
        ident = e.get("idpar") if ctx.mode == "parcelle" else e.get("idlocal")
        nom = "Parcelle" if ctx.mode == "parcelle" else "Local"
        titre = QLabel(f"<b>{nom} {html.escape(ident or '')}</b>")
        titre.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(titre)

        self.canvas = QgsMapCanvas(self)
        self.canvas.setCanvasColor(QColor(255, 255, 255))
        self.canvas.setDestinationCrs(crs)
        if hasattr(self.canvas, "setProject"):
            self.canvas.setProject(QgsProject.instance())
        self.canvas.setLayers(self._couches)
        self.outil = QgsMapToolPan(self.canvas)
        self.canvas.setMapTool(self.outil)
        lay.addWidget(self.canvas, 1)

        etat = QLabel(message_fond)
        etat.setStyleSheet("color: gray;")
        etat.setWordWrap(True)
        lay.addWidget(etat)

        bas = QHBoxLayout()
        btn_plus = QPushButton("＋")
        btn_plus.setToolTip("Zoom avant (molette de la souris également)")
        btn_plus.setFixedWidth(34)
        btn_plus.clicked.connect(self.canvas.zoomIn)
        btn_moins = QPushButton("－")
        btn_moins.setToolTip("Zoom arrière")
        btn_moins.setFixedWidth(34)
        btn_moins.clicked.connect(self.canvas.zoomOut)
        btn_centre = QPushButton("Recentrer")
        btn_centre.setToolTip("Revenir au cadrage initial sur la parcelle")
        btn_centre.clicked.connect(self._cadrer)
        btn_fermer = QPushButton("Fermer")
        btn_fermer.clicked.connect(self.close)
        bas.addWidget(btn_plus)
        bas.addWidget(btn_moins)
        bas.addWidget(btn_centre)
        bas.addStretch()
        bas.addWidget(btn_fermer)
        lay.addLayout(bas)

        # Le cadrage dépend de la taille réelle du canevas : après l'affichage.
        QTimer.singleShot(0, self._cadrage_initial)

    # -- fond ----------------------------------------------------------------
    @staticmethod
    def _charger_fond():
        """(couche | None, message d'état)."""
        uri = uri_flux_vue()
        if not uri:
            return None, "Aucun flux de fond défini (Réglages > Export)."
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            fond = QgsRasterLayer(uri, "Vue aérienne (fiche FF)", "wms")
        except Exception as err:
            journaliser(f"Vue aérienne : flux invalide ({err})")
            fond = None
        finally:
            QApplication.restoreOverrideCursor()
        if fond is None or not fond.isValid():
            return None, ("Fond indisponible (flux invalide ou hors connexion) : "
                          "vérifiez le flux dans Réglages > Export.")
        return fond, ("Fond : flux défini dans Réglages > Export. "
                      "Zoom et déplacement limités autour de la parcelle.")

    # -- cadrage et bornes -----------------------------------------------------
    def _cadrage_initial(self):
        self._cadrer()
        ref = self.canvas.scale()
        self._proche = max(ref / FACTEUR_ZOOM_AVANT, ECHELLE_MINI)
        self._loin = ref * FACTEUR_ZOOM_ARRIERE
        self.canvas.extentsChanged.connect(self._limiter)

    def _cadrer(self):
        self._garde = True
        try:
            self.canvas.setExtent(self._cadre)
            self.canvas.refresh()
        finally:
            self._garde = False

    def _limiter(self):
        """Ramène la vue dans les bornes de zoom et de déplacement."""
        if self._garde or self._proche is None:
            return
        echelle = self.canvas.scale()
        echelle_ok = _borner(echelle, self._proche, self._loin)
        c = self.canvas.extent().center()
        cx = _borner(c.x(), self._zone.xMinimum(), self._zone.xMaximum())
        cy = _borner(c.y(), self._zone.yMinimum(), self._zone.yMaximum())
        if echelle_ok == echelle and cx == c.x() and cy == c.y():
            return
        self._garde = True
        try:
            if echelle_ok != echelle:
                self.canvas.zoomScale(echelle_ok)
            self.canvas.setCenter(QgsPointXY(cx, cy))
            self.canvas.refresh()
        finally:
            self._garde = False

    # -- fermeture -------------------------------------------------------------
    def closeEvent(self, event):
        try:
            self.canvas.extentsChanged.disconnect(self._limiter)
        except (TypeError, RuntimeError):
            pass
        self.canvas.stopRendering()
        self.canvas.setLayers([])
        super().closeEvent(event)
