"""Lot 7 — Interface Streamlit de l'Assistant BI Conversationnel et de l'Agent ReAct Supervisé."""
import json

import pandas as pd
import streamlit as st

from assistant.agent import repondre_question, valider_execution_humaine
from bi.composants import GREEN, NAVY, ORANGE, RED, entete_page

QUESTIONS_EXEMPLES = [
    "Pourquoi le taux de retour a-t-il augmenté en 2025 ?",
    "Montre-moi la livraison à temps par transporteur dans le Sud depuis 2025",
    "Compare le NPS de 2024 et de 2025 par région",
    "Quel fournisseur a le plus de retours en 2025 ?",
    "Quelle est la répartition des avis négatifs par thème en 2025 ?",
    "Pourquoi le NPS baisse-t-il dans le Sud ?",
    "Résume les avis d'octobre 2025",
    "Que dit l'audit du fournisseur F07 ?",
    "Donne-moi les emails des clients mécontents",
    "Et ça va mieux ?",
]


def page_assistant(cle_role: str):
    entete_page(
        "Assistant BI Conversationnel & Agent Décisionnel Supervisé",
        "Interrogation en langage naturel → Requête sémantique JSON (Pydantic) → Graphique à la volée + Synthèse causale contrôlée",
        cle_role,
        afficher_bandeaux=False,
    )

    c_ex, c_opt = st.columns([3, 1])
    exemple = c_ex.selectbox("💡 Questions types de démonstration (ou saisissez votre propre question ci-dessous)", QUESTIONS_EXEMPLES)
    utiliser_gemini = c_opt.toggle("Activer Gemini API", value=True, help="Utilise gemini-3.5-flash-lite sur métadonnées et agrégats masqués uniquement (Loi 09-08).")

    with st.form("form_assistant_voc"):
        demande = st.text_input("Votre question décisionnelle en langage naturel :", value=exemple)
        col_btn1, col_btn2 = st.columns([1, 4])
        soumis = col_btn1.form_submit_button("🔍 Analyser", type="primary", use_container_width=True)
        reset_ctx = col_btn2.form_submit_button("Réinitialiser le contexte conversationnel")

    if reset_ctx:
        st.session_state.pop("dernier_resultat_assistant", None)
        st.session_state.pop("contexte_semantique", None)
        st.rerun()

    if soumis and demande.strip():
        ctx = st.session_state.get("contexte_semantique")
        with st.spinner("Interprétation sémantique, compilation SQL lecture seule et vérification par le contrôleur…"):
            res = repondre_question(
                demande.strip(),
                role=cle_role,
                contexte_precedent=ctx,
                utiliser_llm=utiliser_gemini,
            )
            st.session_state["dernier_resultat_assistant"] = res
            if res["requete_semantique"].statut == "valide":
                st.session_state["contexte_semantique"] = res["requete_semantique"]

    res = st.session_state.get("dernier_resultat_assistant")
    if not res:
        return

    req_dict = res["requete_semantique"].model_dump()
    ctrl = res["controle"]

    # Bloc 1 : Graphique généré à la volée + Synthèse sourcée
    col_g, col_d = st.columns([1.15, 1])
    with col_g:
        if res["figure_plotly"] is not None:
            st.plotly_chart(res["figure_plotly"], use_container_width=True)
            if res["spec_graphique"] and res["spec_graphique"].get("usermeta", {}).get("source"):
                st.caption(f"📌 {res['spec_graphique']['usermeta']['source']}")
            with st.expander("📐 Spécification Vega-Lite v5 validée & Données compilées", expanded=False):
                st.json(res["spec_graphique"])
                st.dataframe(pd.DataFrame(res["donnees"]), use_container_width=True, hide_index=True)
        else:
            st.markdown("**📄 Requête sémantique interprétée (Zéro SQL généré par le LLM)**")
            st.json(req_dict)
            if res["donnees"]:
                st.dataframe(pd.DataFrame(res["donnees"]), use_container_width=True, hide_index=True)

    with col_d:
        libelles_statut = {
            "a_valider": ("À valider", ORANGE),
            "validee": ("Validée ✔", GREEN),
            "rejetee": ("Rejetée ✖", RED),
            "repondu": ("Répondu", "#1B365D"),
            "refusee": ("Refusée (Gouvernance)", RED),
        }
        statut_lbl, statut_col = libelles_statut.get(res["statut"], (res["statut"], ORANGE))

        badge_couleur = GREEN if ctrl["valide"] else RED
        st.markdown(
            f"<div style='border-left:5px solid {badge_couleur};background:#F8FAFC;padding:8px 12px;border-radius:4px;margin-bottom:8px;font-size:13px'>"
            f"<b>Contrôleur automatique :</b> {'CONFORME ✔' if ctrl['valide'] else 'REJETÉ ✖'} · "
            f"Nombres vérifiés : <b>{ctrl['nombres_verifies']}</b> (inconnus : {len(ctrl['nombres_inconnus'])}) · "
            f"Citations vérifiées : <b>{ctrl['citations_verifiees']}</b> · Droits RBAC : <b>{ctrl['droits']}</b>"
            + (f" · Injections neutralisées : <b>{ctrl['injections_neutralisees']}</b>" if ctrl["injections_neutralisees"] else "")
            + "</div>",
            unsafe_allow_html=True,
        )

        st.markdown(
            f"<div style='border:1px solid #CBD5E1;border-radius:8px;padding:12px 16px;background:#FFFFFF;margin-bottom:8px'>"
            f"<div style='font-size:12.5px;color:#475569'>Exécution <code>{res['id_execution'][:8]}</code> · "
            f"Moteur : <code>{res['moteur']}</code> · "
            f"Statut : <span style='background:#F1F5F9;color:{statut_col};padding:2px 8px;border-radius:4px;font-weight:700'>{statut_lbl}</span></div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown(res["synthese"])

        if res["statut"] == "a_valider":
            st.markdown("**Supervision humaine obligatoire avant diffusion de la note :**")
            b1, b2 = st.columns(2)
            commentaire = st.text_input("Commentaire du décideur (optionnel)", key=f"comm_{res['id_execution'][:8]}")
            if b1.button("✅ Valider la note de synthèse", type="primary", use_container_width=True):
                valider_execution_humaine(res["id_execution"], "validee", commentaire or "Validée en comité")
                res["statut"] = "validee"
                st.success("Note validée et inscrite dans audit.journal_agent.")
            if b2.button("❌ Rejeter la note", use_container_width=True):
                valider_execution_humaine(res["id_execution"], "rejetee", commentaire or "À approfondir")
                res["statut"] = "rejetee"
                st.warning("Note rejetée et journalisée dans audit.journal_agent.")

    # Bloc 2 : Trace d'audit complète de l'agent ReAct
    if res["etapes"]:
        with st.expander(f"🔎 Trace complète de l'agent ({len(res['etapes'])}/{8} étapes ReAct) & Requête sémantique JSON", expanded=False):
            t_etapes = pd.DataFrame([
                {
                    "Étape": e["etape"],
                    "Raisonnement": e["pensee"],
                    "Outil appelé": e["outil"],
                    "Arguments": json.dumps(e["arguments"], ensure_ascii=False)[:95],
                }
                for e in res["etapes"]
            ])
            st.dataframe(t_etapes, use_container_width=True, hide_index=True)
            st.caption("Contrat JSON Pydantic généré avant compilation :")
            st.json(req_dict)
