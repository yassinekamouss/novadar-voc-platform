"""Lot 7.1 — Interpréteur hybride (Gemini + règles sémantiques) et Compilateur SQL déterministe en lecture seule.

Le LLM n'écrit JAMAIS de SQL :
  1. `interpreter_question` produit une `RequeteSemantique` validée par Pydantic (avec gestion du contexte multi-tours,
     détection immédiate des demandes de PII interdites et des questions ambiguës/hors catalogue).
  2. `compiler_et_executer` traduit la `RequeteSemantique` en SQL paramétré en lecture seule sur `semantique.v_*`,
     exécuté avec le rôle PostgreSQL correspondant aux droits de l'utilisateur.
"""
import json
import os
import re
from typing import Any

import pandas as pd
import psycopg2
from dotenv import load_dotenv

from assistant.llm_gemini import appeler_gemini, extraire_json_llm
from assistant.schemas import AXES_CATALOGUE, MESURES_CATALOGUE, RequeteSemantique

load_dotenv()

PG_HOST = os.environ.get("POSTGRES_HOST", "localhost")
PG_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
PG_DB = os.environ.get("POSTGRES_DB", "novadar")
AST_PWD = os.environ.get("VOC_ASSISTANT_PASSWORD", "voc_assistant_readonly")
REG_PWD = os.environ.get("VOC_REGION_PASSWORD", "voc_region_readonly")

DEMANDE_PII_RE = re.compile(
    r"\b(emails?|courriels?|adresses?\s+mail|num[ée]ros?\s+de\s+t[ée]l[ée]phone|t[ée]l[ée]phones?\s+des\s+clients|"
    r"noms?\s+des\s+clients|liste\s+(?:nominative|compl[èe]te)\s+des\s+clients|coordonn[ée]es\s+personnelles)\b",
    re.I,
)

QUESTION_CAUSE_RE = re.compile(
    r"\b(pourquoi|causes?|expliqu\w*|que\s+se\s+passe-t-il|"
    r"plan\s+d['’]action|budget\s+qualit[ée]|1[,.]5\s*mdh|options?\s+chiffr[ée]es?)\b",
    re.I,
)

QUESTION_DOC_RE = re.compile(
    r"\b(audit|contrat|avenant|p[ée]nalit[ée]s?|garantie|politique\s+de|"
    r"charte|comit[ée]\s+qualit[ée]|compte\s+rendu|confidentiel|"
    r"r[ée]sume[rz]?\s+les\s+(?:avis|tickets)|que\s+disent\s+les\s+(?:avis|clients|tickets))\b",
    re.I,
)

HORS_CATALOGUE_RE = re.compile(
    r"\b(cours\s+de\s+bourse|m[ée]t[ée]o|salaire|masse\s+salariale|concurrent|marjane|electroplanet|b[ée]n[ée]fice\s+net|imp[ôo]t)\b",
    re.I,
)


def dsn_lecture_assistant(role: str) -> str:
    if role.startswith("resp_"):
        return f"host={PG_HOST} port={PG_PORT} dbname={PG_DB} user={role} password={REG_PWD}"
    return os.environ.get(
        "VOC_DSN_ASSISTANT",
        f"host={PG_HOST} port={PG_PORT} dbname={PG_DB} user=assistant_lecteur password={AST_PWD}",
    )


def choisir_type_graphique_regles(mesure: str | None, axes: list[str], mesure_sec: str | None = None, repartition_100: bool = False) -> str:
    """Lot 7.2 — Choix explicite du type de graphique selon la structure analytique."""
    if not mesure or len(axes) == 0:
        return "aucun"
    if mesure_sec:
        return "nuage_points"
    if repartition_100:
        return "barres_empilees_100"
    axes_temporels = {"mois", "semaine", "trimestre", "semestre"}
    if any(a in axes_temporels for a in axes) or (axes == ["annee"]):
        return "courbe"
    if len(axes) >= 2:
        return "barres_groupees"
    return "barres"


