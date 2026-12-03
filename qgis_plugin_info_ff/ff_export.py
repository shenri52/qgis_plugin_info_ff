# -*- coding: utf-8 -*-
"""Sorties prédéfinies : export CSV léger et fiche PDF avec carte.

Fond de carte du PDF (chaîne de repli) :
  1. orthophoto / vue aérienne déjà chargée dans le projet (opacité temporaire réglable) ;
  2. flux WMS / WMTS (couche du projet, sinon URI configurée / par défaut) si accessible ;
  3. aucun fond : vecteurs seuls + filigrane « Pas de fond disponible ».
"""
import csv
import datetime
import html
import math
import os
import re
import unicodedata

from qgis.PyQt.QtCore import (
    QMarginsF, QPointF, QRectF, QSettings, QSize, QStandardPaths, Qt,
)
from qgis.PyQt.QtGui import (
    QColor, QFont, QImage, QPageSize, QPainter, QPdfWriter, QPen, QTextDocument,
)
from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsExpression,
    QgsFeature, QgsFeatureRequest, QgsFillSymbol, QgsGeometry, QgsMapRendererParallelJob,
    QgsMapSettings, QgsMarkerSymbol, QgsProject, QgsRasterLayer, QgsRectangle,
    QgsSingleSymbolRenderer, QgsVectorLayer,
)

from . import ff_schema as S
from .ff_utils import (
    _champ_reel, couches_du_role, est_zero, formater_nombre, journaliser,
)

# ------------------------------------------------------------------------------
# Paramètres (valeurs par défaut ; réglables via « Réglages des exports »)
# ------------------------------------------------------------------------------
CRS_DEFAUT = "EPSG:2154"          # SCR de référence / repli (Lambert-93)
MARGE_DEFAUT = 0.20               # marge autour de la parcelle (proportion de largeur/hauteur)
OPACITE_ORTHO_DEFAUT = 0.4        # opacité temporaire de l'orthophoto pendant l'export
MOTS_ORTHO_DEFAUT = (
    "ortho", "aerien", "aerial", "imagery", "photo", "satellite", "bdortho",
)
MAX_PROPRIO_PDF_DEFAUT = 8        # nombre max de propriétaires affichés dans le PDF
# Flux de fond de carte (URI de source de données QGIS : WMS, WMTS ou XYZ), réglables
# dans Réglages > Export. Clé historique conservée pour le PDF.
CLE_FLUX_PDF = "plugin_ff_info/wms_uri"
CLE_FLUX_VUE = "plugin_ff_info/vue_uri"
WMS_URI_DEFAUT = (
    "crs=EPSG:3857&format=image/jpeg&layers=ORTHOIMAGERY.ORTHOPHOTOS&styles="
    "&url=https://data.geopf.fr/wms-r"
)
VUE_URI_DEFAUT = WMS_URI_DEFAUT
LIBELLE_PAS_DE_FOND = "Pas de fond disponible"

DPI = 200
PAGE_MARGE_MM = 10
LARGEUR_UTILE_MM = 190


def _px(mm):
    return mm * DPI / 25.4


# ------------------------------------------------------------------------------
# Valeurs des sorties prédéfinies
# ------------------------------------------------------------------------------
# Réglages utilisateur (QSettings) : on ne mémorise que ce que l'utilisateur DÉSACTIVE.
CLE_REGLAGES = "plugin_ff_info/export"


def cle_ligne(mode, ligne):
    """Identifiant stable d'une ligne de sortie (mode + premier champ)."""
    return f"{mode}:{ligne['champs'][0]}"


def champs_desactives():
    brut = QSettings().value(f"{CLE_REGLAGES}/desactives", "") or ""
    return {c for c in str(brut).split(",") if c}


def proprietaires_actifs():
    v = QSettings().value(f"{CLE_REGLAGES}/proprietaires", True)
    return str(v).lower() not in ("false", "0")


def enregistrer_reglages(desactives, proprietaires):
    st = QSettings()
    st.setValue(f"{CLE_REGLAGES}/desactives", ",".join(sorted(desactives)))
    st.setValue(f"{CLE_REGLAGES}/proprietaires", bool(proprietaires))


def _parametre(cle, defaut, conv, mini=None, maxi=None):
    """Valeur réglable stockée dans QSettings, bornée, avec valeur par défaut."""
    v = QSettings().value(f"{CLE_REGLAGES}/{cle}", defaut)
    try:
        x = conv(v)
    except (TypeError, ValueError):
        return defaut
    if mini is not None:
        x = max(mini, x)
    if maxi is not None:
        x = min(maxi, x)
    return x


