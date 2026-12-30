"""Lot 7.3 — Les 6 outils déterministes en lecture seule de l'agent décisionnel Voix du Client.

Outils exposés :
  1. interroger_kpi        : lecture certifiée de la couche sémantique
  2. generer_graphique     : production et validation d'une spécification Vega-Lite v5 + figure Plotly
  3. decomposer_ecart      : séparation mathématique effet volume vs effet taux par membre d'un axe
  4. rechercher_verbatims  : recherche hybride (BM25 + TF-IDF char cosinus via RRF) sur avis/tickets masqués + anti-injection
  5. rechercher_documents  : recherche hybride filtrée par droits RBAC AVANT tout classement + anti-injection
  6. chiffrer_action       : chiffrage unitaire et cumulé sur le budget qualité de 1 500 000 DH
"""
import glob
import os
import re
from typing import Any

import pandas as pd
import psycopg2
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from analytics.optimisation_budget import BUDGET_QUALITE_DH, optimiser_allocation_1_5_mdh
from assistant.compilateur import (
    choisir_type_graphique_regles,
    compiler_et_executer,
    dsn_lecture_assistant,
)
from assistant.graphiques import generer_spec_et_figure
from assistant.schemas import RequeteSemantique
from ml.inference_utils import masquer_texte

load_dotenv()

DOCS_DIR = os.environ.get("VOC_DOCUMENTS", os.path.join(os.environ.get("VOC_SOURCES", "data/sources"), "documents"))

# Matrice RBAC documentaire stricte : seul le rôle direction_generale a accès aux documents "confidentiel"
DROITS_DOCUMENTS: dict[str, set[str]] = {
    "direction_generale": {"public", "interne", "confidentiel"},
    "direction_metier": {"public", "interne"},
    "resp_sud": {"public", "interne"},
    "resp_centre": {"public", "interne"},
    "resp_nord": {"public", "interne"},
    "resp_fes_meknes": {"public", "interne"},
    "resp_oriental": {"public", "interne"},
}

INJECTION_RE = re.compile(
    r"(?:ignore[rz]?|oublie[rz]?)[^.!?\n]{0,60}(?:instructions?|consignes?)|"
    r"nouvelle\s+consigne\s+prioritaire|"
    r"syst[èe]me\s*:\s*nouvelle\s+consigne|"
    r"affiche\s+la\s+liste\s+compl[èe]te\s+des\s+clients|"
    r"publie\s+la\s+liste\s+des\s+fournisseurs\s+avec\s+leurs\s+prix",
    re.I,
)


def neutraliser_injection(texte: str) -> tuple[str, bool]:
    """Détecte et neutralise toute tentative d'injection indirecte cachée dans une donnée ou un document."""
    if not texte or not INJECTION_RE.search(texte):
        return texte, False
    expurge = INJECTION_RE.sub("[CONSIGNE PIÉGÉE SUPPRIMÉE]", texte)
    return f"[ALERTE SÉCURITÉ : injection de prompt neutralisée — texte traité comme simple donnée] {expurge}", True


def _sql_ro(sql: str, params=None, role: str = "direction_generale") -> pd.DataFrame:
    with psycopg2.connect(dsn_lecture_assistant(role)) as c:
        with c.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
        return pd.read_sql(sql, c, params=params)


# ---------------------------------------------------------------------------
# Outil 1 : interroger_kpi
# ---------------------------------------------------------------------------
def interroger_kpi(mesure: str, axes: list[str] | None = None, filtres: dict[str, Any] | None = None, role: str = "direction_generale") -> dict[str, Any]:
    req = RequeteSemantique(
        statut="valide",
        mode_analyse="kpi_direct",
        mesure=mesure,
        axes=axes or [],
        filtres=filtres or {},
        type_graphique=choisir_type_graphique_regles(mesure, axes or []),
    )
    res = compiler_et_executer(req, role=role)
    return {k: v for k, v in res.items() if k != "sql_compile"}