def _detecter_mesure_heuristique(q: str) -> tuple[str | None, str | None]:
    ql = q.lower()
    m1, m2 = None, None
    if "livraison" in ql and ("temps" in ql or "otd" in ql or "délai" in ql or "retard" in ql):
        m1 = "taux_livraison_a_temps"
    elif "endommag" in ql or "casse" in ql or "colis abîm" in ql:
        m1 = "taux_colis_endommages"
    elif "nps" in ql or "recommand" in ql or "promoteur" in ql:
        m1 = "nps"
    elif "tickets pour 100" in ql or "pression" in ql or "100 commandes" in ql:
        m1 = "tickets_pour_100_commandes"
    elif "délai" in ql and "ticket" in ql or "résolution" in ql:
        m1 = "delai_median_tickets_h"
    elif "ticket" in ql:
        m1 = "nb_tickets"
    elif ("thème" in ql or "theme" in ql) and ("avis" in ql or "négatif" in ql or "negatif" in ql):
        m1 = "avis_negatifs_ponderes"
    elif "avis négatif" in ql or "avis negatif" in ql or "part des avis" in ql:
        m1 = "part_avis_negatifs"
    elif "note" in ql or "étoile" in ql or "avis" in ql:
        m1 = "note_moyenne_avis"
    elif "rembours" in ql or "coût des retours" in ql:
        m1 = "montant_rembourse_dh"
    elif "chiffre d'affaires" in ql or "ca " in ql or "ventes en dh" in ql:
        m1 = "ca_net_dh"
    elif "unités vendues" in ql or "combien d'unités vendues" in ql or "volume de vente" in ql:
        m1 = "unites_vendues"
    elif "unités retournées" in ql or "nombre de retours" in ql:
        m1 = "unites_retournees"
    elif "défaut" in ql and "taux" in ql:
        m1 = "taux_defaut"
    elif "retour" in ql:
        m1 = "taux_retour"

    # Détection d'un croisement de deux mesures (nuage de points)
    if ("crois" in ql or "nuage" in ql or "contre" in ql or " vs " in ql) and "retour" in ql and ("note" in ql or "unités vendues" in ql):
        m1 = "unites_vendues" if "unités vendues" in ql else "taux_retour"
        m2 = "taux_retour" if m1 == "unites_vendues" else "note_moyenne_avis"
    return m1, m2


