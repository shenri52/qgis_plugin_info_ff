# -*- coding: utf-8 -*-
"""Logique sans interface : détection des couches FF, lecture des valeurs, jointures."""
import html

from qgis.PyQt.QtCore import QDate, QDateTime, QSettings
from qgis.core import (
    NULL, Qgis, QgsExpression, QgsFeatureRequest, QgsMessageLog, QgsProject,
    QgsVectorLayer,
)

from .ff_schema import CHAMPS_IGNORES


# ------------------------------------------------------------------------------
# Valeurs
# ------------------------------------------------------------------------------
def journaliser(message, niveau=None):
    """Écrit un message dans le journal de QGIS (onglet « Fiche Fichier Foncier »)."""
    niveau = niveau if niveau is not None else Qgis.MessageLevel.Info
    QgsMessageLog.logMessage(str(message), "Fiche Fichier Foncier", niveau)


def normaliser(nom):
    """Nom de champ / de couche simplifié pour les comparaisons."""
    return "".join(ch for ch in (nom or "").lower().strip() if ch.isalnum() or ch == "_")


def _est_null(val):
    """True si `val` est le NULL de QGIS (comparaison impossible = pas NULL)."""
    try:
        return bool(val == NULL)
    except (TypeError, ValueError):
        return False


def nettoyer(val):
    """Retourne une chaîne propre ou None si la valeur est vide / NULL."""
    if val is None or _est_null(val):
        return None
    if isinstance(val, QDateTime):
        return val.toString("dd/MM/yyyy HH:mm")
    if isinstance(val, QDate):
        return val.toString("dd/MM/yyyy")
    s = str(val).strip()
    if s == "" or s.upper() in ("NULL", "NONE", "NAN"):
        return None
    return s


def est_anonyme(valeur):
    """Reconnaît les valeurs d'anonymisation utilisées dans les Fichiers fonciers."""
    v = (valeur or "").strip().upper()
    # Dans les livraisons anonymisées du Cerema, le nom d'une personne
    # physique est remplacé par « X ». Certaines anciennes variantes utilisent XXX.
    return v == "X" or v.startswith("XXX") or "ANONYM" in v


def est_zero(valeur):
    try:
        return float(str(valeur).replace(",", ".")) == 0
    except ValueError:
        return False


def formater_nombre(s):
    try:
        x = float(s.replace(",", ".").replace("\u202f", "").replace(" ", ""))
    except ValueError:
        return s
    if x == int(x):
        return f"{int(x):,}".replace(",", "\u202f")
    return f"{x:,.2f}".replace(",", "\u202f").replace(".", ",")


class Enreg:
    """Une entité (ligne de table) avec accès insensible à la casse aux champs."""

    def __init__(self, feat, layer=None):
        self.feat = feat
        self.layer = layer
        self._reel = {}
        self._val = {}
        noms = feat.fields().names()
        for nom, val in zip(noms, feat.attributes()):
            cle = normaliser(nom)
            self._reel[cle] = nom
            self._val[cle] = nettoyer(val)

    def existe(self, champ):
        return normaliser(champ) in self._val

    def get(self, champ):
        return self._val.get(normaliser(champ))

    def premier(self, champs, ignorer_anonyme=False):
        for c in champs:
            v = self.get(c)
            if v is not None and not (ignorer_anonyme and est_anonyme(v)):
                return v
        return None

    def cles(self):
        return list(self._val.keys())

    def nom_reel(self, cle):
        return self._reel.get(cle, cle)