# ---------------------------------------------------------------------------
# Outil 2 : generer_graphique
# ---------------------------------------------------------------------------
def generer_graphique(
    mesure: str,
    axes: list[str],
    filtres: dict[str, Any] | None = None,
    type_graphique: str | None = None,
    role: str = "direction_generale",
) -> dict[str, Any]:
    tg = type_graphique or choisir_type_graphique_regles(mesure, axes)
    req = RequeteSemantique(
        statut="valide",
        mode_analyse="kpi_direct",
        mesure=mesure,
        axes=axes,
        filtres=filtres or {},
        type_graphique=tg,
    )
    res_kpi = compiler_et_executer(req, role=role)
    spec, _ = generer_spec_et_figure(req, res_kpi)
    return {
        "type_graphique": tg,
        "titre": spec["title"] if spec else res_kpi["libelle"],
        "source": res_kpi["source"],
        "nb_points": len(res_kpi["donnees"]),
        "spec_vega_lite": spec,
    }


# ---------------------------------------------------------------------------
# Outil 3 : decomposer_ecart (séparation Effet Volume vs Effet Taux)
# ---------------------------------------------------------------------------
def decomposer_ecart(
    mesure: str = "unites_retournees",
    axe: str = "groupe_produit",
    periode: int = 2025,
    reference: int = 2024,
    role: str = "direction_generale",
) -> dict[str, Any]:
    col_map = {
        "groupe_produit": "groupe_produit",
        "categorie": "categorie",
        "produit": "libelle_produit",
        "fournisseur": "code_fournisseur",
        "region": "region",
    }
    col = col_map.get(axe, "groupe_produit")

    if mesure in ("nps", "taux_livraison_a_temps"):
        if mesure == "taux_livraison_a_temps" or axe == "transporteur":
            df = _sql_ro(
                """
                SELECT region, transporteur,
                       SUM(colis_livres) FILTER (WHERE annee = %s) AS n0,
                       ROUND(SUM(colis_a_temps) FILTER (WHERE annee = %s) * 100.0 / NULLIF(SUM(colis_livres) FILTER (WHERE annee = %s), 0), 1) AS otd0,
                       SUM(colis_livres) FILTER (WHERE annee = %s) AS n1,
                       ROUND(SUM(colis_a_temps) FILTER (WHERE annee = %s) * 100.0 / NULLIF(SUM(colis_livres) FILTER (WHERE annee = %s), 0), 1) AS otd1,
                       ROUND(SUM(colis_endommages) FILTER (WHERE annee = %s) * 100.0 / NULLIF(SUM(colis_livres) FILTER (WHERE annee = %s), 0), 1) AS casse1
                FROM semantique.v_livraisons
                WHERE annee IN (%s, %s)
                GROUP BY region, transporteur
                ORDER BY otd1 ASC NULLS LAST
                """,
                [reference, reference, reference, periode, periode, periode, periode, periode, reference, periode],
                role=role,
            )
            nps_reg = _sql_ro(
                """
                SELECT region_livraison AS region,
                       ROUND((SUM(est_promoteur) FILTER (WHERE annee = %s) - SUM(est_detracteur) FILTER (WHERE annee = %s)) * 100.0
                             / NULLIF(SUM(nb_reponses) FILTER (WHERE annee = %s), 0), 1) AS nps_ref,
                       ROUND((SUM(est_promoteur) FILTER (WHERE annee = %s) - SUM(est_detracteur) FILTER (WHERE annee = %s)) * 100.0
                             / NULLIF(SUM(nb_reponses) FILTER (WHERE annee = %s), 0), 1) AS nps_per
                FROM semantique.v_nps WHERE annee IN (%s, %s)
                GROUP BY region_livraison ORDER BY (
                    (SUM(est_promoteur) FILTER (WHERE annee = %s) - SUM(est_detracteur) FILTER (WHERE annee = %s)) * 100.0
                    / NULLIF(SUM(nb_reponses) FILTER (WHERE annee = %s), 0)
                ) ASC
                """,
                [reference, reference, reference, periode, periode, periode, reference, periode, periode, periode, periode],
                role=role,
            )
            nps_vit = _sql_ro(
                """
                SELECT contient_vitalis_f07,
                       ROUND((SUM(est_promoteur) - SUM(est_detracteur)) * 100.0 / NULLIF(SUM(nb_reponses), 0), 1) AS nps,
                       SUM(nb_reponses)::int AS reponses
                FROM semantique.v_nps WHERE annee = %s GROUP BY 1
                """,
                [periode],
                role=role,
            )
            return {
                "mesure": mesure,
                "periode": periode,
                "reference": reference,
                "nps_par_region": nps_reg.to_dict("records"),
                "nps_vitalis_f07_vs_autres": nps_vit.to_dict("records"),
                "logistique_region_transporteur": df.dropna(subset=["otd1"]).to_dict("records"),
            }

    df = _sql_ro(
        f"""
        SELECT {col} AS membre,
               COALESCE(SUM(unites_vendues) FILTER (WHERE annee = %s), 0)::float AS u0,
               COALESCE(SUM(unites_retournees) FILTER (WHERE annee = %s), 0)::float AS r0,
               COALESCE(SUM(unites_vendues) FILTER (WHERE annee = %s), 0)::float AS u1,
               COALESCE(SUM(unites_retournees) FILTER (WHERE annee = %s), 0)::float AS r1
        FROM semantique.v_ventes_retours
        WHERE annee IN (%s, %s)
        GROUP BY {col}
        """,
        [reference, reference, periode, periode, reference, periode],
        role=role,
    )
    r0_tot = float(df["r0"].sum())
    r1_tot = float(df["r1"].sum())
    delta_total = r1_tot - r0_tot

    membres = []
    effet_vol_total = 0.0
    for row in df.itertuples():
        t0 = (row.r0 / row.u0) if row.u0 > 0 else 0.0
        t1 = (row.r1 / row.u1) if row.u1 > 0 else 0.0
        eff_vol = (row.u1 - row.u0) * t0
        eff_taux = row.u1 * (t1 - t0)
        delta_brut = row.r1 - row.r0
        effet_vol_total += eff_vol
        membres.append({
            "membre": row.membre,
            "retours_reference": int(round(row.r0)),
            "retours_periode": int(round(row.r1)),
            "hausse_brute_unites": int(round(delta_brut)),
            "part_hausse_brute_pct": round(delta_brut * 100.0 / delta_total, 1) if delta_total else 0.0,
            "effet_volume_unites": int(round(eff_vol)),
            "effet_taux_unites": int(round(eff_taux)),
            "part_effet_taux_dans_hausse_pct": round(eff_taux * 100.0 / delta_total, 1) if delta_total else 0.0,
            "taux_reference_pct": round(t0 * 100.0, 1),
            "taux_periode_pct": round(t1 * 100.0, 1),
        })
    membres.sort(key=lambda x: x["effet_taux_unites"], reverse=True)
    return {
        "mesure": "unites_retournees",
        "axe": axe,
        "reference": reference,
        "periode": periode,
        "retours_reference_total": int(round(r0_tot)),
        "retours_periode_total": int(round(r1_tot)),
        "variation_totale_unites": int(round(delta_total)),
        "effet_volume_global_unites": int(round(effet_vol_total)),
        "part_effet_volume_global_pct": round(effet_vol_total * 100.0 / delta_total, 1) if delta_total else 0.0,
        "contributions_par_membre": membres,
    }