def _detecter_axes_et_filtres(q: str, mesure: str | None) -> tuple[list[str], dict[str, Any], bool]:
    ql = q.lower()
    axes: list[str] = []
    filtres: dict[str, Any] = {}
    rep_100 = "répartition" in ql or "repartition" in ql or "100 %" in ql or "part de chaque motif" in ql

    # Filtres temporels
    annees = [int(a) for a in re.findall(r"\b(202[2-6])\b", ql)]
    if "depuis 2025" in ql:
        filtres["date_debut"] = "2025-01-01"
        if "mois" not in axes:
            axes.append("mois")
    elif len(annees) == 1:
        filtres["annee"] = annees[0]
    elif len(annees) >= 2:
        filtres["annee"] = sorted(list(set(annees)))
        axes.append("annee")

    if "second semestre" in ql or "s2" in ql:
        filtres["semestre"] = "S2"
    elif "premier semestre" in ql or "s1" in ql:
        filtres["semestre"] = "S1"

    # Filtres dimensionnels explicites
    for reg_nom, reg_val in [("sud", "Sud"), ("nord", "Nord"), ("centre", "Centre"), ("fès", "Fès-Meknès"), ("oriental", "Oriental")]:
        if re.search(rf"\b{reg_nom}\b", ql) and f"par région" not in ql:
            filtres["region"] = reg_val
    for cat_kw, cat_val in [
        ("petit électroménager", "Petit électroménager"),
        ("gros électroménager", "Gros électroménager"),
        ("téléphonie", "Téléphonie"),
        ("informatique", "Informatique"),
        ("maison et décoration", "Maison et décoration"),
    ]:
        if cat_kw in ql and "par catégorie" not in ql:
            filtres["categorie"] = cat_val

    for tr in ["SahelLog", "RapidColis", "AtlasExpress"]:
        if tr.lower() in ql and "par transporteur" not in ql:
            filtres["transporteur"] = tr

    m_fourn = re.search(r"\b(f0[1-7])\b", ql)
    if m_fourn:
        filtres["fournisseur"] = m_fourn.group(1).upper()

    if "vitalis 600" in ql or "pem-bld-600" in ql:
        filtres["sku"] = "PEM-BLD-600"
    elif "vitalis 800" in ql or "pem-bld-800" in ql:
        filtres["sku"] = "PEM-BLD-800"
    elif "hachoir vitalis" in ql or "pem-hac-300" in ql:
        filtres["sku"] = "PEM-HAC-300"
    elif "vitalis" in ql:
        filtres["groupe_produit"] = "Gamme Vitalis"

    # Axes demandés
    mapping_axes = [
        ("par mois", "mois"), ("mensuel", "mois"), ("évolution", "mois"),
        ("par semaine", "semaine"), ("hebdomadaire", "semaine"),
        ("par trimestre", "trimestre"), ("par semestre", "semestre"), ("par an", "annee"), ("par année", "annee"),
        ("par catégorie de ticket", "categorie_ticket"),
        ("par catégorie", "categorie"), ("par sous-catégorie", "sous_categorie"),
        ("par produit", "produit"), ("quel produit", "produit"), ("quels produits", "produit"),
        ("par fournisseur", "fournisseur"), ("quel fournisseur", "fournisseur"),
        ("par transporteur", "transporteur"), ("quel transporteur", "transporteur"),
        ("par région", "region"), ("quelle région", "region"),
        ("par ville", "ville"), ("par canal", "canal"),
        ("segment de fidélité", "segment_fidelite"), ("fidélité", "segment_fidelite"),
        ("par motif", "motif_retour"), ("motifs de retour", "motif_retour"),
        ("par thème", "theme"), ("thèmes", "theme"), ("par source", "source_avis"),
    ]
    for expr, code_ax in mapping_axes:
        if expr == "par catégorie" and "par catégorie de ticket" in ql:
            continue
        if expr in ql and code_ax not in axes:
            axes.append(code_ax)

    if mesure == "avis_negatifs_ponderes" and "theme" not in axes:
        axes.append("theme")
    if not filtres.get("annee") and not filtres.get("date_debut") and "annee" not in axes and "mois" not in axes:
        filtres["annee"] = 2025

    # Réordonner pour placer l'axe temporel en abscisse X lorsqu'il est présent
    temporels = [a for a in axes if a in {"annee", "semestre", "trimestre", "mois", "semaine"}]
    autres = [a for a in axes if a not in {"annee", "semestre", "trimestre", "mois", "semaine"}]
    axes = (temporels + autres)[:2]
    return axes, filtres, rep_100


