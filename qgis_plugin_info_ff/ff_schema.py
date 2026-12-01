# -*- coding: utf-8 -*-
"""
Classement des champs des Fichiers fonciers (Cerema, millésime 2025) par thème.

Source : https://doc-datafoncier.cerema.fr/doc/ff/
Tables : pnb10_parcelle, pb0010_local, proprietaire_droit

Chaque « ligne » affichée est décrite par R(libellé, champ1, champ2, ...) :
  - plusieurs champs sont combinés (ex. code + libellé décodé) ;
  - unite  : suffixe ajouté (ex. " m²") ;
  - sens   : champ sensible (anonymisé dans les données publiques) ;
  - zv     : un 0 est considéré comme « vide » ;
  - mapping: traduction d'un code (appliquée au premier champ).
"""


def R(label, *champs, unite="", sep=" — ", sens=False, num=False, zv=False, mapping=None):
    return {
        "label": label,
        "champs": list(champs),
        "unite": unite,
        "sep": sep,
        "sens": sens,
        "num": bool(num or unite),
        "zv": zv,
        "mapping": mapping,
    }


# Champs techniques jamais affichés
CHAMPS_IGNORES = {
    "idpk", "fid", "ogc_fid", "geom", "geometry", "geomloc", "geompar", "contour",
    "ban_geom", "geomrnb",
}

GROUPES_SUBDIVISION_FISCALE = {
    "01": "Terres", "02": "Prés", "03": "Vergers", "04": "Vignes", "05": "Bois",
    "06": "Landes", "07": "Carrières", "08": "Eaux", "09": "Jardins",
    "10": "Terrains à bâtir", "11": "Terrains d'agrément", "12": "Chemin de fer",
    "13": "Sol",
}

TYPE_PERSONNE = {"1": "Personne physique", "2": "Personne morale"}


# ==============================================================================
# PARCELLE  (pnb10_parcelle)
# ==============================================================================
_PARCELLE_SECTIONS = [
    ("Identification", [
        R("Identifiant de parcelle", "idpar"),
        R("Identifiant de l'entité (TUP)", "idtup"),
        R("Identifiant de section", "idsec"),
        R("Compte communal", "idprocpte"),
        R("Compte communal (DGFiP)", "dnupro"),
    ]),
    ("Localisation", [
        R("Commune", "idcom", "idcomtxt"),
        R("Département", "ccodep"),
        R("Identifiant du département", "iddep"),
        R("Code direction", "ccodir"),
        R("Code commune (DGFiP)", "ccocom"),
        R("Préfixe de section", "ccopre"),
        R("Section", "ccosec"),
        R("Numéro de plan", "dnupla"),
    ]),
    ("Adresse", [
        R("Adresse", "dnuvoi", "dindic", "cconvo", "dvoilib", sep=" "),
        R("Identifiant FANTOIR de la voie", "idvoie"),
        R("Code MAJIC de la voie", "ccovoi"),
        R("Code RIVOLI de la voie", "ccoriv"),
    ]),
    ("Contenance et caractéristiques", [
        R("Contenance cadastrale", "dcntpa", unite=" m²"),
        R("Caractère urbain", "gurbpa"),
        R("Parcelle non figurée au plan", "gparnf"),
        R("Parcelle référençant un bâtiment", "gparbat"),
        R("Indicateur d'arpentage", "ccoarp"),
        R("Appartenance à un lot de pdl (copropriété)", "gpdl"),
        R("Numéro d'ordre de la pdl", "dnupdl"),
        R("Référence au Livre Foncier (Alsace-Moselle)", "dreflf"),
        R("Parcelle vectorisée", "vecteur"),
        R("Source de la géométrie", "source_geo"),
    ]),
    ("Parcelle de référence", [
        R("Identifiant de parcelle de référence", "idparref"),
        R("Identifiant de section de référence", "idsecref"),
        R("Préfixe de la parcelle de référence", "cprsecr"),
        R("Section de la parcelle de référence", "ccosecr"),
        R("Numéro de plan de la parcelle de référence", "dnuplar"),
    ]),
    ("Filiation (parcelle mère)", [
        R("Type de filiation", "type", "typetxt"),
        R("Identifiant de la parcelle mère", "idparm"),
        R("Commune de la parcelle mère", "ccocomm"),
        R("Préfixe de la parcelle mère", "ccoprem"),
        R("Section de la parcelle mère", "ccosecm"),
        R("Numéro de plan de la parcelle mère", "dnuplam"),
        R("Numéro de parcelle primitive", "dparpi"),
    ]),
    ("Mutation", [
        R("Date de mutation (valide)", "jdatatv"),
        R("Date de mutation (brute DGFiP)", "jdatat"),
        R("Année de mutation", "jdatatan"),
    ]),
    ("Gestion fiscale", [
        R("Code du CDIF", "ccocif"),
        R("Service gestionnaire de la taxe foncière (SAGES)", "assieft"),
        R("Service de recouvrement (codique)", "codique"),
        R("Trésorerie", "ccpper"),
        R("Code IFP", "ccoifp"),
    ]),
]