def marge():
    """Marge autour de la parcelle (proportion de la largeur / hauteur)."""
    return _parametre("marge", MARGE_DEFAUT, float, 0.0, 5.0)


def opacite_ortho():
    """Opacité temporaire de l'orthophoto pendant le rendu du PDF."""
    return _parametre("opacite_ortho", OPACITE_ORTHO_DEFAUT, float, 0.0, 1.0)


def mots_ortho():
    """Mots-clés (séparés par des virgules) pour repérer une orthophoto dans le projet."""
    brut = str(QSettings().value(f"{CLE_REGLAGES}/mots_ortho",
                                 ", ".join(MOTS_ORTHO_DEFAUT)) or "")
    return tuple(m for m in (s.strip().lower() for s in brut.split(",")) if m)


def max_proprio_pdf():
    """Nombre maximum de propriétaires affichés dans le PDF."""
    return int(_parametre("max_proprio_pdf", MAX_PROPRIO_PDF_DEFAUT, float, 0.0, 100.0))


def enregistrer_parametres(marge_v=None, opacite_v=None, mots_v=None, max_proprio_v=None):
    """Mémorise les paramètres des sorties PDF et CSV (None = inchangé)."""
    st = QSettings()
    if marge_v is not None:
        st.setValue(f"{CLE_REGLAGES}/marge", float(marge_v))
    if opacite_v is not None:
        st.setValue(f"{CLE_REGLAGES}/opacite_ortho", float(opacite_v))
    if mots_v is not None:
        st.setValue(f"{CLE_REGLAGES}/mots_ortho", ", ".join(
            m.strip() for m in mots_v.split(",") if m.strip()))
    if max_proprio_v is not None:
        st.setValue(f"{CLE_REGLAGES}/max_proprio_pdf", int(max_proprio_v))


def _flux(cle, defaut):
    v = QSettings().value(cle, defaut)
    return str(v if v is not None else "").strip()


def uri_flux_pdf():
    """Flux de repli du fond de carte du PDF (vide = aucun)."""
    return _flux(CLE_FLUX_PDF, WMS_URI_DEFAUT)


def uri_flux_vue():
    """Flux du fond de la fenêtre « Vue aérienne » (vide = aucun)."""
    return _flux(CLE_FLUX_VUE, VUE_URI_DEFAUT)


def enregistrer_flux(pdf, vue):
    st = QSettings()
    st.setValue(CLE_FLUX_PDF, (pdf or "").strip())
    st.setValue(CLE_FLUX_VUE, (vue or "").strip())


def tester_flux(uri):
    """(ok, message) : le flux répond-il ? (appel réseau bloquant, quelques secondes)"""
    if not (uri or "").strip():
        return False, "Aucun flux saisi."
    try:
        couche = QgsRasterLayer(uri.strip(), "test_flux_ff", "wms")
        if couche.isValid():
            return True, "Flux accessible."
        detail = couche.error().summary() if couche.error() else ""
        return False, "Flux invalide ou inaccessible." + (f"\n{detail}" if detail else "")
    except Exception as err:
        return False, f"Flux invalide : {err}"


def lignes_export(mode):
    """Lignes de la sortie, hors celles décochées dans les réglages."""
    off = champs_desactives()
    return [lg for lg in S.EXPORTS[mode] if cle_ligne(mode, lg) not in off]


def dossier_telechargements():
    d = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
    return d if d and os.path.isdir(d) else os.path.expanduser("~")


def valeur_ligne(enreg, ligne, formater=True):
    """None si aucun champ de la ligne n'existe dans la couche, '' si vide, sinon texte."""
    presents = [c for c in ligne["champs"] if enreg.existe(c)]
    if not presents:
        return None
    vals = []
    for c in presents:
        v = enreg.get(c)
        if v is None or (ligne["zv"] and est_zero(v)) or v in vals:
            continue
        vals.append(v)
    if not vals:
        return ""
    if formater and ligne["num"]:
        vals = [formater_nombre(v) for v in vals]
    texte = ligne["sep"].join(vals)
    return texte + ligne["unite"] if formater and ligne["unite"] else texte


MSG_ANONYME_EXPORT = "Propriétaire anonymisé"