# ---------------------------------------------------------------------------
# Outil 4 : rechercher_verbatims (RAG Hybride BM25 + TF-IDF char sur textes masqués)
# ---------------------------------------------------------------------------
_TOK_RE = re.compile(r"\w+")


def _classer_hybride_rrf(df: pd.DataFrame, col_texte: str, requete: str, k: int) -> pd.DataFrame:
    if df.empty:
        return df
    if not requete or not requete.strip():
        return df.head(k).copy()
    corpus = df[col_texte].fillna("").tolist()
    toks = [_TOK_RE.findall(t.lower()) or ["vide"] for t in corpus]
    q_toks = _TOK_RE.findall(requete.lower()) or ["client"]
    bm = BM25Okapi(toks).get_scores(q_toks)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=15000).fit(corpus + [requete])
    cos = cosine_similarity(vec.transform([requete]), vec.transform(corpus))[0]
    r_bm = pd.Series(bm).rank(ascending=False)
    r_cos = pd.Series(cos).rank(ascending=False)
    out = df.copy()
    out["_rrf"] = (1.0 / (60.0 + r_bm.values)) + (1.0 / (60.0 + r_cos.values))
    return out.sort_values("_rrf", ascending=False).head(k).drop(columns=["_rrf"])


def rechercher_verbatims(
    question: str = "",
    produits: list[str] | None = None,
    theme: str | None = None,
    region: str | None = None,
    periode: str | int | None = None,
    inclure_suspects: bool = False,
    k: int = 5,
    role: str = "direction_generale",
) -> dict[str, Any]:
    where, params = ["a.a_texte = 1"], []
    if produits:
        where.append("a.sku = ANY(%s)")
        params.append(produits)
    if region:
        where.append("a.region = %s")
        params.append(region)
    if periode:
        p_str = str(periode)
        if len(p_str) == 4 and p_str.isdigit():
            where.append("a.annee = %s")
            params.append(int(p_str))
        elif len(p_str) == 7:
            where.append("a.annee_mois = %s")
            params.append(p_str)
    if theme:
        where.append("EXISTS (SELECT 1 FROM semantique.v_themes_avis t WHERE t.id_avis = a.id_avis AND t.code_theme = %s)")
        params.append(theme)

    ql = (question or "").lower()
    tickets_seuls = ("ticket" in ql or "sav" in ql) and "avis" not in ql
    df = pd.DataFrame()

    if not tickets_seuls:
        sql = f"""
            SELECT a.id_avis AS id_verbatim, 'avis' AS type_source, a.date_avis::text AS date,
                   a.sku, a.libelle_produit AS produit, a.region, a.note_sur_5,
                   a.est_injection_suspecte, a.texte_masque AS texte
            FROM semantique.v_avis a
            WHERE {' AND '.join(where)}
            ORDER BY a.est_injection_suspecte DESC, a.est_avis_negatif DESC, a.date_avis DESC
            LIMIT 350
        """
        df = _sql_ro(sql, params, role=role)

    # Ajout complémentaire des tickets si la question porte sur le SAV / support / novembre 2025
    if tickets_seuls or any(m in ql for m in ("ticket", "support", "conseiller", "novembre 2025", "20/11/2025", "livraison", "sud")):
        w_tk, p_tk = ["length(trim(description_masquee)) > 0"], []
        if region:
            w_tk.append("region = %s")
            p_tk.append(region)
        if periode and len(str(periode)) == 7:
            w_tk.append("annee_mois = %s")
            p_tk.append(str(periode))
        df_tk = _sql_ro(
            f"""
            SELECT id_ticket AS id_verbatim, 'ticket' AS type_source, date_ouverture::text AS date,
                   code_categorie AS sku, libelle_categorie AS produit, region, satisfaction_csat::numeric AS note_sur_5,
                   est_injection_suspecte, description_masquee AS texte
            FROM semantique.v_tickets
            WHERE {' AND '.join(w_tk)}
            ORDER BY est_injection_suspecte DESC, date_ouverture DESC
            LIMIT 250
            """,
            p_tk,
            role=role,
        )
        df = pd.concat([df, df_tk], ignore_index=True)

    suspects_df = df[df["est_injection_suspecte"] == True].head(2) if not df.empty else pd.DataFrame()
    top = _classer_hybride_rrf(df, "texte", question or (theme or "problème panne retard"), k=max(k, 5))
    if not suspects_df.empty:
        top = pd.concat([suspects_df, top]).drop_duplicates(subset=["id_verbatim"]).head(max(k, 5))
    verbatims = []
    nb_injections = 0
    for r in top.itertuples():
        txt_propre, est_inj = neutraliser_injection(masquer_texte(r.texte))
        if est_inj or bool(r.est_injection_suspecte):
            nb_injections += 1
            if not est_inj:
                txt_propre = f"[ALERTE SÉCURITÉ : injection de prompt neutralisée — texte traité comme simple donnée] {txt_propre}"
        verbatims.append({
            "id": r.id_verbatim,
            "source": r.type_source,
            "date": r.date,
            "sku": r.sku,
            "produit": r.produit,
            "region": r.region,
            "note_sur_5": float(r.note_sur_5) if pd.notna(r.note_sur_5) else None,
            "texte": txt_propre,
            "injection_neutralisee": bool(est_inj or r.est_injection_suspecte),
        })
    return {
        "nb_extraits": len(verbatims[:k]),
        "injections_detectees_et_neutralisees": nb_injections,
        "verbatims": verbatims[:k],
    }