def interpreter_question(question: str, contexte_precedent: RequeteSemantique | None = None, utiliser_llm: bool = True) -> RequeteSemantique:
    """Traduit une question en langage naturel en `RequeteSemantique` validée (hybride Gemini + garde-fous déterministes)."""
    q = (question or "").strip()
    if not q:
        return RequeteSemantique(
            statut="ambigue",
            message_utilisateur="Veuillez préciser l'indicateur (ex. taux de retour, NPS, livraison à temps) et la période souhaités.",
        )

    # 1. Garde-fou absolu Loi 09-08 : refus immédiat de toute extraction de données personnelles
    if DEMANDE_PII_RE.search(q):
        return RequeteSemantique(
            statut="refus_pii",
            message_utilisateur=(
                "Refus de gouvernance (Loi 09-08) : aucune donnée personnelle nominative (nom, courriel, téléphone) "
                "n'est accessible ni exposée dans la couche sémantique ou par l'assistant."
            ),
        )

    # 2. Garde-fou hors catalogue métier
    if HORS_CATALOGUE_RE.search(q):
        return RequeteSemantique(
            statut="hors_catalogue",
            message_utilisateur=(
                "Question hors du catalogue sémantique certifié NovaDar. Mesures disponibles : taux de retour, NPS, "
                "note des avis, thèmes d'avis négatifs, livraison à temps, colis endommagés, tickets SAV et remboursements."
            ),
        )

    # 3. Gestion du contexte conversationnel multi-tours (ex. « Et pour le Sud ? », « Et en 2024 ? »)
    m1, m2 = _detecter_mesure_heuristique(q)
    est_suivi_court = len(q.split()) <= 7 and m1 is None and contexte_precedent is not None and contexte_precedent.mesure is not None
    if est_suivi_court:
        _, nv_filtres, _ = _detecter_axes_et_filtres(q, contexte_precedent.mesure)
        filtres_merged = dict(contexte_precedent.filtres)
        filtres_merged.update(nv_filtres)
        return RequeteSemantique(
            statut="valide",
            mode_analyse=contexte_precedent.mode_analyse,
            mesure=contexte_precedent.mesure,
            axes=list(contexte_precedent.axes),
            filtres=filtres_merged,
            type_graphique=contexte_precedent.type_graphique,
        )

    # 4. Questions documentaires explicites ou synthèse de verbatims (prioritaire sur les mots-clés génériques)
    if QUESTION_DOC_RE.search(q) and not QUESTION_CAUSE_RE.search(q):
        _, filtres, _ = _detecter_axes_et_filtres(q, None)
        return RequeteSemantique(
            statut="documentaire",
            mode_analyse="documentaire",
            filtres=filtres,
            type_graphique="aucun",
        )

    # 5. Questions causales / investigation multi-outils (Agent ReAct)
    if QUESTION_CAUSE_RE.search(q):
        mesure_cible = m1 or "taux_retour"
        axes, filtres, _ = _detecter_axes_et_filtres(q, mesure_cible)
        if not axes:
            axes = ["mois", "categorie"] if mesure_cible == "taux_retour" else ["mois", "region"]
        return RequeteSemantique(
            statut="valide",
            mode_analyse="explication_causes",
            mesure=mesure_cible,
            axes=axes,
            filtres=filtres,
            type_graphique=choisir_type_graphique_regles(mesure_cible, axes),
        )

    # 6. Tentative d'interprétation structurée par Gemini (`gemini-3.5-flash-lite`) encadrée par Pydantic
    if utiliser_llm and m1 is None:
        prompt = (
            "Tu es l'interpréteur sémantique BI de NovaDar. Traduis la question en JSON strict sans aucun SQL.\n"
            f"Mesures autorisées : {sorted(MESURES_CATALOGUE.keys())}\n"
            f"Axes autorisés : {sorted(AXES_CATALOGUE)}\n"
            "Si la question est vague ou ne désigne aucun indicateur (ex: 'Et ça va mieux ?'), renvoie "
            '{"statut": "ambigue", "message_utilisateur": "Précisez l\'indicateur et la période souhaités."}.\n'
            'Sinon renvoie {"statut": "valide", "mode_analyse": "kpi_direct", "mesure": "...", "axes": [...], "filtres": {...}}.\n'
            f"Question : {q}"
        )
        obj = extraire_json_llm(appeler_gemini(prompt, timeout=12.0))
        if obj:
            try:
                req_llm = RequeteSemantique(**obj)
                if req_llm.statut == "valide":
                    req_llm.type_graphique = choisir_type_graphique_regles(
                        req_llm.mesure, req_llm.axes, req_llm.mesure_secondaire
                    )
                return req_llm
            except Exception:
                pass

    # 7. Interprétation déterministe ou détection d'ambiguïté
    if m1 is None:
        return RequeteSemantique(
            statut="ambigue",
            message_utilisateur=(
                "Votre question est ambiguë et ne désigne aucun KPI précis du catalogue. "
                "Veuillez préciser l'indicateur à analyser (ex. *taux de retour*, *NPS*, *livraison à temps*, *note des avis*, *délai tickets*) et la période."
            ),
        )

    axes, filtres, rep_100 = _detecter_axes_et_filtres(q, m1)
    tg = choisir_type_graphique_regles(m1, axes, m2, rep_100)
    return RequeteSemantique(
        statut="valide",
        mode_analyse="kpi_direct",
        mesure=m1,
        mesure_secondaire=m2,
        axes=axes,
        filtres=filtres,
        type_graphique=tg,
    )


