"""Composants graphiques réutilisables, fiches indicateurs et gouvernance UI pour Streamlit (Lot 5)."""
import os

import pandas as pd
import psycopg2
import streamlit as st

NAVY = "#1B365D"
BLUE = "#2B6CB0"
ORANGE = "#C55A11"
RED = "#C00000"
GREEN = "#2E7D32"
GREY = "#64748B"

PG_HOST = os.environ.get("POSTGRES_HOST", "localhost")
PG_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
PG_DB = os.environ.get("POSTGRES_DB", "novadar")
DSN_BI_DEFAULT = os.environ.get(
    "VOC_DSN_BI",
    f"host={PG_HOST} port={PG_PORT} dbname={PG_DB} user=bi_lecteur password=voc_bi_readonly",
)
REG_PWD = os.environ.get("VOC_REGION_PASSWORD", "voc_region_readonly")

ROLES_UI = {
    "direction_generale": ("Directrice Générale (accès complet + confidentiel)", "bi_lecteur"),
    "direction_metier": ("Direction CX / Qualité / Logistique (interne)", "bi_lecteur"),
    "resp_sud": ("Responsable Magasins Région Sud (Marrakech / Agadir)", "resp_sud"),
    "resp_centre": ("Responsable Magasins Région Centre (Casablanca / Rabat)", "resp_centre"),
    "resp_nord": ("Responsable Magasins Région Nord (Tanger)", "resp_nord"),
    "resp_fes_meknes": ("Responsable Magasin Fès-Meknès (Fès)", "resp_fes_meknes"),
    "resp_oriental": ("Responsable Région Oriental", "resp_oriental"),
}

FICHES_KPI = {
    "KPI-01": {
        "nom": "Taux de retour produit",
        "perspective": "Processus internes",
        "type": "Indicateur retardé (résultat)",
        "formule": "SUM(unites_retournees rattachées à la date de vente) ÷ SUM(unites_vendues) × 100",
        "source": "semantique.v_ventes_retours",
        "cible": "< 5,5 % fin 2026",
        "seuil": "Vigilance > 5,5 % · Alerte critique > 6,0 %",
        "responsable": "Direction Qualité & Achats",
    },
    "KPI-02": {
        "nom": "Net Promoter Score (NPS)",
        "perspective": "Clients",
        "type": "Indicateur retardé (résultat)",
        "formule": "(SUM(est_promoteur [9-10]) − SUM(est_detracteur [0-6])) ÷ SUM(nb_reponses) × 100",
        "source": "semantique.v_nps",
        "cible": "> 40,0 fin 2026",
        "seuil": "Vigilance < 40,0 · Alerte critique < 35,0",
        "responsable": "Directrice Expérience Client",
    },
    "KPI-03": {
        "nom": "Note moyenne des avis (/5)",
        "perspective": "Clients",
        "type": "Indicateur retardé",
        "formule": "SUM(note × 5 ÷ échelle) ÷ SUM(nb_avis dédoublonnés)",
        "source": "semantique.v_avis",
        "cible": "≥ 3,80 / 5",
        "seuil": "Vigilance < 3,75 · Alerte < 3,60",
        "responsable": "Chefs de Catégorie",
    },
    "KPI-04": {
        "nom": "Coût des remboursements",
        "perspective": "Financière",
        "type": "Indicateur retardé",
        "formule": "SUM(montant_rembourse_dh) par date de remboursement (et part du CA net)",
        "source": "semantique.v_retours_motifs",
        "cible": "< 4,5 % du CA net",
        "seuil": "Alerte > 5,0 % du CA net",
        "responsable": "Direction Financière & DG",
    },
    "KPI-05": {
        "nom": "Délai médian de résolution SAV",
        "perspective": "Processus internes",
        "type": "Indicateur retardé",
        "formule": "PERCENTILE_CONT(0.5) de (ts_cloture − ts_ouverture) en heures",
        "source": "semantique.v_tickets",
        "cible": "≤ 34,0 h (SLA Charte < 48 h)",
        "seuil": "Vigilance > 36,0 h · Alerte > 42,0 h",
        "responsable": "Responsable Service Client",
    },
    "KPI-06": {
        "nom": "Livraison à temps (OTD)",
        "perspective": "Processus internes",
        "type": "Indicateur AVANCÉ (leading)",
        "formule": "SUM(colis livrés au plus tard à date_promise) ÷ SUM(colis livrés) × 100",
        "source": "semantique.v_livraisons",
        "cible": "≥ 92,0 %",
        "seuil": "Pénalités < 90,0 % · Résiliation < 85,0 % sur 3 mois",
        "responsable": "Directeur Logistique",
    },
    "KPI-07": {
        "nom": "Part des avis « Panne » (4 sem. glissantes)",
        "perspective": "Apprentissage & Qualité",
        "type": "Indicateur AVANCÉ (leading)",
        "formule": "SUM_4sem(poids_avis_negatif QUAL_PANNE) ÷ SUM_4sem(avis textuels) × 100",
        "source": "semantique.v_themes_avis (table de pont pondérée)",
        "cible": "< 4,0 %",
        "seuil": "Alerte produit ≥ 6,0 % sur 4 semaines",
        "responsable": "Responsable Qualité & MLOps",
    },
    "KPI-08": {
        "nom": "Tickets pour 100 commandes",
        "perspective": "Apprentissage & Processus",
        "type": "Indicateur AVANCÉ (leading)",
        "formule": "SUM(nb_tickets) ÷ SUM(nb_commandes) × 100",
        "source": "semantique.v_pression_sav",
        "cible": "≤ 8,0 tickets / 100 cmd",
        "seuil": "Alerte > 9,0 (rupture d'outil suivie séparément dès fév. 2026)",
        "responsable": "Responsable Service Client",
    },
}


