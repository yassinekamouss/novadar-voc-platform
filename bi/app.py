"""Lot 5 & Lot 7 — Application Décisionnelle Unifiée Streamlit « NovaDar — Voix du Client ».

Quatre espaces connectés exclusivement à la couche sémantique PostgreSQL (`semantique.v_*`) avec sécurité RBAC par région :
  1. Tableau de bord Stratégique (Directrice Générale — Balanced Scorecard & Test des 30 secondes)
  2. Tableau de bord Tactique (Direction CX, Chefs de Catégorie, Directeur Logistique)
  3. Tableau de bord Opérationnel (Service Client & Responsables de Magasins régionaux)
  4. Assistant BI Conversationnel & Agent ReAct Supervisé (Gemini Interactions API + Contrôleur + Validation humaine)
"""
import os
import sys
import warnings

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from bi.composants import (
    BLUE,
    GREEN,
    GREY,
    NAVY,
    ORANGE,
    RED,
    ROLES_UI,
    carte_kpi,
    entete_page,
    fmt_fr,
    requete_bi,
)

warnings.filterwarnings("ignore")

LOGO_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "logo", "novadar_logo.png"))

st.set_page_config(
    page_title="NovaDar — Pilotage Voix du Client & Assistant BI",
    page_icon=LOGO_PATH if os.path.exists(LOGO_PATH) else "📊",
    layout="wide",
)