def _pick(sections, *titres):
    return [sec for sec in sections if sec[0] in titres]


PARCELLE_ONGLETS = [
    ("Parcelle", _pick(_PARCELLE_SECTIONS, "Identification", "Localisation", "Adresse",
                       "Contenance et caractéristiques")),
]

# Rubriques regroupées dans l'onglet « Autres » (dont la gestion fiscale), avant les champs hors dictionnaire.
PARCELLE_ONGLETS_AUTRES = _pick(
    _PARCELLE_SECTIONS,
    "Parcelle de référence",
    "Filiation (parcelle mère)",
    "Mutation",
    "Gestion fiscale",
)

# ==============================================================================
# OCCUPATION DU SOL / SUBDIVISIONS FISCALES (champs « suf » de pnb10_parcelle)
# ==============================================================================
OCCUPATION_SECTIONS = [
    ("Synthèse", [
        R("Nombre de subdivisions fiscales", "nsuf"),
        R("Surface totale des subdivisions fiscales", "ssuf", unite=" m²"),
        R("Groupe de subdivision fiscal dominant", "cgrnumd", "cgrnumdtxt"),
        R("Surface du groupe dominant", "dcntsfd", unite=" m²"),
    ]),
    ("Artificialisé / naturel", [
        R("Surface artificialisée", "dcntarti", unite=" m²"),
        R("Surface NAF (naturel, agricole, forestier)", "dcntnaf", unite=" m²"),
        R("Surface des chemins de remembrement", "schemrem", unite=" m²"),
    ]),
    ("Surface par groupe de subdivision fiscale", [
        R(f"{code} — {lib}", f"dcnt{code}", unite=" m²", zv=True)
        for code, lib in GROUPES_SUBDIVISION_FISCALE.items()
    ]),
]

# ==============================================================================
# BÂTI — synthèse agrégée à la parcelle (pnb10_parcelle)
# ==============================================================================
BATI_PARCELLE_SECTIONS = [
    ("Bâtiments et locaux", [
        R("Nombre de bâtiments", "nbat"),
        R("Nombre de locaux", "nlocal"),
        R("Locaux commerciaux ou industriels", "nloccom"),
        R("… dont en rez-de-chaussée", "nloccomrdc"),
        R("Locaux d'activité tertiaire", "nloccomter"),
        R("… tertiaire sans dépendances", "ncomtersd"),
        R("… dépendances tertiaires", "ncomterdep"),
        R("Locaux d'activité secondaire (industrie)", "nloccomsec"),
        R("Locaux de type dépendance", "nlocdep"),
        R("Locaux avec au moins un bureau", "nlocburx"),
        R("Type de local dominant", "tlocdomin"),
        R("Type de partie d'évaluation dominant (en surface)", "tpevdom_s"),
        R("Parties principales d'habitation", "npevph"),
        R("Parties d'évaluation dépendances", "npevd"),
        R("Parties d'évaluation professionnelles", "npevp"),
    ]),
    ("Logements", [
        R("Logements d'habitation", "nlogh"),
        R("… maisons", "nloghmais"),
        R("… appartements", "nloghappt"),
        R("… vacants", "nloghvac"),
        R("… vacants depuis plus de 2 ans", "nloghvac2a"),
        R("… vacants depuis plus de 5 ans", "nloghvac5a"),
        R("… meublés", "nloghmeu"),
        R("… en location", "nloghloue"),
        R("… occupés par le propriétaire", "nloghpp"),
        R("… occupés à titre gratuit ou bail rural", "nloghautre"),
        R("… considérés comme autre que habitation", "nloghnonh"),
        R("… au confort médiocre", "nmediocre"),
        R("… logements sociaux (repérés par exonération)", "nloghlls"),
    ]),
    ("Surfaces", [
        R("Surface des pièces d'habitation", "stoth", unite=" m²"),
        R("Dépendances incorporées à l'habitation", "stotdsueic", unite=" m²"),
        R("Surface des dépendances", "stotd", unite=" m²"),
        R("Parties principales professionnelles", "sprincp", unite=" m²"),
        R("Parties secondaires couvertes pro.", "ssecp", unite=" m²"),
        R("Parties secondaires non couvertes pro.", "ssecncp", unite=" m²"),
        R("Stationnements couverts pro.", "sparkp", unite=" m²"),
        R("Stationnements non couverts pro.", "sparkncp", unite=" m²"),
        R("Surface totale des parties d'évaluation", "slocal", unite=" m²"),
    ]),
    ("Époque de construction", [
        R("Local le plus ancien", "jannatmin"),
        R("Local le plus récent", "jannatmax"),
        R("Logement le plus ancien", "jannatminh"),
        R("Logement le plus récent", "jannatmaxh"),
        R("Année minimale d'immobilisation", "janbilmin"),
    ]),
    ("Copropriété", [
        R("Nombre de lots de copropriété", "nlot"),
        R("Propriété divisée en lots multi-parcellaires", "pdlmp"),
        R("Type de pdl (copropriété)", "ctpdl"),
        R("Type de copropriété(s) sur la parcelle", "typecopro2"),
    ]),
    ("Bâtiments RNB", [
        R("Nombre d'identifiants RNB", "rnb_n"),
        R("Emprise totale des bâtiments", "rnb_emp", unite=" m²"),
        R("Identifiants RNB", "rnb_id_l"),
    ]),
]

