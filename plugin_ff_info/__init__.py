# -*- coding: utf-8 -*-
def classFactory(iface):
    from .fiche_ff import FicheFFPlugin
    return FicheFFPlugin(iface)