def proprietaires(ctx, index=None):
    """(libellés, note) des droits de propriété de l'entité (table proprietaire_droit)."""
    ancien = ctx.index
    if index is not None:
        ctx.index = index
    try:
        if not ctx.couches_pro:
            return [], "Table proprietaire_droit non chargée"
        droits = ctx.droits()
    finally:
        ctx.index = ancien
    if not droits:
        return [], "Aucun droit trouvé"
    res = []
    for n, d in enumerate(droits, 1):
        nom = d.premier(["ddenom", "dnomus"], ignorer_anonyme=True) or MSG_ANONYME_EXPORT
        droit = d.premier(["ccodrotxt", "ccodro"])
        res.append(f"{n}. {nom} ({droit})" if droit else f"{n}. {nom}")
    return res, ""


def _entete_csv(ligne):
    unite = ligne["unite"].strip()
    return f"{ligne['label']} ({unite})" if unite else ligne["label"]


def _nettoyer_nom(texte):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", texte or "").strip("_") or "export"


def nom_fichier_defaut(ctx, extension):
    e = ctx.entite()
    if ctx.mode == "parcelle":
        base = f"ff_parcelle_{e.get('idpar')}"
    elif len(ctx.entites) > 1:
        base = f"ff_locaux_{e.get('idpar')}"
    else:
        base = f"ff_local_{e.get('idlocal')}"
    return _nettoyer_nom(base) + extension


# ------------------------------------------------------------------------------
# Export CSV (léger : une ligne par entité, ~15 colonnes, UTF-8 BOM, « ; »)
# ------------------------------------------------------------------------------
def exporter_csv(ctx, chemin):
    indices = list(range(len(ctx.entites))) if ctx.mode == "local" else [ctx.index]
    entites = [ctx.entites[i] for i in indices]
    colonnes = [lg for lg in lignes_export(ctx.mode)
                if any(e.existe(c) for e in entites for c in lg["champs"])]
    with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        avec_pro = proprietaires_actifs()
        w.writerow([_entete_csv(lg) for lg in colonnes] + (["Propriétaires"] if avec_pro else []))
        for i, e in zip(indices, entites):
            ligne = [valeur_ligne(e, lg, formater=False) or "" for lg in colonnes]
            if avec_pro:
                noms, note = proprietaires(ctx, i)
                ligne.append(" | ".join(noms) if noms else note)
            w.writerow(ligne)
    return len(entites)


# ------------------------------------------------------------------------------
# SCR et géométries
# ------------------------------------------------------------------------------
def crs_defaut():
    return QgsCoordinateReferenceSystem(CRS_DEFAUT)


def crs_carte():
    crs = QgsProject.instance().crs()
    return crs if crs.isValid() else crs_defaut()


def crs_source(layer):
    crs = layer.crs()
    return crs if crs.isValid() else crs_defaut()


def geometrie_valide(g):
    if g is None or g.isNull() or g.isEmpty():
        return False
    bb = g.boundingBox()
    return all(math.isfinite(v) for v in
               (bb.xMinimum(), bb.yMinimum(), bb.xMaximum(), bb.yMaximum()))


def vers_carte(geom, crs_src, crs_dst):
    """Copie de la géométrie reprojetée vers le SCR de la carte (None si impossible)."""
    if geom is None:
        return None
    g = QgsGeometry(geom)
    if crs_src != crs_dst:
        try:
            ct = QgsCoordinateTransform(crs_src, crs_dst, QgsProject.instance())
            if g.transform(ct) != Qgis.GeometryOperationResult.Success:
                return None
        except Exception:
            return None
    return g if geometrie_valide(g) else None


def _geom_depuis_entite(e):
    layer = e.layer
    if layer is not None and layer.isSpatial():
        g = e.feat.geometry()
        if geometrie_valide(g):
            return QgsGeometry(g), crs_source(layer)
    return None, None


def _geom_par_id(role, champ, valeur):
    """Géométrie de l'entité `valeur` dans les couches du rôle (parcelle / local)."""
    if not valeur:
        return None, None
    for layer in couches_du_role(role):
        if not layer.isSpatial():
            continue
        reel = _champ_reel(layer, [champ])
        if not reel:
            continue
        expr = f"{QgsExpression.quotedColumnRef(reel)} = {QgsExpression.quotedValue(valeur)}"
        for f in layer.getFeatures(QgsFeatureRequest().setFilterExpression(expr).setLimit(1)):
            if geometrie_valide(f.geometry()):
                return QgsGeometry(f.geometry()), crs_source(layer)
    return None, None