# ==============================================================================
# PROPRIÉTAIRES — synthèse agrégée à la parcelle (pnb10_parcelle)
# ==============================================================================
PROPRIO_PARCELLE_SECTIONS = [
    ("Comptes et droits", [
        R("Comptes propriétaire différents (parcelle et locaux)", "ncp"),
        R("Droits de propriété", "ndroit"),
        R("… en indivision", "ndroitindi"),
        R("… de type « propriétaire »", "ndroitpro"),
        R("… de type « gestionnaire »", "ndroitges"),
    ]),
    ("Classification globale", [
        R("Niveau 2", "catpro2", "catpro2txt"),
        R("Niveau 3", "catpro3"),
        R("Propriétaires uniquement (niveau 2)", "catpropro2"),
        R("Gestionnaires uniquement (niveau 2)", "catproges2"),
    ]),
    ("Localisation du propriétaire", [
        R("Localisation généralisée (taxe foncière)", "locprop", "locproptxt"),
    ]),
]

# ==============================================================================
# PROPRIÉTAIRES — détail d'un droit (proprietaire_droit), en sous-onglets
# ==============================================================================
PROPRIO_ONGLETS = [
    ("Identité", [
        ("Personne", [
            R("Dénomination", "ddenom", sens=True),
            R("Type de personne", "gtoper", mapping=TYPE_PERSONNE),
            R("Qualité", "ccoqua", "dqualp"),
            R("Nom d'usage", "dnomus", sens=True),
            R("Prénom d'usage", "dprnus", sens=True),
            R("Nom de naissance", "dnomlp", sens=True),
            R("Prénoms", "dprnlp", sens=True),
            R("Date de naissance", "jdatnss", sens=True),
            R("Lieu de naissance", "dldnss", sens=True),
        ]),
        ("Personne morale", [
            R("SIREN", "dsiren", sens=True),
            R("Sigle", "dsglpm"),
            R("Forme juridique", "dformjur", "dforme"),
            R("Nature de la personne morale", "dnatpr", "dnatprtxt"),
            R("Groupe de personne morale", "ccogrm", "ccogrmtxt"),
        ]),
        ("Agriculture", [
            R("Jeune agriculteur", "topja"),
            R("Date d'installation jeune agriculteur", "datja"),
        ]),
    ]),
    ("Droit", [
        ("Droit de propriété", [
            R("Droit réel ou particulier", "ccodro", "ccodrotxt"),
            R("Type de droit", "typedroit"),
            R("Démembrement / indivision", "ccodem", "ccodemtxt"),
            R("Destinataire de l'avis d'imposition", "gdesip"),
        ]),
        ("Identifiants", [
            R("Identifiant du droit", "idprodroit"),
            R("Compte communal", "idprocpte"),
            R("Identifiant de personne (MAJIC3)", "idpersonne"),
            R("Compte communal (DGFiP)", "dnupro"),
            R("Numéro de libellé partiel", "dnulp"),
            R("Numéro de personne dans le CDIF", "dnuper"),
        ]),
    ]),
    ("Adresse et administratif", [
        ("Adresse postale du propriétaire", [
            R("Adresse (lignes 3 à 6)", "dlign3", "dlign4", "dlign5", "dlign6",
              sep="<br>", sens=True),
            R("Numéro de voirie", "dnvoiri"),
            R("Indice de répétition", "dindic"),
            R("Code postal", "ccopos"),
            R("Pays étranger / TOM", "ccopay"),
            R("Types des lignes d'adresse", "gtyp3", "gtyp4", "gtyp5", "gtyp6", sep=" / "),
        ]),
        ("Codes de l'adresse", [
            R("Département de l'adresse", "ccodep1a2"),
            R("Direction de l'adresse", "ccodira"),
            R("Commune de l'adresse", "ccocomadr"),
            R("Code MAJIC de la voie", "ccovoi"),
            R("Code RIVOLI de la voie", "ccoriv"),
        ]),
        ("Rattachement administratif", [
            R("Commune", "idcom", "idcomtxt"),
            R("Département", "ccodep"),
            R("Direction", "ccodir"),
            R("Code commune (DGFiP)", "ccocom"),
            R("Code du CDIF", "ccocif"),
            R("Identifiant FANTOIR de la voie", "idvoie"),
        ]),
    ]),
    ("Classification", [
        ("Classification de la personne morale", [
            R("Niveau 2", "catpro2", "catpro2txt"),
            R("Niveau 3", "catpro3", "catpro3txt"),
        ]),
        ("Localisation", [
            R("Localisation généralisée du propriétaire", "locprop", "locproptxt"),
        ]),
    ]),
]