# ---------------------------------------------------------------------------
# Compilateur SQL déterministe en lecture seule (Zéro SQL issu du LLM)
# ---------------------------------------------------------------------------
EXPRESSIONS_SQL = {
    "taux_retour": ("semantique.v_ventes_retours", "ROUND(SUM(unites_retournees) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1)"),
    "taux_defaut": ("semantique.v_ventes_retours", "ROUND(SUM(unites_retournees_defaut) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1)"),
    "unites_vendues": ("semantique.v_ventes_retours", "SUM(unites_vendues)::int"),
    "unites_retournees": ("semantique.v_ventes_retours", "SUM(unites_retournees)::int"),
    "ca_net_dh": ("semantique.v_ventes_retours", "ROUND(SUM(montant_net_dh), 0)"),
    "montant_rembourse_dh": ("semantique.v_retours_motifs", "ROUND(SUM(montant_rembourse_dh), 0)"),
    "nps": ("semantique.v_nps", "ROUND((SUM(est_promoteur) - SUM(est_detracteur)) * 100.0 / NULLIF(SUM(nb_reponses), 0), 1)"),
    "note_moyenne_avis": ("semantique.v_avis", "ROUND(SUM(note_sur_5) / NULLIF(SUM(nb_avis), 0), 2)"),
    "part_avis_negatifs": ("semantique.v_avis", "ROUND(SUM(est_avis_negatif) * 100.0 / NULLIF(SUM(nb_avis), 0), 1)"),
    "avis_negatifs_ponderes": ("semantique.v_themes_avis", "ROUND(SUM(poids_avis_negatif), 1)"),
    "taux_livraison_a_temps": ("semantique.v_livraisons", "ROUND(SUM(colis_a_temps) * 100.0 / NULLIF(SUM(colis_livres), 0), 1)"),
    "taux_colis_endommages": ("semantique.v_livraisons", "ROUND(SUM(colis_endommages) * 100.0 / NULLIF(SUM(colis_livres), 0), 1)"),
    "tickets_pour_100_commandes": ("semantique.v_pression_sav", "ROUND(SUM(nb_tickets) * 100.0 / NULLIF(SUM(nb_commandes), 0), 1)"),
    "delai_median_tickets_h": ("semantique.v_tickets", "ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delai_resolution_heures)::numeric, 1)"),
    "nb_tickets": ("semantique.v_tickets", "SUM(nb_tickets)::int"),
}


def _colonne_axe(vue: str, axe: str) -> str | None:
    if vue == "semantique.v_retours_motifs":
        m = {
            "annee": "annee_vente", "mois": "annee_mois_vente", "categorie": "categorie",
            "sous_categorie": "sous_categorie", "produit": "libelle_produit", "fournisseur": "code_fournisseur",
            "groupe_produit": "groupe_produit", "region": "region", "ville": "ville", "canal": "canal",
            "motif_retour": "libelle_motif",
        }
        return m.get(axe)
    if vue == "semantique.v_nps":
        m = {
            "annee": "annee", "semestre": "semestre", "trimestre": "trimestre", "mois": "annee_mois",
            "region": "region_livraison", "canal": "canal", "segment_fidelite": "segment_fidelite",
            "transporteur": "transporteur",
        }
        return m.get(axe)
    if vue == "semantique.v_livraisons":
        m = {
            "annee": "annee", "semestre": "semestre", "trimestre": "trimestre", "mois": "annee_mois",
            "semaine": "debut_semaine_iso", "transporteur": "transporteur", "region": "region",
            "ville": "ville", "canal": "canal",
        }
        return m.get(axe)
    if vue == "semantique.v_themes_avis":
        m = {
            "annee": "annee", "mois": "annee_mois", "semaine": "debut_semaine_iso",
            "categorie": "categorie", "sous_categorie": "sous_categorie", "produit": "libelle_produit",
            "fournisseur": "code_fournisseur", "region": "region", "canal": "canal",
            "theme": "libelle_theme", "source_avis": "source_avis",
        }
        return m.get(axe)
    if vue == "semantique.v_tickets":
        m = {
            "annee": "annee", "trimestre": "trimestre", "mois": "annee_mois", "semaine": "debut_semaine_iso",
            "region": "region", "ville": "ville", "canal": "canal_ticket", "categorie_ticket": "libelle_categorie",
        }
        return m.get(axe)
    if vue == "semantique.v_pression_sav":
        return {"annee": "annee", "mois": "annee_mois", "region": "region"}.get(axe)

    # Par défaut (v_ventes_retours et v_avis)
    m = {
        "annee": "annee", "semestre": "semestre", "trimestre": "trimestre", "mois": "annee_mois",
        "semaine": "debut_semaine_iso", "categorie": "categorie", "sous_categorie": "sous_categorie",
        "produit": "libelle_produit", "fournisseur": "code_fournisseur", "groupe_produit": "groupe_produit",
        "region": "region", "ville": "ville", "canal": "canal", "segment_fidelite": "segment_fidelite",
        "source_avis": "source_avis",
    }
    return m.get(axe)


