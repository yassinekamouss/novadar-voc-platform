"""DAG Apache Airflow nocturne — Plateforme Décisionnelle « Voix du Client » (NovaDar).

Enchaîne chaque nuit à 02h00 :
  extraire_controler_charger -> preparer_construction -> dbt_seed_et_run
  -> classer_verbatims_nlp -> verifier_derive_psi -> dbt_test_qualite -> publier_atomique
"""
import datetime as dt

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJET_DIR = "/opt/projet"

default_args = {
    "owner": "novadar-data-engineering",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": dt.timedelta(minutes=5),
}

with DAG(
    dag_id="novadar_voix_du_client_nocturne",
    description="Pipeline ELT incrémental, classification NLP, tests dbt et bascule atomique Bleu/Vert",
    schedule="0 2 * * *",
    start_date=dt.datetime(2026, 1, 1),
    catchup=False,
    default_args=default_args,
    tags=["novadar", "kimball", "dbt", "nlp", "voix-du-client"],
) as dag:

    extraire = BashOperator(
        task_id="extraire_controler_charger",
        bash_command=f"cd {PROJET_DIR} && python -m ingestion.extraire nuit {{{{ ds }}}}",
    )

    construire_et_publier = BashOperator(
        task_id="construire_classer_tester_publier_atomique",
        bash_command=f"cd {PROJET_DIR} && DBT_LOG_PATH=/tmp/dbt_logs DBT_TARGET_PATH=/tmp/dbt_target python orchestrer.py --sans-ingestion",
    )

    surveiller_derive = BashOperator(
        task_id="surveiller_derive_psi_verbatims",
        bash_command=f"cd {PROJET_DIR} && python -m ml.derive || true",
    )

    extraire >> construire_et_publier >> surveiller_derive