# ==============================================================================
# BÂTI / LOCAUX — détail d'un local (pb0010_local), en sous-onglets
# ==============================================================================
LOCAL_ONGLETS = [
    ("Local", [
        ("Identification", [
            R("Identifiant du local", "idlocal"),
            R("Identifiant du bâtiment", "idbat"),
            R("Identifiant de parcelle", "idpar"),
            R("Identifiant de l'entité (TUP)", "idtup"),
            R("Identifiant de section", "idsec"),
            R("Numéro invariant", "invar", "cleinvar", sep=" "),
            R("Compte communal", "idprocpte"),
            R("Compte communal (DGFiP)", "dnupro"),
            R("Compte communal de fonctionnaire logé", "dnufnl"),
        ]),
        ("Position dans le bâtiment", [
            R("Lettre de bâtiment", "dnubat"),
            R("Numéro d'entrée", "descc"),
            R("Niveau (étage)", "dniv"),
            R("Numéro de local", "dpor"),
        ]),
        ("Localisation", [
            R("Commune", "idcom", "idcomtxt"),
            R("Département", "ccodep"),
            R("Identifiant du département", "iddep"),
            R("Code direction", "ccodir"),
            R("Code commune (DGFiP)", "ccocom"),
            R("Préfixe de section", "ccopre"),
            R("Section", "ccosec"),
            R("Numéro de plan", "dnupla"),
        ]),
        ("Adresse", [
            R("Adresse", "dnvoiri", "dindic", "dvoilib", sep=" "),
            R("Identifiant FANTOIR de la voie", "idvoie"),
            R("Code MAJIC de la voie", "ccovoi"),
            R("Code RIVOLI de la voie", "ccoriv"),
        ]),
    ]),
    ("Nature et occupation", [
        ("Nature du local", [
            R("Type de local", "dteloc", "dteloctxt"),
            R("Typologie", "typeloc"),
            R("Nature du local (DGFiP)", "cconlc", "cconlctxt"),
            R("Construction particulière", "ccoplc", "ccoplctxt"),
            R("Code évaluation", "ccoeva", "ccoevatxt"),
            R("Local de Poste / France Télécom", "postel"),
            R("Local appartenant à un HLM ou une SEM", "hlmsem"),
            R("Logement social (repéré par exonération)", "loghlls"),
        ]),
        ("Occupation", [
            R("Nature d'occupation", "dnatlc"),
            R("Code occupation (redressé LOVAC)", "ccthp"),
            R("Code occupation (brut)", "ccthp_brut"),
            R("Résidence principale / secondaire (probabilité)", "rppo_rs"),
        ]),
        ("Activité (locaux professionnels)", [
            R("Code NAF", "cconac", "cconactxt"),
            R("Catégorie d'activité", "typeact"),
            R("Présence de bureaux (Île-de-France)", "fburx"),
        ]),
    ]),
    ("Habitation et pièces", [
        ("Logement", [
            R("Logement d'habitation", "logh"),
            R("Maison", "loghmais"),
            R("Appartement", "loghappt"),
        ]),
        ("Vacance", [
            R("Logement vacant", "loghvac"),
            R("Vacant depuis plus de 2 ans", "loghvac2a"),
            R("Vacant depuis plus de 5 ans", "loghvac5a"),
            R("Début de vacance", "loghvacdeb"),
        ]),
        ("Pièces", [
            R("Pièces (hors annexes, sens logement social)", "npiece_soc"),
            R("Pièces (structure du local)", "npiece_ff"),
            R("Pièces (sens INSEE)", "npiece_i"),
            R("Pièces (sens promoteurs)", "npiece_p2"),
        ]),
        ("Annexes", [
            R("Annexes (cave, grenier, cellier…)", "nbannexe"),
            R("Garages / parkings", "nbgarpark"),
            R("Agrément (serre…)", "nbagrement"),
            R("Terrasses", "nbterrasse"),
            R("Piscines", "nbpiscine"),
        ]),
    ]),
    ("Surfaces", [
        ("Habitation", [
            R("Surface des pièces d'habitation", "stoth", unite=" m²"),
            R("Dépendances incorporées à l'habitation", "stotdsueic", unite=" m²"),
            R("Parties principales d'habitation", "npevph"),
        ]),
        ("Dépendances", [
            R("Surface des dépendances non intégrées", "stotd", unite=" m²"),
            R("Nombre de dépendances non intégrées", "npevd"),
        ]),
        ("Professionnel", [
            R("Parties principales", "sprincp", unite=" m²"),
            R("Parties secondaires couvertes", "ssecp", unite=" m²"),
            R("Parties secondaires non couvertes", "ssecncp", unite=" m²"),
            R("Stationnements couverts", "sparkp", unite=" m²"),
            R("Stationnements non couverts", "sparkncp", unite=" m²"),
            R("Parties d'évaluation professionnelles", "npevp"),
        ]),
        ("Total", [
            R("Surface totale des parties d'évaluation", "slocal", unite=" m²"),
            R("Nombre de parties d'évaluation", "npevtot"),
        ]),
    ]),
    ("Construction", [
        ("Époque", [
            R("Année de construction (harmonisée)", "jannath"),
            R("Année de construction (DGFiP)", "jannat"),
            R("Année minimale d'immobilisation", "janbilmin"),
        ]),
        ("Niveaux", [
            R("Nombre de niveaux de la construction", "dnbniv"),
            R("Nombre d'étages", "nbetagemax"),
            R("Niveaux de sous-sol", "nbnivssol"),
        ]),
    ]),
    ("Fiscalité et mutation", [
        ("Mutation", [
            R("Date de mutation (valide)", "jdatatv"),
            R("Date de mutation (brute DGFiP)", "jdatat"),
            R("Année de mutation", "jdatatan"),
            R("Mutation de propriétaire", "cchpr"),
        ]),
        ("Valeur locative", [
            R("Valeur locative totale retenue", "dvltrt"),
            R("Valeur locative de la partie d'évaluation (valeur de l'année)", "dvlpera"),
            R("Local révisé", "toprev"),
            R("Code IFP", "ccoifp"),
        ]),
        ("Changement d'évaluation", [
            R("Nature du changement", "dnatcg"),
            R("Date du changement", "jdatcgl"),
        ]),
        ("Loi de 1948", [
            R("Catégorie", "cc48lc"),
            R("Loyer en valeur de l'année", "dloy48a"),
            R("Imposé au loyer ou à la VL", "top48a"),
        ]),
        ("Ordures ménagères", [
            R("Zone de ramassage", "gtauom"),
            R("Pourcentage de réduction", "dcomrd"),
            R("Indicateur d'imposition OM", "gimtom"),
        ]),
        ("Exonération HLM zone sensible", [
            R("Code d'exonération", "cbtabt"),
            R("Année de début", "jdbabt"),
            R("Année de fin", "jrtabt"),
        ]),
        ("Service gestionnaire", [
            R("Code du CDIF", "ccocif"),
            R("Service gestionnaire (SAGES)", "assieft"),
            R("Trésorerie", "ccpper"),
            R("Service de recouvrement (codique)", "codique"),
        ]),
    ]),
    ("Copropriété", [
        ("Copropriété", [
            R("Appartenance à un lot de pdl", "gpdl"),
            R("Type de pdl (copropriété)", "ctpdl"),
        ]),
    ]),
    ("Géocodage et RNB", [
        ("Géométrie", [
            R("Source de la géométrie", "source_geo"),
            R("Parcelle vectorisée", "vecteur"),
        ]),
        ("BAN", [
            R("Identifiant BAN", "ban_id"),
            R("Code postal BAN", "ban_cp"),
            R("Type de géocodage", "ban_type"),
            R("Score du géocodage", "ban_score"),
            R("Distance localisant / BAN", "dis_ban_ff", unite=" m"),
        ]),
        ("RNB", [
            R("Identifiant du bâtiment RNB", "rnb_id"),
            R("Score de l'appariement RNB", "rnb_id_score"),
        ]),
    ]),
]