def evaluer_ligne(enreg, ligne, masquer_vides=True):
    """
    Calcule l'affichage d'une ligne du schéma.
    Retourne (statut, html) avec statut in {"ok", "anon", None}.
    """
    presents = [c for c in ligne["champs"] if enreg.existe(c)]
    if not presents:
        return None, None  # champ absent de la couche : on n'affiche rien

    valeurs, anonyme = [], False
    for c in presents:
        v = enreg.get(c)
        if v is None:
            continue
        if ligne["sens"] and est_anonyme(v):
            anonyme = True
            continue
        valeurs.append(v)

    # Seules les valeurs d'anonymisation (« X »…) comptent : un champ sensible simplement vide
    # (SIREN d'une personne physique, date de naissance d'une société…) n'est pas anonymisé.
    if ligne["sens"] and anonyme:
        return "anon", None

    if ligne["zv"] and masquer_vides:
        valeurs = [v for v in valeurs if not est_zero(v)]

    uniques = []
    for v in valeurs:
        if v not in uniques:
            uniques.append(v)

    if not uniques:
        if masquer_vides:
            return None, None
        return "ok", "<span style='color:gray'>—</span>"

    if ligne["mapping"] and uniques[0] in ligne["mapping"]:
        uniques[0] = f"{uniques[0]} — {ligne['mapping'][uniques[0]]}"
    if ligne["num"]:
        uniques = [formater_nombre(v) for v in uniques]

    texte = ligne["sep"].join(html.escape(v) for v in uniques)
    if ligne["unite"]:
        texte += html.escape(ligne["unite"])
    return "ok", texte


def lignes_hors_schema(enreg, connus, masquer_vides=True):
    """Champs présents dans la couche mais absents du dictionnaire."""
    lignes = []
    for cle in enreg.cles():
        if cle in connus or cle in CHAMPS_IGNORES:
            continue
        if masquer_vides and enreg.get(cle) is None:
            continue
        lignes.append({
            "label": enreg.nom_reel(cle), "champs": [cle], "unite": "", "sep": " ",
            "sens": False, "num": False, "zv": False, "mapping": None,
        })
    return lignes


# ------------------------------------------------------------------------------
# Réglages d'affichage des fiches (champs décochés = masqués)
# ------------------------------------------------------------------------------
CLE_FICHE = "plugin_ff_info/fiche"


CLE_AFFICHAGE = "plugin_ff_info/affichage"


def _booleen(valeur, defaut):
    if valeur is None or valeur == "":
        return defaut
    return str(valeur).lower() not in ("false", "0")


def masquer_vides_defaut():
    """Masquer les champs vides dans les fiches (réglage commun Parcelle / Local)."""
    return _booleen(QSettings().value(f"{CLE_AFFICHAGE}/masquer_vides", True), True)


def noms_champs_defaut():
    """Afficher les noms techniques des champs à côté des libellés."""
    return _booleen(QSettings().value(f"{CLE_AFFICHAGE}/noms_champs", False), False)


def enregistrer_affichage(masquer_vides, noms_champs):
    st = QSettings()
    st.setValue(f"{CLE_AFFICHAGE}/masquer_vides", bool(masquer_vides))
    st.setValue(f"{CLE_AFFICHAGE}/noms_champs", bool(noms_champs))


def cle_fiche(scope, titre_section, ligne):
    """Identifiant stable d'une ligne de fiche (fiche + rubrique + premier champ)."""
    return f"{scope}:{titre_section}:{ligne['champs'][0]}"


def champs_fiche_desactives(scope):
    brut = QSettings().value(f"{CLE_FICHE}/desactives_{scope}", "") or ""
    return {c for c in str(brut).split("|") if c}


def enregistrer_champs_fiche(scope, desactives):
    QSettings().setValue(f"{CLE_FICHE}/desactives_{scope}", "|".join(sorted(desactives)))


def filtrer_sections(scope, sections):
    """Retire des sections les lignes décochées dans les réglages (et les rubriques vides)."""
    off = champs_fiche_desactives(scope)
    if not off:
        return sections
    res = []
    for titre, lignes in sections:
        gardees = [lg for lg in lignes if cle_fiche(scope, titre, lg) not in off]
        if gardees:
            res.append((titre, gardees))
    return res