# ------------------------------------------------------------------------------
# Cadrage
# ------------------------------------------------------------------------------
def _demi_cote_defaut(crs):
    return 0.0003 if crs.isGeographic() else 25.0


def emprise_avec_marge(rect, crs):
    """Marge proportionnelle (réglable) de la largeur / hauteur."""
    w, h = rect.width(), rect.height()
    if w <= 0 and h <= 0:
        d = _demi_cote_defaut(crs)
        c = rect.center()
        return QgsRectangle(c.x() - d, c.y() - d, c.x() + d, c.y() + d)
    m = marge()
    mx = m * (w if w > 0 else h)
    my = m * (h if h > 0 else w)
    return QgsRectangle(rect.xMinimum() - mx, rect.yMinimum() - my,
                        rect.xMaximum() + mx, rect.yMaximum() + my)


def ajuster_ratio(rect, ratio):
    """Agrandit (jamais ne rogne) l'emprise pour épouser le ratio largeur/hauteur du cadre."""
    c = rect.center()
    w, h = rect.width(), rect.height()
    if w / h < ratio:
        w = h * ratio
    else:
        h = w / ratio
    return QgsRectangle(c.x() - w / 2, c.y() - h / 2, c.x() + w / 2, c.y() + h / 2)


# ------------------------------------------------------------------------------
# Fond de carte : chaîne de repli
# ------------------------------------------------------------------------------
def _sans_accent(texte):
    t = unicodedata.normalize("NFD", texte or "")
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def _visible(layer):
    n = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
    return bool(n and n.isVisible())


def _couvre(layer, rect_carte, crs_c):
    """La couche raster recouvre-t-elle l'emprise ? (par prudence : oui si on ne sait pas)"""
    try:
        ct = QgsCoordinateTransform(crs_c, crs_source(layer), QgsProject.instance())
        return layer.extent().intersects(ct.transformBoundingBox(rect_carte))
    except Exception:
        return True


def _rasters_projet():
    return [c for c in QgsProject.instance().mapLayers().values()
            if isinstance(c, QgsRasterLayer) and c.isValid()]


def trouver_ortho(rect_carte, crs_c):
    mots = mots_ortho()
    cands = [c for c in _rasters_projet()
             if any(m in _sans_accent(c.name()) for m in mots)
             and _couvre(c, rect_carte, crs_c)]
    cands.sort(key=lambda c: 0 if _visible(c) else 1)
    return cands[0] if cands else None


def trouver_wms(rect_carte, crs_c):
    """(couche, temporaire) : couche WMS/WMTS du projet, sinon flux configuré s'il répond."""
    cands = [c for c in _rasters_projet()
             if c.providerType() == "wms" and _couvre(c, rect_carte, crs_c)]
    cands.sort(key=lambda c: 0 if _visible(c) else 1)
    if cands:
        return cands[0], False
    uri = uri_flux_pdf()
    if uri:
        try:
            tmp = QgsRasterLayer(uri, "Fond WMS (fiche FF)", "wms")
            if tmp.isValid():            # interroge le service : faux si inaccessible
                return tmp, True
        except Exception as err:       # URI invalide ou service injoignable
            journaliser(f"Fond WMS indisponible : {err}")
    return None, False


class _OpaciteTemporaire:
    """Abaisse l'opacité d'un raster pendant le rendu puis la restaure (même en cas d'erreur)."""

    def __init__(self, layer, valeur):
        self.layer, self.valeur, self.ancienne = layer, valeur, None

    def __enter__(self):
        r = self.layer.renderer()
        if r is not None:
            self.ancienne = r.opacity()
            r.setOpacity(self.valeur)
        return self

    def __exit__(self, *exc):
        r = self.layer.renderer()
        if r is not None and self.ancienne is not None:
            r.setOpacity(self.ancienne)
            self.layer.triggerRepaint()   # évite un canevas figé
        return False


# ------------------------------------------------------------------------------
# Couches de rendu temporaires
# ------------------------------------------------------------------------------
def _couche_memoire(geom, crs, symbole):
    gt = geom.type()
    if gt == Qgis.GeometryType.Point:
        type_ = "MultiPoint"
    elif gt == Qgis.GeometryType.Line:
        type_ = "MultiLineString"
    else:
        type_ = "MultiPolygon"
    layer = QgsVectorLayer(type_, "tmp_ff", "memory")
    layer.setCrs(crs)
    g = QgsGeometry(geom)
    g.convertToMultiType()
    f = QgsFeature()
    f.setGeometry(g)
    layer.dataProvider().addFeatures([f])
    layer.setRenderer(QgsSingleSymbolRenderer(symbole))
    return layer