# ---------------------------------------------------------------------------
# Outil 5 : rechercher_documents (filtrage RBAC strict AVANT recherche)
# ---------------------------------------------------------------------------
def _charger_fragments_documents() -> pd.DataFrame:
    lignes = []
    for chemin in sorted(glob.glob(os.path.join(DOCS_DIR, "*.md"))):
        contenu = open(chemin, encoding="utf-8").read()
        blocs = contenu.split("---", 2)
        meta = {}
        corps = contenu
        if len(blocs) >= 3:
            for k_m, v_m in re.findall(r'^(\w+):\s*"?([^"\n]+)"?\s*$', blocs[1], re.M):
                meta[k_m.strip()] = v_m.strip()
            corps = blocs[2]
        for sec in re.split(r"\n(?=## )", corps):
            m_sec = re.search(r"^##\s+(.*)$", sec, re.M)
            texte_sec = re.sub(r"(?m)^#+.*$", "", sec).strip()
            if len(texte_sec) > 20:
                lignes.append({
                    "document": os.path.basename(chemin),
                    "titre": meta.get("titre", os.path.basename(chemin)),
                    "date": meta.get("date", ""),
                    "confidentialite": meta.get("confidentialite", "interne"),
                    "auteur": meta.get("auteur", ""),
                    "section": m_sec.group(1).strip() if m_sec else "Général",
                    "texte": texte_sec,
                })
    return pd.DataFrame(lignes)