def champs_de(sections_ou_onglets):
    """Ensemble des champs (normalisés en minuscules) cités dans un schéma."""
    res = set()
    for elt in sections_ou_onglets:
        contenu = elt[1]
        if contenu and isinstance(contenu[0], dict):          # (titre, [lignes])
            for lg in contenu:
                res.update(c.lower() for c in lg["champs"])
        else:                                                  # (onglet, [sections])
            for _titre, lignes in contenu:
                for lg in lignes:
                    res.update(c.lower() for c in lg["champs"])
    return res


CHAMPS_PARCELLE = champs_de(
    PARCELLE_ONGLETS + PARCELLE_ONGLETS_AUTRES + OCCUPATION_SECTIONS
    + BATI_PARCELLE_SECTIONS + PROPRIO_PARCELLE_SECTIONS
)
CHAMPS_LOCAL = champs_de(LOCAL_ONGLETS) | champs_de(PROPRIO_PARCELLE_SECTIONS)
CHAMPS_PROPRIO = champs_de(PROPRIO_ONGLETS)

# ==============================================================================
# CHAMPS PERSONNALISABLES DES FICHES (onglet « Réglages »)
# Pour chaque fiche : liste de (titre d'onglet affiché dans les réglages, [(rubrique, [lignes])]).
# ==============================================================================
FICHE_REGLABLES = {
    "parcelle": [
        ("Onglet Parcelle", PARCELLE_ONGLETS[0][1]),
        ("Onglet Bâti", BATI_PARCELLE_SECTIONS),
        ("Onglet Occupation du sol", OCCUPATION_SECTIONS),
        ("Onglet Autres", PARCELLE_ONGLETS_AUTRES),
    ],
    "local": [(f"Onglet {nom}", sections) for nom, sections in LOCAL_ONGLETS],
    "proprio": [("Synthèse (résumé affiché dans l'onglet Propriétaires)", PROPRIO_PARCELLE_SECTIONS)]
    + [(f"Détail d'un droit — {nom}", sections) for nom, sections in PROPRIO_ONGLETS],
}