def _symbole_parcelle():
    return QgsFillSymbol.createSimple({
        "color": "230,30,30,45", "outline_color": "230,30,30,255", "outline_width": "0.8"})


def _symbole_local(geom):
    if geom.type() == Qgis.GeometryType.Point:
        return QgsMarkerSymbol.createSimple({
            "name": "circle", "color": "255,160,0,255", "size": "3.6",
            "outline_color": "255,255,255,255", "outline_width": "0.6"})
    return QgsFillSymbol.createSimple({
        "color": "255,160,0,110", "outline_color": "200,110,0,255", "outline_width": "0.6"})


def _voisines(avec_fond):
    """Copie contour seul de la couche parcelles (n'altère pas la couche du projet)."""
    for layer in couches_du_role("parcelle"):
        if layer.isSpatial():
            try:
                c = layer.clone()
                c.setLabelsEnabled(False)
                couleur = "255,255,255,255" if avec_fond else "120,120,120,255"
                c.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
                    "color": "0,0,0,0", "outline_color": couleur, "outline_width": "0.25"})))
                return [c]
            except Exception:
                return []
    return []


# ------------------------------------------------------------------------------
# Rendu de la carte
# ------------------------------------------------------------------------------
def _rendre(layers, emprise, crs, px_w, px_h):
    ms = QgsMapSettings()
    ms.setLayers(layers)
    ms.setDestinationCrs(crs)
    ms.setOutputSize(QSize(px_w, px_h))
    ms.setOutputDpi(DPI)
    ms.setExtent(emprise)
    ms.setBackgroundColor(QColor(255, 255, 255))
    ms.setTransformContext(QgsProject.instance().transformContext())
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    return job.renderedImage(), ms.scale()


def _echelle_ronde(m):
    p = 10 ** math.floor(math.log10(m))
    for k in (1, 2, 5, 10):
        if k * p >= m:
            return k * p
    return 10 * p


def _habiller_carte(img, echelle, fond_libelle, watermark):
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w, h = img.width(), img.height()

    if watermark:
        p.save()
        p.translate(w / 2, h / 2)
        p.rotate(-18)
        f = QFont("Arial")
        f.setPixelSize(max(int(w / 12), 12))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(120, 120, 120, 110))
        p.drawText(QRectF(-w / 2, -h / 4, w, h / 2), int(Qt.AlignmentFlag.AlignCenter),
                   LIBELLE_PAS_DE_FOND)
        p.restore()

    # barre d'échelle (ground_par_mm tiré de l'échelle d'impression)
    if echelle and echelle > 0:
        m_par_mm = echelle / 1000.0
        long_m = _echelle_ronde(m_par_mm * 30)
        long_px = long_m / m_par_mm * DPI / 25.4
        x0, y0 = _px(4), h - _px(6)
        p.fillRect(QRectF(x0 - _px(2), y0 - _px(6), long_px + _px(22), _px(11)),
                   QColor(255, 255, 255, 200))
        p.setPen(QPen(QColor(0, 0, 0), max(_px(0.35), 1)))
        p.drawLine(QPointF(x0, y0), QPointF(x0 + long_px, y0))
        p.drawLine(QPointF(x0, y0 - _px(1.5)), QPointF(x0, y0 + _px(1.5)))
        p.drawLine(QPointF(x0 + long_px, y0 - _px(1.5)), QPointF(x0 + long_px, y0 + _px(1.5)))
        f = QFont("Arial")
        f.setPixelSize(int(_px(3)))
        p.setFont(f)
        etiquette = f"{int(long_m)} m" if long_m < 1000 else f"{long_m / 1000:g} km"
        p.drawText(QPointF(x0, y0 - _px(2)), f"{etiquette}   (≈ 1:{int(round(echelle, -1)):,})"
                   .replace(",", "\u202f"))

    # mention du fond (bas droite)
    f = QFont("Arial")
    f.setPixelSize(int(_px(2.8)))
    p.setFont(f)
    texte = f"Fond : {fond_libelle}"
    larg = p.fontMetrics().horizontalAdvance(texte) + _px(4)
    p.fillRect(QRectF(w - larg, h - _px(6), larg, _px(6)), QColor(255, 255, 255, 200))
    p.setPen(QColor(40, 40, 40))
    p.drawText(QRectF(w - larg, h - _px(6), larg - _px(2), _px(6)),
               int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), texte)

    p.setPen(QPen(QColor(60, 60, 60), max(_px(0.3), 1)))
    p.drawRect(0, 0, w - 1, h - 1)
    p.end()