def page_strategique(cle_role: str):
    entete_page(
        "Tableau de bord Stratégique — Comité de Direction",
        "Balanced Scorecard annuel & évolution pluriannuelle de la Voix du Client (périmètre consolidé 2024 vs 2025)",
        cle_role,
    )

    vr = requete_bi(
        """
        SELECT annee,
               SUM(unites_vendues) AS unites,
               COUNT(DISTINCT id_commande) AS commandes,
               SUM(unites_retournees) AS retours,
               SUM(montant_net_dh) AS ca_net
        FROM semantique.v_ventes_retours
        WHERE annee IN (2024, 2025)
        GROUP BY annee ORDER BY annee
        """,
        cle_role=cle_role,
    ).set_index("annee")

    remb = requete_bi(
        """
        SELECT annee_retour AS annee, SUM(montant_rembourse_dh) / 1e6 AS remb_mdh
        FROM semantique.v_retours_motifs
        WHERE annee_retour IN (2024, 2025)
        GROUP BY 1
        """,
        cle_role=cle_role,
    ).set_index("annee")

    nps_an = requete_bi(
        """
        SELECT annee,
               ROUND((SUM(est_promoteur) - SUM(est_detracteur)) * 100.0 / NULLIF(SUM(nb_reponses), 0), 1) AS nps
        FROM semantique.v_nps WHERE annee IN (2024, 2025) GROUP BY 1
        """,
        cle_role=cle_role,
    ).set_index("annee")

    avis_an = requete_bi(
        """
        SELECT annee, ROUND(SUM(note_sur_5) / NULLIF(SUM(nb_avis), 0), 2) AS note
        FROM semantique.v_avis WHERE annee IN (2024, 2025) GROUP BY 1
        """,
        cle_role=cle_role,
    ).set_index("annee")

    otd_an = requete_bi(
        """
        SELECT annee, ROUND(SUM(colis_a_temps) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS otd
        FROM semantique.v_livraisons WHERE annee IN (2024, 2025) GROUP BY 1
        """,
        cle_role=cle_role,
    ).set_index("annee")

    tk_an = requete_bi(
        """
        SELECT annee,
               ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delai_resolution_heures)::numeric, 1) AS med_h
        FROM semantique.v_tickets
        WHERE annee IN (2024, 2025) AND est_cloture = 1
        GROUP BY 1
        """,
        cle_role=cle_role,
    ).set_index("annee")

    sav_an = requete_bi(
        """
        SELECT annee, ROUND(SUM(nb_tickets) * 100.0 / NULLIF(SUM(nb_commandes), 0), 1) AS tk100
        FROM semantique.v_pression_sav WHERE annee IN (2024, 2025) GROUP BY 1
        """,
        cle_role=cle_role,
    ).set_index("annee")

    panne_4s = requete_bi(
        """
        SELECT ROUND(
            COALESCE(SUM(t.poids_avis_negatif) FILTER (WHERE t.code_theme = 'QUAL_PANNE'), 0) * 100.0
            / NULLIF(COUNT(DISTINCT a.id_avis), 0), 1
        ) AS pct_panne
        FROM semantique.v_avis a
        LEFT JOIN semantique.v_themes_avis t ON t.id_avis = a.id_avis
        WHERE a.a_texte = 1 AND a.date_avis >= DATE '2026-02-01'
        """,
        cle_role=cle_role,
    )

    tr24 = float(vr.loc[2024, "retours"] * 100.0 / vr.loc[2024, "unites"])
    tr25 = float(vr.loc[2025, "retours"] * 100.0 / vr.loc[2025, "unites"])
    nps24, nps25 = float(nps_an.loc[2024, "nps"]), float(nps_an.loc[2025, "nps"])
    nt24, nt25 = float(avis_an.loc[2024, "note"]), float(avis_an.loc[2025, "note"])
    rm24, rm25 = float(remb.loc[2024, "remb_mdh"]), float(remb.loc[2025, "remb_mdh"])
    ot24, ot25 = float(otd_an.loc[2024, "otd"]), float(otd_an.loc[2025, "otd"])
    md24, md25 = float(tk_an.loc[2024, "med_h"]), float(tk_an.loc[2025, "med_h"])
    p24, p25 = float(sav_an.loc[2024, "tk100"]), float(sav_an.loc[2025, "tk100"])
    panne_val = float(panne_4s["pct_panne"].iloc[0] or 0.0)

    # 8 cartes KPI organisées selon les 4 perspectives du Balanced Scorecard
    st.markdown(f"<div style='font-weight:700;color:{NAVY};margin:6px 0 4px 0'>Balanced Scorecard — 8 KPI Directeurs (5 Retardés · 3 Avancés)</div>", unsafe_allow_html=True)
    r1 = st.columns(4)
    carte_kpi(
        r1[0], "KPI-01", "Taux de retour (ventes 2025)", fmt_fr(tr25, 1, " %"),
        f"Cible < 5,5 % · 2024 : {fmt_fr(tr24, 1, ' %')} (+{fmt_fr(tr25 - tr24, 1)} pt)",
        "Alerte" if tr25 > 6.0 else ("Vigilance" if tr25 >= 5.5 else "Atteint"),
    )
    carte_kpi(
        r1[1], "KPI-02", "Net Promoter Score (2025)", fmt_fr(nps25, 1),
        f"Cible > 40,0 · 2024 : {fmt_fr(nps24, 1)} ({fmt_fr(nps25 - nps24, 1)} pts)",
        "Alerte" if nps25 < 35.0 else ("Vigilance" if nps25 < 40.0 else "Atteint"),
    )
    carte_kpi(
        r1[2], "KPI-03", "Note moyenne des avis (/5)", fmt_fr(nt25, 2, " / 5"),
        f"Cible ≥ 3,80 · 2024 : {fmt_fr(nt24, 2)} ({fmt_fr(nt25 - nt24, 2)})",
        "Vigilance" if nt25 < 3.80 else "Atteint",
    )
    carte_kpi(
        r1[3], "KPI-04", "Coût des remboursements (2025)", fmt_fr(rm25, 2, " MDH"),
        f"2024 : {fmt_fr(rm24, 2, ' MDH')} · Enveloppe action : 1,50 MDH",
        "Alerte" if rm25 > 7.5 else "Suivi",
    )

    r2 = st.columns(4)
    carte_kpi(
        r2[0], "KPI-06", "Livraison à temps (OTD 2025)", fmt_fr(ot25, 1, " %"),
        f"Cible ≥ 92 % · 2024 : {fmt_fr(ot24, 1, ' %')} (seuil pénalité 90 %)",
        "Alerte" if ot25 < 88.0 else ("Vigilance" if ot25 < 92.0 else "Atteint"),
    )
    carte_kpi(
        r2[1], "KPI-05", "Délai médian résolution SAV", fmt_fr(md25, 1, " h"),
        f"Cible ≤ 34 h · 2024 : {fmt_fr(md24, 1, ' h')} (+{fmt_fr(md25 - md24, 1)} h)",
        "Vigilance" if md25 > 34.0 else "Atteint",
    )
    carte_kpi(
        r2[2], "KPI-08", "Tickets pour 100 commandes", fmt_fr(p25, 1),
        f"Cible ≤ 8,0 · 2024 : {fmt_fr(p24, 1)} (+{fmt_fr(p25 - p24, 1)})",
        "Alerte" if p25 > 9.0 else "Vigilance",
    )
    carte_kpi(
        r2[3], "KPI-07", "Avis négatifs « Panne » (4 sem.)", fmt_fr(panne_val, 1, " %"),
        "Cible < 4,0 % · Alerte précoce ≥ 6,0 % (table de pont NLP)",
        "Alerte" if panne_val >= 6.0 else ("Vigilance" if panne_val >= 4.0 else "Atteint"),
    )

    # Synthèse "Test des 30 secondes" : identification immédiate de la catégorie et de la région fautives
    cat_diag = requete_bi(
        """
        SELECT categorie,
               ROUND(SUM(unites_retournees) FILTER (WHERE annee = 2024) * 100.0 / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2024), 0), 1) AS t24,
               ROUND(SUM(unites_retournees) FILTER (WHERE annee = 2025) * 100.0 / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2025), 0), 1) AS t25
        FROM semantique.v_ventes_retours WHERE annee IN (2024, 2025)
        GROUP BY categorie ORDER BY (SUM(unites_retournees) FILTER (WHERE annee = 2025) * 100.0 / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2025), 0)) DESC
        """,
        cle_role=cle_role,
    )
    reg_diag = requete_bi(
        """
        SELECT region,
               ROUND(SUM(colis_a_temps) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS otd_s2
        FROM semantique.v_livraisons WHERE annee = 2025 AND semestre = 'S2'
        GROUP BY region ORDER BY otd_s2 ASC
        """,
        cle_role=cle_role,
    )
    pire_cat = cat_diag.iloc[0]
    pire_reg = reg_diag.iloc[0]

    st.markdown(
        f"""<div style="background:#F8FAFC;border:1px solid #CBD5E1;border-left:6px solid {NAVY};border-radius:8px;padding:10px 16px;margin:8px 0">
        <b style="color:{NAVY}">⚡ Points d'attention prioritaires (Diagnostic flash &lt; 30 secondes) :</b>
        <ul style="margin:4px 0 0 0;font-size:13.5px;color:#1E293B">
          <li><b>1. Catégorie en alerte critique — {pire_cat['categorie']}</b> : taux de retour passé de <b>{fmt_fr(pire_cat['t24'], 1, ' %')}</b> à <b>{fmt_fr(pire_cat['t25'], 1, ' %')}</b> en 2025 (concentré sur la gamme <i>Vitalis</i> depuis la bascule fournisseur F07 du 01/03/2025).</li>
          <li><b>2. Région en décrochage logistique & NPS — Région {pire_reg['region']}</b> : livraison à temps tombée à <b>{fmt_fr(pire_reg['otd_s2'], 1, ' %')}</b> au S2 2025 (seuil contractuel : 90 %), tirant le NPS régional vers le bas depuis l'arrivée de <i>SahelLog</i> le 01/07/2025.</li>
        </ul></div>""",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    ev_ret = requete_bi(
        """
        SELECT annee_mois,
               ROUND(SUM(unites_retournees) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS enseigne,
               ROUND(SUM(unites_retournees) FILTER (WHERE categorie = 'Petit électroménager') * 100.0
                     / NULLIF(SUM(unites_vendues) FILTER (WHERE categorie = 'Petit électroménager'), 0), 1) AS pem
        FROM semantique.v_ventes_retours
        WHERE annee_mois >= '2022-01' AND annee_mois <= '2026-01'
        GROUP BY annee_mois ORDER BY annee_mois
        """,
        cle_role=cle_role,
    )
    df_m = ev_ret.melt("annee_mois", ["enseigne", "pem"], var_name="Périmètre", value_name="Taux (%)")
    df_m["Périmètre"] = df_m["Périmètre"].map({"enseigne": "Toutes catégories", "pem": "Petit électroménager"})
    fig1 = px.line(
        df_m, x="annee_mois", y="Taux (%)", color="Périmètre",
        color_discrete_map={"Toutes catégories": NAVY, "Petit électroménager": RED},
        title="Le Petit électroménager décroche brutalement dès mars 2025 (F03 → F07)",
    )
    fig1.add_hline(y=5.5, line_dash="dash", line_color=GREEN, annotation_text="Cible 5,5 %")
    fig1.add_vline(x="2025-03", line_dash="dot", line_color=ORANGE)
    fig1.update_layout(height=360, xaxis_title="Mois de vente", legend_title=None, margin=dict(t=48, b=20))
    c1.plotly_chart(fig1, use_container_width=True)

    ev_otd = requete_bi(
        """
        SELECT annee_mois,
               CASE WHEN region = 'Sud' THEN 'Région Sud' ELSE 'Autres régions' END AS zone,
               ROUND(SUM(colis_a_temps) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS otd
        FROM semantique.v_livraisons
        WHERE annee_mois >= '2024-01'
        GROUP BY 1, 2 ORDER BY 1
        """,
        cle_role=cle_role,
    )
    fig2 = px.line(
        ev_otd, x="annee_mois", y="otd", color="zone", markers=True,
        color_discrete_map={"Autres régions": NAVY, "Région Sud": ORANGE},
        title="Sud : la livraison à temps plonge sous 75 % dès juillet 2025 (SahelLog)",
        labels={"otd": "Livraisons à temps (%)", "annee_mois": "Mois de commande"},
    )
    fig2.add_hline(y=90.0, line_dash="dash", line_color=RED, annotation_text="Seuil contractuel 90 %")
    fig2.update_layout(height=360, legend_title=None, margin=dict(t=48, b=20))
    c2.plotly_chart(fig2, use_container_width=True)


def page_tactique(cle_role: str):
    entete_page(
        "Tableau de bord Tactique — Catégories, Fournisseurs, Logistique & Irritants NLP",
        "Localisation des causes racines par produit, version fournisseur (SCD 2), transporteur et thème pondéré",
        cle_role,
    )
    annee_sel = st.radio("Année d'analyse", [2025, 2024, 2026], horizontal=True, index=0)

    c1, c2 = st.columns(2)
    top_prod = requete_bi(
        """
        SELECT libelle_produit AS produit, categorie,
               SUM(unites_vendues) AS unites,
               ROUND(SUM(unites_retournees) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS taux_retour,
               ROUND(SUM(unites_retournees_defaut) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS taux_defaut
        FROM semantique.v_ventes_retours
        WHERE annee = %s
        GROUP BY sku, libelle_produit, categorie
        HAVING SUM(unites_vendues) >= %s
        ORDER BY taux_retour DESC LIMIT 8
        """,
        params=[annee_sel, 150 if annee_sel != 2026 else 30],
        cle_role=cle_role,
    )
    fig_p = px.bar(
        top_prod.sort_values("taux_retour"), x="taux_retour", y="produit", orientation="h",
        color="taux_defaut", color_continuous_scale=["#64748B", ORANGE, RED],
        text="taux_retour",
        title=f"Top produits par taux de retour en {annee_sel} (couleur = % défaut DEF)",
        labels={"taux_retour": "Taux de retour (%)", "produit": "", "taux_defaut": "Défaut (%)"},
    )
    fig_p.update_traces(texttemplate="%{text:.1f} %", textposition="outside")
    fig_p.update_layout(
        height=370,
        xaxis_range=[0, max(27.0, float(top_prod["taux_retour"].max() or 10) + 5.5)],
        margin=dict(t=48, r=30),
        coloraxis_showscale=False,
    )
    c1.plotly_chart(fig_p, use_container_width=True)

    fourn = requete_bi(
        """
        SELECT code_fournisseur AS fournisseur,
               SUM(unites_vendues) AS unites,
               ROUND(SUM(unites_retournees) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS taux_retour
        FROM semantique.v_ventes_retours
        WHERE annee = %s
        GROUP BY code_fournisseur ORDER BY taux_retour DESC
        """,
        params=[annee_sel],
        cle_role=cle_role,
    )
    fig_f = go.Figure(go.Bar(
        x=fourn["fournisseur"], y=fourn["taux_retour"],
        marker_color=[RED if v > 12 else NAVY for v in fourn["taux_retour"]],
        text=[fmt_fr(v, 1, " %") for v in fourn["taux_retour"]],
        textposition="outside",
    ))
    fig_f.add_hline(y=5.5, line_dash="dash", line_color=GREEN, annotation_text="Cible 5,5 %", annotation_position="top right")
    fig_f.update_layout(
        title=f"Taux de retour {annee_sel} par fournisseur actif à la vente (SCD Type 2)",
        yaxis_title="Taux de retour (%)", yaxis_range=[0, max(26, float(fourn["taux_retour"].max() or 10) + 4)],
        height=370, margin=dict(t=48),
    )
    c2.plotly_chart(fig_f, use_container_width=True)

    c3, c4 = st.columns(2)
    transp = requete_bi(
        """
        SELECT l.transporteur, l.region,
               SUM(l.colis_livres) AS colis,
               ROUND(SUM(l.colis_a_temps) * 100.0 / NULLIF(SUM(l.colis_livres), 0), 1) AS otd_pct,
               ROUND(SUM(l.colis_endommages) * 100.0 / NULLIF(SUM(l.colis_livres), 0), 1) AS casse_pct
        FROM semantique.v_livraisons l
        WHERE l.annee = %s
        GROUP BY 1, 2 ORDER BY otd_pct ASC
        """,
        params=[annee_sel],
        cle_role=cle_role,
    )
    fig_t = px.bar(
        transp, x="region", y="otd_pct", color="transporteur", barmode="group",
        text_auto=".1f", color_discrete_map={"RapidColis": NAVY, "AtlasExpress": BLUE, "SahelLog": RED},
        title=f"Livraison à temps ({annee_sel}) par région et transporteur",
        labels={"otd_pct": "Livraisons à temps (%)", "region": "Région"},
    )
    fig_t.add_hline(y=90.0, line_dash="dash", line_color=RED)
    fig_t.update_layout(height=370, yaxis_range=[50, 102], legend_title=None, margin=dict(t=48))
    c3.plotly_chart(fig_t, use_container_width=True)

    themes = requete_bi(
        """
        SELECT libelle_theme AS theme,
               ROUND(SUM(poids_avis_negatif) FILTER (WHERE annee = 2024), 1) AS "2024",
               ROUND(SUM(poids_avis_negatif) FILTER (WHERE annee = 2025), 1) AS "2025"
        FROM semantique.v_themes_avis
        WHERE annee IN (2024, 2025) AND presence_avis_negatif = 1
        GROUP BY code_theme, libelle_theme
        HAVING COALESCE(SUM(poids_avis_negatif), 0) > 5
        ORDER BY COALESCE(SUM(poids_avis_negatif) FILTER (WHERE annee = 2025), 0) ASC
        """,
        cle_role=cle_role,
    )
    if not themes.empty:
        th_m = themes.melt("theme", ["2024", "2025"], var_name="Année", value_name="Avis négatifs pondérés")
        fig_th = px.bar(
            th_m, x="Avis négatifs pondérés", y="theme", color="Année", barmode="group", orientation="h",
            color_discrete_map={"2024": GREY, "2025": ORANGE},
            title="Thèmes des avis négatifs (2024 vs 2025) — comptage pondéré sans doublon",
            labels={"theme": ""},
        )
        fig_th.update_layout(height=370, legend_title=None, margin=dict(t=48))
        c4.plotly_chart(fig_th, use_container_width=True)
    else:
        c4.info("Aucun thème classifié en base : exécutez le scoring NLP (Lot 6) pour alimenter la table de pont.")


def page_operationnelle(cle_role: str):
    entete_page(
        "Tableau de bord Opérationnel — Service Client & Magasins",
        "Suivi hebdomadaire SAV, signaux précoces de pannes (4 sem. glissantes) et avis négatifs récents à traiter",
        cle_role,
    )

    c1, c2 = st.columns(2)
    hebdo_tk = requete_bi(
        """
        SELECT debut_semaine_iso AS semaine,
               MAX(outil_source) AS outil,
               SUM(nb_tickets) AS tickets,
               ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delai_resolution_heures)::numeric, 1) AS delai_median_h
        FROM semantique.v_tickets
        WHERE debut_semaine_iso >= DATE '2025-09-01' AND debut_semaine_iso <= DATE '2026-02-23'
        GROUP BY 1 ORDER BY 1
        """,
        cle_role=cle_role,
    )
    fig_tk = px.bar(
        hebdo_tk, x="semaine", y="tickets", color="outil",
        color_discrete_map={"helpdesk_v1": NAVY, "helpdesk_v2": ORANGE},
        title="Volume hebdomadaire de tickets ouverts (rupture d'outil au 02/02/2026)",
        labels={"tickets": "Tickets ouverts", "semaine": "Semaine ISO"},
    )
    fig_tk.update_layout(height=340, legend_title=None, margin=dict(t=48))
    c1.plotly_chart(fig_tk, use_container_width=True)

    fig_dl = px.line(
        hebdo_tk, x="semaine", y="delai_median_h", markers=True,
        color_discrete_sequence=[RED],
        title="Délai médian de résolution SAV (heures) — SLA Charte 48 h",
        labels={"delai_median_h": "Délai médian (h)", "semaine": "Semaine ISO"},
    )
    fig_dl.add_hline(y=34.0, line_dash="dash", line_color=GREEN, annotation_text="Cible 34 h")
    fig_dl.add_hline(y=48.0, line_dash="dot", line_color=RED, annotation_text="SLA max 48 h")
    fig_dl.update_layout(height=340, margin=dict(t=48))
    c2.plotly_chart(fig_dl, use_container_width=True)

    g, d = st.columns([1, 1.25])
    with g:
        st.markdown(f"**🚨 Alertes précoces produits — Avis « Panne » (4 dernières semaines)**")
        alertes_prod = requete_bi(
            """
            SELECT a.sku AS "SKU",
                   MAX(a.libelle_produit) AS "Produit",
                   COUNT(DISTINCT a.id_avis) AS "Avis 4 sem.",
                   ROUND(COALESCE(SUM(t.poids_avis_negatif) FILTER (WHERE t.code_theme = 'QUAL_PANNE'), 0), 1) AS "Poids Panne",
                   ROUND(
                       COALESCE(SUM(t.poids_avis_negatif) FILTER (WHERE t.code_theme = 'QUAL_PANNE'), 0) * 100.0
                       / NULLIF(COUNT(DISTINCT a.id_avis), 0), 1
                   ) AS "% Panne"
            FROM semantique.v_avis a
            LEFT JOIN semantique.v_themes_avis t ON t.id_avis = a.id_avis
            WHERE a.a_texte = 1 AND a.date_avis >= DATE '2026-01-25'
            GROUP BY a.sku
            HAVING COUNT(DISTINCT a.id_avis) >= 5
            ORDER BY "% Panne" DESC LIMIT 10
            """,
            cle_role=cle_role,
        )
        st.dataframe(alertes_prod, use_container_width=True, hide_index=True, height=290)

    with d:
        st.markdown("**💬 File des derniers avis négatifs à traiter (textes masqués Loi 09-08, filtrés selon région du rôle)**")
        recents = requete_bi(
            """
            SELECT date_avis AS "Date", region AS "Région", libelle_produit AS "Produit",
                   note_sur_5 AS "Note /5", source_avis AS "Source", texte_masque AS "Verbatim masqué"
            FROM semantique.v_avis
            WHERE est_avis_negatif = 1 AND a_texte = 1 AND NOT est_injection_suspecte
            ORDER BY date_avis DESC, id_avis DESC LIMIT 12
            """,
            cle_role=cle_role,
        )
        st.dataframe(recents, use_container_width=True, hide_index=True, height=290)

    with st.expander("🛡️ Journal d'audit des incidents d'ingestion et de qualité (début 2026)"):
        inc = requete_bi(
            "SELECT date_nuit, flux, fichier, lignes_lues, lignes_chargees, statut, message FROM semantique.v_journal_incidents LIMIT 20",
            cle_role=cle_role,
        )
        st.dataframe(inc, use_container_width=True, hide_index=True)


def main():
    with st.sidebar:
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, use_container_width=True)
        st.markdown(f"<h3 style='color:{NAVY};margin-top:4px;margin-bottom:0'>NovaDar · Voix du Client</h3>", unsafe_allow_html=True)
        st.caption("Plateforme SID, MLOps & Assistant Décisionnel")
        st.divider()

        cle_role = st.selectbox(
            "Profil utilisateur & Droits RBAC/RLS",
            options=list(ROLES_UI.keys()),
            format_func=lambda k: ROLES_UI[k][0],
            index=0,
            help="Détermine le rôle SQL PostgreSQL (filtrage régional security_barrier) et les documents RAG autorisés (public, interne, confidentiel).",
        )

        pages = {
            "strategique": "1. Pilotage Stratégique (BSC)",
            "tactique": "2. Diagnostic Tactique",
            "operationnel": "3. Suivi Opérationnel & SAV",
        }
        assistant_dispo = os.path.exists(os.path.join(os.path.dirname(__file__), "..", "assistant", "page.py"))
        if assistant_dispo:
            pages["assistant"] = "4. Assistant BI & Agent IA"

        choix = st.radio("Espace décisionnel", options=list(pages.keys()), format_func=lambda k: pages[k], index=0)
        st.divider()
        st.markdown(
            "<div style='font-size:12.5px;color:#334155;line-height:1.4'>"
            "<b>Gouvernance Loi 09-08</b><br>"
            "Zéro PII exposée · Couche sémantique unique · Bascule atomique Bleu/Vert"
            "</div>",
            unsafe_allow_html=True,
        )

    if choix == "strategique":
        page_strategique(cle_role)
    elif choix == "tactique":
        page_tactique(cle_role)
    elif choix == "operationnel":
        page_operationnelle(cle_role)
    elif choix == "assistant":
        from assistant.page import page_assistant
        page_assistant(cle_role)


if __name__ == "__main__":
    main()