# ==============================================================================
# SORTIES PRÉDÉFINIES (export CSV léger + fiche PDF) — 15 champs chacune
# ==============================================================================
EXPORT_PARCELLE = [
    R("Identifiant de parcelle", "idpar"),
    R("Commune", "idcom", "idcomtxt"),
    R("Section", "ccosec"),
    R("Numéro de plan", "dnupla"),
    R("Adresse", "dnuvoi", "dindic", "cconvo", "dvoilib", sep=" "),
    R("Contenance cadastrale", "dcntpa", unite=" m²"),
    R("Nombre de bâtiments", "nbat"),
    R("Nombre de locaux", "nlocal"),
    R("Logements d'habitation", "nlogh"),
    R("Année de construction la plus ancienne", "jannatmin"),
    R("Date de dernière mutation", "jdatatv"),
]

EXPORT_LOCAL = [
    R("Identifiant du local", "idlocal"),
    R("Numéro invariant", "invar", "cleinvar", sep=" "),
    R("Identifiant de parcelle", "idpar"),
    R("Commune", "idcom", "idcomtxt"),
    R("Adresse", "dnvoiri", "dindic", "dvoilib", sep=" "),
    R("Numéro de local", "dpor"),
    R("Type de local", "dteloc", "dteloctxt"),
    R("Nature du local (DGFiP)", "cconlc", "cconlctxt"),
    R("Code occupation", "ccthp"),
    R("Surface des pièces d'habitation", "stoth", unite=" m²"),
    R("Pièces (structure du local)", "npiece_ff"),
    R("Année de construction", "jannath"),
]

EXPORTS = {"parcelle": EXPORT_PARCELLE, "local": EXPORT_LOCAL}
