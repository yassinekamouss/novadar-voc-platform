"""Tests automatisés du Lot 6 (Intelligence Textuelle, API FastAPI < 200 ms, Table de pont pondérée & Dérive PSI)."""
import json
import os

import psycopg2
from fastapi.testclient import TestClient

from api.main import app
from ml.inference_utils import ARTIFACT_DIR

DSN = os.environ.get("VOC_DSN", "host=localhost port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev")


def test_f1_macro_superieur_cible_085_et_erreurs_annotation():
    chemin = os.path.join(ARTIFACT_DIR, "resultats_benchmark.json")
    assert os.path.exists(chemin)
    res = json.load(open(chemin, encoding="utf-8"))
    assert res["f1_macro_champion"] >= 0.85, f"F1 macro trop bas : {res['f1_macro_champion']}"
    assert res["f1_macro_champion"] > res["f1_macro_baseline"]
    assert res["nb_erreurs_annotation_suspectees"] >= 10


def test_api_fastapi_latence_200ms_masquage_pii_et_explications():
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200 and h.json()["status"] == "ok"

        r = client.post("/predict", json={
            "texte": "Le moteur s'est arrêté au bout de 4 jours. Temps d'attente au téléphone beaucoup trop long. Appelez-moi au 0612345678 ou test@exemple.ma.",
            "note_sur_5": 1.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["latence_ms"] < 200.0
        assert "[TÉLÉPHONE]" in body["texte_masque"]
        assert "[COURRIEL]" in body["texte_masque"]
        assert "0612345678" not in body["texte_masque"]
        codes = {t["code_theme"] for t in body["themes"]}
        assert "QUAL_PANNE" in codes
        assert abs(sum(t["poids_pont"] for t in body["themes"]) - 1.0) < 0.01
        assert all(len(t["termes_contributifs"]) > 0 for t in body["themes"])


def test_table_de_pont_ponderee_sans_double_comptage():
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.execute("SELECT count(*) FROM semantique.v_avis WHERE annee = 2025 AND est_avis_negatif = 1 AND a_texte = 1")
        attendu = cur.fetchone()[0]
        cur.execute(
            "SELECT ROUND(SUM(poids_avis_negatif)), SUM(presence_avis_negatif) "
            "FROM semantique.v_themes_avis WHERE annee = 2025 AND presence_avis_negatif = 1"
        )
        somme_ponderee, somme_naive = cur.fetchone()
        assert int(somme_ponderee) == attendu
        assert int(somme_naive) > attendu, "Le comptage naïf multi-thèmes doit dépasser le comptage pondéré."


def test_detection_derive_psi_fevrier_2026():
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.execute(
            """
            SELECT max(psi)
            FROM semantique.v_surveillance_derive
            WHERE flux = 'tickets' AND variable = 'longueur_description'
              AND semaine >= DATE '2026-02-02' AND etat = 'derive_critique'
            """
        )
        max_psi = cur.fetchone()[0]
        assert max_psi is not None and max_psi > 0.25