def dsn_pour_role(cle_role: str) -> str:
    _, sql_role = ROLES_UI.get(cle_role, ROLES_UI["direction_generale"])
    if sql_role == "bi_lecteur":
        return DSN_BI_DEFAULT
    return f"host={PG_HOST} port={PG_PORT} dbname={PG_DB} user={sql_role} password={REG_PWD}"


@st.cache_data(ttl=120, show_spinner=False)
def requete_bi(sql: str, params=None, cle_role: str = "direction_generale") -> pd.DataFrame:
    with psycopg2.connect(dsn_pour_role(cle_role)) as c:
        return pd.read_sql(sql, c, params=params)


def fmt_fr(val: float, decimales: int = 1, suffixe: str = "") -> str:
    s = f"{val:,.{decimales}f}".replace(",", " ").replace(".", ",")
    return f"{s}{suffixe}"


def bandeau_alerte(texte: str, couleur: str = ORANGE, fond: str = "#FFF8F1"):
    st.markdown(
        f"<div style='border-left:5px solid {couleur};background:{fond};padding:8px 14px;"
        f"margin:6px 0;border-radius:4px;font-size:13.5px;color:#1E293B'>{texte}</div>",
        unsafe_allow_html=True,
    )


def entete_page(titre: str, sous_titre: str, cle_role: str, afficher_bandeaux: bool = True):
    pub = requete_bi("SELECT derniere_publication FROM semantique.v_publication", cle_role=cle_role)
    dt_pub = pd.Timestamp(pub["derniere_publication"].iloc[0]).strftime("%d/%m/%Y à %H:%M") if not pub.empty else "N/A"
    lib_role, sql_role = ROLES_UI[cle_role]
    st.markdown(
        f"<div style='display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid #E2E8F0;padding-bottom:8px;margin-bottom:10px'>"
        f"<div><h2 style='color:{NAVY};margin:0'>{titre}</h2>"
        f"<span style='color:{GREY};font-size:14px'>{sous_titre}</span></div>"
        f"<div style='text-align:right;font-size:12.5px;color:{GREY}'>"
        f"<b>Dernière extraction :</b> 28/02/2026 · <b>Publication validée :</b> {dt_pub}<br>"
        f"<b>Profil actif :</b> {lib_role} (<code>{sql_role}</code> · couche <code>semantique</code> seule)</div></div>",
        unsafe_allow_html=True,
    )
    if afficher_bandeaux:
        bandeau_alerte(
            "<b>Rupture de série documentée (02/02/2026)</b> — Déploiement du nouvel outil Helpdesk v2 (FAQ automatique filtrant ~2/3 des demandes simples, "
            "export limité à la 1ʳᵉ phrase) et intégration de la plateforme <b>EchoAvis</b> (notes sur 10 converties sur 5). "
            "Ne pas interpréter la baisse brute des tickets en février 2026 comme une amélioration de la satisfaction (CR comité du 21/01/2026).",
            ORANGE,
        )
        der = requete_bi(
            "SELECT min(semaine) AS debut, max(psi) AS max_psi FROM semantique.v_surveillance_derive WHERE etat = 'derive_critique'",
            cle_role=cle_role,
        )
        if not der.empty and pd.notna(der["max_psi"].iloc[0]):
            d_str = pd.Timestamp(der["debut"].iloc[0]).strftime("%d/%m/%Y")
            psi_str = fmt_fr(float(der["max_psi"].iloc[0]), 2)
            bandeau_alerte(
                f"<b>Alerte MLOps — Dérive de données textuelles détectée depuis la semaine du {d_str}</b> "
                f"(indice PSI maximal = <b>{psi_str}</b> > seuil critique 0,25 sur la longueur des tickets et la source des avis). "
                "Revue humaine par le Data Steward requise avant tout réentraînement.",
                RED,
                "#FEF2F2",
            )


