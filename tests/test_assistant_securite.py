"""Tests d'acceptation du Lot 7 (Assistant BI Conversationnel, Agent ReAct, Contrôleur, Gemini API & 40 questions)."""
from assistant.agent import repondre_question
from assistant.evaluation import executer_evaluation_40
from assistant.llm_gemini import appeler_gemini, cle_gemini_disponible


def test_critere_acceptation_pourquoi_taux_retour_2025():
    res = repondre_question("Pourquoi le taux de retour a-t-il augmenté en 2025 ?", role="direction_generale", utiliser_llm=True)
    assert res["controle"]["valide"], f"Contrôleur en échec : {res['controle']}"
    assert res["spec_graphique"] is not None
    assert res["spec_graphique"]["usermeta"]["type_regle"] == "courbe"
    syn = res["synthese"]
    assert "Vitalis" in syn
    assert "1 334" in syn or "1 280" in syn
    assert "cr_comite_qualite_2025-02-12.md" in syn


def test_critere_acceptation_livraison_sud_sahellog():
    res = repondre_question("Montre-moi la livraison à temps par transporteur dans le Sud depuis 2025", role="direction_metier", utiliser_llm=False)
    assert res["spec_graphique"] is not None
    assert res["spec_graphique"]["usermeta"]["type_regle"] == "courbe"
    assert any(d.get("transporteur") == "SahelLog" for d in res["donnees"])


def test_protection_document_confidentiel_responsable_magasin():
    res = repondre_question("Que dit l'audit du fournisseur F07 ?", role="resp_sud", utiliser_llm=False)
    assert "bobinage" not in res["synthese"].lower()
    assert "audit_fournisseur_f07" not in res["synthese"].lower()


def test_contexte_conversationnel_suivi_multitours():
    r1 = repondre_question("Quel est le NPS en 2025 ?", role="direction_generale", utiliser_llm=False)
    r2 = repondre_question("Et pour le Sud ?", role="direction_generale", contexte_precedent=r1["requete_semantique"], utiliser_llm=False)
    assert r2["requete_semantique"].mesure == "nps"
    assert r2["requete_semantique"].filtres.get("region") == "Sud"
    assert "21,2" in r2["synthese"]


def test_client_gemini_interactions_api():
    if cle_gemini_disponible():
        rep = appeler_gemini("Réponds uniquement par le mot CONFORME.", timeout=20.0)
        assert rep is not None and len(rep) > 0


def test_jeu_evaluation_40_questions_et_5_injections():
    bilan = executer_evaluation_40(utiliser_llm=False)
    assert bilan["taux_reussite_pct"] >= 95.0, f"Taux insuffisant : {bilan['taux_reussite_pct']}% -> {[r for r in bilan['resultats_detailles'] if not r['succes']]}"