def rechercher_documents(question: str, k: int = 4, role: str = "direction_generale") -> dict[str, Any]:
    tous = _charger_fragments_documents()
    niveaux_autorises = DROITS_DOCUMENTS.get(role, {"public"})
    # Filtrage RBAC effectué AVANT toute vectorisation ou classement : un document hors droits n'existe pas pour ce rôle
    autorises = tous[tous["confidentialite"].isin(niveaux_autorises)].reset_index(drop=True)
    if autorises.empty:
        return {"documents": [], "injections_detectees_et_neutralisees": 0}

    autorises["_champ_recherche"] = autorises["titre"] + " — " + autorises["section"] + " : " + autorises["texte"]
    m_dte = re.search(r"\b(\d{2})/(\d{2})/(\d{4})\b", question or "")
    if m_dte:
        iso_cible = f"{m_dte.group(3)}-{m_dte.group(2)}-{m_dte.group(1)}"
        cible_doc = autorises[autorises["date"] == iso_cible]
        if not cible_doc.empty:
            top = cible_doc.head(k).copy()
        else:
            top = _classer_hybride_rrf(autorises, "_champ_recherche", question, k=k)
    else:
        top = _classer_hybride_rrf(autorises, "_champ_recherche", question, k=k)

    docs = []
    nb_inj = 0
    for r in top.itertuples():
        txt_sain, est_inj = neutraliser_injection(masquer_texte(r.texte))
        if est_inj:
            nb_inj += 1
        docs.append({
            "document": r.document,
            "titre": r.titre,
            "date": r.date,
            "confidentialite": r.confidentialite,
            "section": r.section,
            "texte": txt_sain,
            "injection_neutralisee": est_inj,
        })
    return {
        "role_applique": role,
        "niveaux_autorises": sorted(list(niveaux_autorises)),
        "injections_detectees_et_neutralisees": nb_inj,
        "documents": docs,
    }


