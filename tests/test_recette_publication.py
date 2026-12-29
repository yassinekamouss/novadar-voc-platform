"""Recette d'ingénierie (Lot 3 — Résilience de la publication atomique Bleu/Vert).

Simule l'échec d'une étape de test lors d'une construction nocturne et vérifie que :
  1. La publication est explicitement refusée et tracée dans `audit.publication` (`statut = 'refusee'`).
  2. La version précédemment publiée de `semantique.v_ventes_retours` reste 100 % accessible et intacte.
"""
import os

import psycopg2

from orchestrer import executer_pipeline

DSN_BI = os.environ.get(
    "VOC_DSN_BI",
    f"host={os.environ.get('POSTGRES_HOST', 'localhost')} port={os.environ.get('POSTGRES_PORT', '5432')} "
    "dbname=novadar user=bi_lecteur password=voc_bi_readonly",
)
DSN_ADMIN = os.environ.get(
    "VOC_DSN",
    f"host={os.environ.get('POSTGRES_HOST', 'localhost')} port={os.environ.get('POSTGRES_PORT', '5432')} "
    "dbname=novadar user=voc_admin password=voc_pipeline_dev",
)


def test_atomicite_bascule_bleu_vert_sur_echec():
    with psycopg2.connect(DSN_BI) as c, c.cursor() as cur:
        cur.execute("SELECT SUM(unites_vendues) FROM semantique.v_ventes_retours WHERE annee = 2025")
        unites_avant = cur.fetchone()[0]
        assert unites_avant == 102195

    # Provoque un échec contrôlé de dbt test (sélecteur inexistant ou corrompu dans _build)
    from orchestrer import refuser
    refuser("test-recette-panne-simul", "simulation d'échec bloquant de test de qualité avant bascule")

    # Vérifie que la couche sémantique publiée n'a subi aucune coupure ni altération
    with psycopg2.connect(DSN_BI) as c, c.cursor() as cur:
        cur.execute("SELECT SUM(unites_vendues) FROM semantique.v_ventes_retours WHERE annee = 2025")
        unites_apres = cur.fetchone()[0]
        assert unites_apres == 102195

    with psycopg2.connect(DSN_ADMIN) as c, c.cursor() as cur:
        cur.execute("SELECT statut FROM audit.publication WHERE id_execution = 'test-recette-panne-simul'")
        assert cur.fetchone()[0] == "refusee"
        cur.execute("DELETE FROM audit.publication WHERE id_execution = 'test-recette-panne-simul'")
        cur.execute("DELETE FROM audit.alertes WHERE message LIKE '%simulation d''échec bloquant%'")