def geometries_contexte(ctx):
    """(parcelle, local, SCR) : géométries de l'entité courante reprojetées dans le SCR
    de la carte (None si absentes). Partagé par le PDF et la vue aérienne."""
    e, mode = ctx.entite(), ctx.mode
    crs_c = crs_carte()
    if mode == "parcelle":
        g_par, c_par = _geom_depuis_entite(e)
        if g_par is None:
            g_par, c_par = _geom_par_id("parcelle", "idpar", e.get("idpar"))
        g_loc = c_loc = None
    else:
        g_par, c_par = _geom_par_id("parcelle", "idpar", e.get("idpar"))
        g_loc, c_loc = _geom_depuis_entite(e)
        if g_loc is None:
            g_loc, c_loc = _geom_par_id("local", "idlocal", e.get("idlocal"))
    parcelle = vers_carte(g_par, c_par, crs_c) if g_par is not None else None
    local = vers_carte(g_loc, c_loc, crs_c) if g_loc is not None else None
    return parcelle, local, crs_c


def construire_carte(ctx):
    """Retourne (image | None, libellé du fond, avertissements, authid du SCR carte)."""
    avert = []

    # Parcelle (cadrage) et local (marqueur)
    parcelle, local, crs_c = geometries_contexte(ctx)

    if parcelle is not None:
        base = parcelle.boundingBox()
    elif local is not None:
        base = local.boundingBox()
        avert.append("Géométrie de la parcelle introuvable : cadrage de repli autour du local.")
    else:
        return None, "", ["Aucune géométrie disponible : fiche sans carte."], crs_c.authid()

    cadre = emprise_avec_marge(base, crs_c)
    ratio = min(max(cadre.width() / cadre.height(), 1.3), 2.2)
    h_mm = min(max(LARGEUR_UTILE_MM / ratio, 70), 120)
    px_w, px_h = int(_px(LARGEUR_UTILE_MM)), int(_px(h_mm))
    emprise = ajuster_ratio(cadre, px_w / px_h)

    # Fond : ortho projet -> WMS/WMTS -> rien
    fond, libelle, opacite = None, LIBELLE_PAS_DE_FOND, False
    ortho = trouver_ortho(emprise, crs_c)
    if ortho is not None:
        fond, libelle, opacite = ortho, f"{ortho.name()} (projet)", True
    else:
        wms, temporaire = trouver_wms(emprise, crs_c)
        if wms is not None:
            fond, opacite = wms, True
            libelle = "WMS/WMTS" + (" (flux configuré)" if temporaire else f" ({wms.name()})")
    if fond is None:
        avert.append("Aucune orthophoto ni flux WMS/WMTS disponible : carte sans fond.")

    # Couches (la première est dessinée au-dessus)
    couches = []
    if local is not None:
        couches.append(_couche_memoire(local, crs_c, _symbole_local(local)))
    if parcelle is not None:
        couches.append(_couche_memoire(parcelle, crs_c, _symbole_parcelle()))
    couches += _voisines(fond is not None)
    if fond is not None:
        couches.append(fond)

    if fond is not None and opacite:
        with _OpaciteTemporaire(fond, opacite_ortho()):
            img, echelle = _rendre(couches, emprise, crs_c, px_w, px_h)
    else:
        img, echelle = _rendre(couches, emprise, crs_c, px_w, px_h)

    _habiller_carte(img, echelle, libelle if fond is not None else "aucun", fond is None)
    return img, libelle, avert, crs_c.authid()


# ------------------------------------------------------------------------------
# Fiche PDF
# ------------------------------------------------------------------------------
def _doc(writer, html_txt, largeur_mm):
    d = QTextDocument()
    d.documentLayout().setPaintDevice(writer)      # polices à l'échelle du PDF
    d.setDefaultFont(QFont("Arial", 9))
    d.setTextWidth(_px(largeur_mm))
    d.setHtml(html_txt)
    return d