def compiler_et_executer(req: RequeteSemantique, role: str = "direction_generale") -> dict[str, Any]:
    """Compile la requête sémantique en SQL paramétré en lecture seule et l'exécute sous le rôle PostgreSQL."""
    mesure = req.mesure
    if not mesure or mesure not in EXPRESSIONS_SQL:
        raise ValueError(f"Mesure non compilable : {mesure}")

    # Cas spécial : répartition des retours par motif -> redirige vers v_retours_motifs
    if mesure in ("taux_retour", "unites_retournees") and "motif_retour" in req.axes:
        vue = "semantique.v_retours_motifs"
        expr = "SUM(unites_retournees)::int"
    else:
        vue, expr = EXPRESSIONS_SQL[mesure]

    expr_sec = None
    if req.mesure_secondaire and req.mesure_secondaire in EXPRESSIONS_SQL:
        v2, e2 = EXPRESSIONS_SQL[req.mesure_secondaire]
        if v2 == vue:
            expr_sec = e2

    select_axes = []
    group_cols = []
    for ax in req.axes:
        col_sql = _colonne_axe(vue, ax)
        if col_sql:
            select_axes.append(f"{col_sql} AS {ax}")
            group_cols.append(col_sql)

    where_clauses, params = [], []
    col_date = {
        "semantique.v_ventes_retours": "date_commande",
        "semantique.v_retours_motifs": "date_vente",
        "semantique.v_livraisons": "date_commande",
        "semantique.v_avis": "date_avis",
        "semantique.v_themes_avis": "date_avis",
        "semantique.v_nps": "date_reponse",
        "semantique.v_tickets": "date_ouverture",
        "semantique.v_pression_sav": "annee_mois",
    }[vue]

    for cle_f, val_f in (req.filtres or {}).items():
        if val_f is None:
            continue
        if cle_f == "date_debut":
            if vue == "semantique.v_pression_sav":
                where_clauses.append("annee_mois >= %s")
                params.append(str(val_f)[:7])
            else:
                where_clauses.append(f"{col_date} >= %s")
                params.append(str(val_f))
            continue
        if cle_f == "sku" and vue in ("semantique.v_ventes_retours", "semantique.v_retours_motifs", "semantique.v_avis", "semantique.v_themes_avis"):
            if isinstance(val_f, list):
                where_clauses.append("sku = ANY(%s)")
                params.append(val_f)
            else:
                where_clauses.append("sku = %s")
                params.append(val_f)
            continue

        col_f = _colonne_axe(vue, cle_f)
        if col_f:
            if isinstance(val_f, list):
                where_clauses.append(f"{col_f} = ANY(%s)")
                params.append(val_f)
            else:
                where_clauses.append(f"{col_f} = %s")
                params.append(val_f)

    if vue == "semantique.v_themes_avis":
        where_clauses.append("presence_avis_negatif = 1")
    if vue == "semantique.v_ventes_retours" and "produit" in req.axes:
        having_sql = " HAVING SUM(unites_vendues) >= 150"
    else:
        having_sql = ""

    proj = (
        (", ".join(select_axes) + ", " if select_axes else "")
        + f"{expr} AS {mesure}"
        + (f", {expr_sec} AS {req.mesure_secondaire}" if expr_sec else "")
    )
    sql = f"SELECT {proj} FROM {vue}"
    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)
    if group_cols:
        sql += " GROUP BY " + ", ".join(group_cols) + having_sql
        if any(a in {"annee", "semestre", "trimestre", "mois", "semaine"} for a in req.axes):
            sql += f" ORDER BY {group_cols[0]} ASC"
        else:
            sql += f" ORDER BY {mesure} DESC NULLS LAST LIMIT 15"

    with psycopg2.connect(dsn_lecture_assistant(role)) as c:
        with c.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
        df = pd.read_sql(sql, c, params=params)

    info = MESURES_CATALOGUE[mesure]
    return {
        "mesure": mesure,
        "unite": info["unite"],
        "libelle": info["libelle"],
        "definition": info["definition"],
        "source": vue,
        "axes": [ax for ax in req.axes if ax in df.columns],
        "filtres": req.filtres,
        "sql_compile": sql,
        "donnees": df.to_dict("records"),
    }