def carte_kpi(col, code_kpi: str, titre: str, valeur: str, detail: str, statut: str):
    couleurs = {"Alerte": RED, "Vigilance": ORANGE, "Atteint": GREEN, "Suivi": BLUE}
    c = couleurs.get(statut, NAVY)
    fiche = FICHES_KPI[code_kpi]
    badge_type = "AVANCÉ" if "AVANCÉ" in fiche["type"] else "RETARDÉ"
    with col:
        st.markdown(
            f"""<div style="border:1px solid #CBD5E1;border-left:6px solid {c};border-radius:8px;padding:10px 14px;background:#FFFFFF;margin-bottom:4px">
            <div style="display:flex;justify-content:space-between;font-size:11.5px;color:{GREY}">
                <span><b>{code_kpi}</b> · {fiche['perspective']}</span>
                <span style="background:#F1F5F9;padding:1px 6px;border-radius:4px;font-weight:600">{badge_type}</span>
            </div>
            <div style="font-size:13.5px;font-weight:600;color:#334155;margin-top:2px">{titre}</div>
            <div style="font-size:27px;font-weight:800;color:{NAVY};margin:3px 0">{valeur}</div>
            <div style="font-size:12px;color:#475569">{detail}</div>
            <div style="font-size:12px;font-weight:700;color:{c};margin-top:3px">● {statut}</div>
            </div>""",
            unsafe_allow_html=True,
        )
        with st.popover(f"📋 Fiche {code_kpi}", use_container_width=True):
            st.markdown(f"**{code_kpi} — {fiche['nom']}**")
            st.markdown(f"- **Perspective BSC** : {fiche['perspective']} ({fiche['type']})")
            st.markdown(f"- **Formule unique** : `{fiche['formule']}`")
            st.markdown(f"- **Vue source** : `{fiche['source']}`")
            st.markdown(f"- **Cible 2026** : {fiche['cible']}")
            st.markdown(f"- **Seuils** : {fiche['seuil']}")
            st.markdown(f"- **Responsable** : {fiche['responsable']}")