def _dessiner_doc(painter, doc, x_mm, y_mm):
    painter.save()
    painter.translate(_px(x_mm), _px(y_mm))
    doc.drawContents(painter)
    painter.restore()
    return doc.size().height() * 25.4 / DPI        # hauteur en mm


def _html_champs(paires):
    """Deux colonnes équilibrées : la 1re moitié à gauche, la 2e à droite."""
    moitie = (len(paires) + 1) // 2
    lignes = []
    for i in range(moitie):
        a = paires[i]
        b = paires[i + moitie] if i + moitie < len(paires) else ("", "")
        fond = "#f2f2f2" if i % 2 == 0 else "#ffffff"
        lignes.append(
            f"<tr bgcolor='{fond}'>"
            f"<td width='19%' style='color:#555'>{html.escape(a[0])}</td>"
            f"<td width='31%'><b>{html.escape(a[1])}</b></td>"
            f"<td width='19%' style='color:#555'>{html.escape(b[0])}</td>"
            f"<td width='31%'><b>{html.escape(b[1])}</b></td></tr>")
    return ("<table width='100%' cellspacing='0' cellpadding='4'>"
            + "".join(lignes) + "</table>")


def fiche_pdf(ctx, chemin):
    """Écrit la fiche PDF (A4). Retourne la liste des avertissements."""
    e = ctx.entite()
    img, fond_libelle, avert, authid = construire_carte(ctx)

    paires = []
    for lg in lignes_export(ctx.mode):
        v = valeur_ligne(e, lg)
        if v is not None:
            paires.append((lg["label"], v if v else "—"))

    if ctx.mode == "parcelle":
        titre = f"Fiche parcelle {e.get('idpar') or ''}"
    else:
        titre = f"Fiche local {e.get('idlocal') or ''}"
    sous_titre = e.premier(["idcomtxt", "idcom"]) or ""

    writer = QPdfWriter(chemin)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(DPI)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setTitle(titre)
    writer.setCreator("Fiche foncière FF (QGIS)")

    p = QPainter(writer)
    if not p.isActive():
        raise RuntimeError("Impossible d'écrire le fichier PDF.")
    try:
        x, y = PAGE_MARGE_MM, PAGE_MARGE_MM
        y += _dessiner_doc(p, _doc(writer,
            f"<div style='font-size:17pt'><b>{html.escape(titre)}</b></div>"
            f"<div style='font-size:11pt;color:#555'>{html.escape(sous_titre)}</div>",
            LARGEUR_UTILE_MM), x, y) + 4

        if img is not None:
            p.drawImage(QPointF(_px(x), _px(y)), img)
            y += img.height() * 25.4 / DPI + 1
            leg = ("Contour rouge : parcelle" +
                   (" — point/emprise orange : local (position indicative)"
                    if ctx.mode == "local" else ""))
            y += _dessiner_doc(p, _doc(writer,
                f"<div style='font-size:7pt;color:#666'>{html.escape(leg)}</div>",
                LARGEUR_UTILE_MM), x, y) + 3
        else:
            y += _dessiner_doc(p, _doc(writer,
                "<i style='color:#777'>Aucune géométrie disponible : pas de carte.</i>",
                LARGEUR_UTILE_MM), x, y) + 3

        y += _dessiner_doc(p, _doc(writer, _html_champs(paires), LARGEUR_UTILE_MM), x, y) + 4

        if proprietaires_actifs():
            noms, note = proprietaires(ctx)
            max_pro = max_proprio_pdf()
            if noms:
                corps = "".join(f"<div>{html.escape(n)}</div>" for n in noms[:max_pro])
                if len(noms) > max_pro:
                    corps += f"<div><i>… et {len(noms) - max_pro} autre(s)</i></div>"
            else:
                corps = f"<i style='color:#777'>{html.escape(note)}</i>"
            y += _dessiner_doc(p, _doc(writer,
                f"<div style='font-size:10pt'><b>Propriétaires</b></div>{corps}",
                LARGEUR_UTILE_MM), x, y) + 4

        pied = (f"Fichiers fonciers du Cerema — généré le "
                f"{datetime.date.today().strftime('%d/%m/%Y')}")
        _dessiner_doc(p, _doc(writer,
            f"<div style='font-size:7pt;color:#888'>{html.escape(pied)}</div>",
            LARGEUR_UTILE_MM), x, 287)
    finally:
        p.end()
    return avert