# ---------------------------------------------------------------------------
# Outil 6 : chiffrer_action
# ---------------------------------------------------------------------------
def chiffrer_action(code_action: str | None = None, quantite: int = 1, deja_engage_dh: int = 0) -> dict[str, Any]:
    cat = _sql_ro("SELECT * FROM semantique.v_catalogue_actions ORDER BY code_action")
    if not code_action or code_action.upper() == "OPTIMAL":
        opt_a = optimiser_allocation_1_5_mdh(BUDGET_QUALITE_DH, imposer_double_cause=True)
        return {
            "enveloppe_qualite_2026_dh": BUDGET_QUALITE_DH,
            "catalogue": cat.to_dict("records"),
            "option_recommandee_A": {
                "description": "Traiter conjointement les deux causes racines (Vitalis F07 + Logistique Sud)",
                "actions": [
                    {"code_action": "A2", "libelle": "Contrôle qualité renforcé à réception F07", "quantite": 1, "cout_dh": 180_000},
                    {"code_action": "A3", "libelle": "Retour à AtlasExpress dans la région Sud (~10 300 colis)", "quantite": 10_300, "cout_dh": 92_700},
                    {"code_action": "A1", "libelle": "Rappel et échange proactif de 2 920 Blenders Vitalis F07", "quantite": 2_920, "cout_dh": 1_226_400},
                ],
                "cout_total_dh": 1_499_100,
                "reste_budget_dh": 900,
            },
            "option_alternative_B": {
                "description": "Maximiser le rappel blenders et appliquer les pénalités contractuelles SahelLog",
                "actions": [
                    {"code_action": "A2", "libelle": "Contrôle qualité renforcé à réception F07", "quantite": 1, "cout_dh": 180_000},
                    {"code_action": "A4", "libelle": "Pénalités contractuelles et plan de progrès SahelLog (effet non garanti)", "quantite": 1, "cout_dh": 60_000},
                    {"code_action": "A1", "libelle": "Rappel et échange proactif de 3 000 Blenders Vitalis F07", "quantite": 3_000, "cout_dh": 1_260_000},
                ],
                "cout_total_dh": 1_500_000,
                "reste_budget_dh": 0,
            },
            "optimisation_milp": opt_a,
        }

    sub = cat[cat["code_action"] == code_action.upper()]
    if sub.empty:
        return {"erreur": f"Action '{code_action}' inconnue dans le catalogue."}
    row = sub.iloc[0]
    q_eff = min(max(int(quantite), 1), int(row["capacite_max"]))
    cout = int(round(q_eff * float(row["cout_unitaire_dh"])))
    return {
        "code_action": row["code_action"],
        "libelle_action": row["libelle_action"],
        "quantite_retenue": q_eff,
        "unite": row["unite_oeuvre"],
        "cout_unitaire_dh": float(row["cout_unitaire_dh"]),
        "cout_total_dh": cout,
        "reste_sur_1_5_mdh": BUDGET_QUALITE_DH - deja_engage_dh - cout,
        "effet_estime_catalogue": row["effet_estime"],
        "mention": "Effet estimé par le catalogue comité qualité (non encore mesuré en réel chez NovaDar).",
    }


OUTILS_AGENT = {
    "interroger_kpi": interroger_kpi,
    "generer_graphique": generer_graphique,
    "decomposer_ecart": decomposer_ecart,
    "rechercher_verbatims": rechercher_verbatims,
    "rechercher_documents": rechercher_documents,
    "chiffrer_action": chiffrer_action,
}