# ------------------------------------------------------------------------------
# Détection des couches
# ------------------------------------------------------------------------------
def role_couche(layer):
    """'parcelle', 'local', 'proprio' ou None (d'après les champs, puis le nom)."""
    if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
        return None
    champs = {normaliser(n) for n in layer.fields().names()}
    if "idprodroit" in champs or {"idprocpte", "ccodro"} <= champs:
        return "proprio"
    if "idlocal" in champs:
        return "local"
    if "idpar" in champs and ("dcntpa" in champs or "idtup" in champs):
        return "parcelle"
    nom = normaliser(layer.name())
    if "proprietaire" in nom:
        return "proprio"
    if "local" in nom and "idpar" in champs:
        return "local"
    if "parcelle" in nom and "idpar" in champs:
        return "parcelle"
    return None


def couches_du_role(role, visibles_d_abord=True):
    projet = QgsProject.instance()
    couches = [c for c in projet.mapLayers().values() if role_couche(c) == role]
    if visibles_d_abord:
        racine = projet.layerTreeRoot()

        def visible(couche):
            n = racine.findLayer(couche.id())
            return bool(n and n.isVisible())
        couches.sort(key=lambda c: 0 if visible(c) else 1)
    return couches


def _champ_reel(layer, candidats):
    carte = {normaliser(c): c for c in layer.fields().names()}
    for cand in candidats:
        if normaliser(cand) in carte:
            return carte[normaliser(cand)]
    return None


def _sans_geometrie(req):
    """Demande sans géométrie (Qgis.FeatureRequestFlag, sinon QgsFeatureRequest.Flag)."""
    drapeau = getattr(getattr(Qgis, "FeatureRequestFlag", None), "NoGeometry", None)
    if drapeau is None:
        drapeau = QgsFeatureRequest.Flag.NoGeometry
    req.setFlags(drapeau)
    return req


def chercher(couches, champs_candidats, valeurs, taille_lot=200):
    """Entités des couches dont un des champs candidats appartient à `valeurs`."""
    valeurs = [v for v in dict.fromkeys(valeurs) if v]
    if not valeurs:
        return []
    resultats, vus = [], set()
    for layer in couches:
        champ = _champ_reel(layer, champs_candidats)
        if not champ:
            continue
        col = QgsExpression.quotedColumnRef(champ)
        for i in range(0, len(valeurs), taille_lot):
            lot = valeurs[i:i + taille_lot]
            liste = ",".join(QgsExpression.quotedValue(v) for v in lot)
            req = _sans_geometrie(QgsFeatureRequest().setFilterExpression(f"{col} IN ({liste})"))
            for f in layer.getFeatures(req):
                cle = (layer.id(), f.id())
                if cle not in vus:
                    vus.add(cle)
                    resultats.append(Enreg(f, layer))
    return resultats


# ------------------------------------------------------------------------------
# Contexte d'une fiche
# ------------------------------------------------------------------------------
class Contexte:
    """Entité(s) interrogée(s) dans UNE table (parcelle ou local) + accès aux propriétaires."""

    def __init__(self, mode, entites, couches_pro):
        self.mode = mode                    # 'parcelle' ou 'local'
        self.entites = entites              # [Enreg] (plusieurs locaux possibles sous le clic)
        self.couches_pro = couches_pro
        self.index = 0
        self._cache = {}

    def entite(self):
        return self.entites[self.index]

    def droits(self):
        """Droits de propriété (table proprietaire_droit) du compte communal de l'entité."""
        if self.index not in self._cache:
            compte = self.entite().get("idprocpte")
            droits = chercher(self.couches_pro, ["idprocpte"], [compte]) if compte else []
            droits.sort(key=lambda e: (e.get("dnulp") or "", e.get("ccodro") or ""))
            self._cache[self.index] = droits
        return self._cache[self.index]


def assembler_contexte(layer, feats, role):
    entites = [Enreg(f, layer) for f in feats]
    return Contexte(role, entites, couches_du_role("proprio"))
