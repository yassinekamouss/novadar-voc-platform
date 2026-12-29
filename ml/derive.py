"""Lot 6 — Surveillance MLOps de la dérive des données textuelles par indice PSI (Population Stability Index).

Surveille chaque semaine à partir d'octobre 2025 par rapport à la référence janvier–septembre 2025 :
  1. Longueur des descriptions de tickets SAV -> détecte la troncature du nouvel outil Helpdesk v2 le 02/02/2026 (PSI >> 0,25).
  2. Part de la plateforme externe EchoAvis et distribution des thèmes prédits sur les avis clients.
"""
import os

import numpy as np
import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()
DSN = os.environ.get('VOC_DSN', 'host=localhost port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev')
SEUIL_PSI = 0.25


def calculer_psi_continu(ref: np.ndarray, cur: np.ndarray, quantiles: int = 8) -> float:
    bornes = np.unique(np.quantile(ref, np.linspace(0, 1, quantiles + 1)))
    bornes[0] = -np.inf
    bornes[-1] = np.inf
    p_ref, _ = np.histogram(ref, bins=bornes)
    p_cur, _ = np.histogram(cur, bins=bornes)
    eps = 1e-4
    r = np.clip(p_ref / max(len(ref), 1), eps, 1.0)
    c = np.clip(p_cur / max(len(cur), 1), eps, 1.0)
    return float(np.sum((c - r) * np.log(c / r)))


def calculer_psi_categoriel(ref: pd.Series, cur: pd.Series, categories: list[str]) -> float:
    eps = 1e-4
    r_cnt = ref.value_counts()
    c_cnt = cur.value_counts()
    r = np.array([max(r_cnt.get(k, 0) / max(len(ref), 1), eps) for k in categories])
    c = np.array([max(c_cnt.get(k, 0) / max(len(cur), 1), eps) for k in categories])
    r /= r.sum()
    c /= c.sum()
    return float(np.sum((c - r) * np.log(c / r)))


def evaluer_derive():
    with psycopg2.connect(DSN) as c:
        tk = pd.read_sql(
            """
            SELECT date_ouverture, debut_semaine_iso AS semaine, longueur_description, outil_source
            FROM semantique.v_tickets
            WHERE date_ouverture >= DATE '2025-01-01'
            """,
            c,
        )
        av = pd.read_sql(
            """
            SELECT date_avis, debut_semaine_iso AS semaine, source_avis, longueur_texte
            FROM semantique.v_avis
            WHERE date_avis >= DATE '2025-01-01' AND a_texte = 1
            """,
            c,
        )
        th = pd.read_sql(
            """
            SELECT date_avis, debut_semaine_iso AS semaine, code_theme
            FROM semantique.v_themes_avis
            WHERE date_avis >= DATE '2025-01-01'
            """,
            c,
        )

    ref_tk = tk[tk['date_ouverture'] < pd.Timestamp('2025-10-01').date()]['longueur_description'].values
    suivi_tk = tk[tk['semaine'] >= pd.Timestamp('2025-10-06').date()]

    enregistrements = []
    for sem, grp in suivi_tk.groupby('semaine'):
        if len(grp) < 10:
            continue
        psi = round(calculer_psi_continu(ref_tk, grp['longueur_description'].values), 4)
        etat = 'derive_critique' if psi >= SEUIL_PSI else ('vigilance' if psi >= 0.10 else 'stable')
        detail = (
            f"Longueur médiane={int(grp['longueur_description'].median())} car. "
            f"(réf.={int(np.median(ref_tk))} car., outil={grp['outil_source'].mode().iloc[0]})"
        )
        enregistrements.append((sem, 'tickets', 'longueur_description', psi, SEUIL_PSI, etat, detail))

    if not th.empty:
        tous_themes = sorted(th['code_theme'].unique().tolist())
        ref_th = th[th['date_avis'] < pd.Timestamp('2025-10-01').date()]['code_theme']
        for sem, grp in th[th['semaine'] >= pd.Timestamp('2025-10-06').date()].groupby('semaine'):
            if len(grp) < 20:
                continue
            psi_th = round(calculer_psi_categoriel(ref_th, grp['code_theme'], tous_themes), 4)
            etat = 'derive_critique' if psi_th >= SEUIL_PSI else ('vigilance' if psi_th >= 0.10 else 'stable')
            enregistrements.append((sem, 'avis', 'distribution_themes_predits', psi_th, SEUIL_PSI, etat, f"n={len(grp)} thèmes prédits"))

    ref_src = av[av['date_avis'] < pd.Timestamp('2025-10-01').date()]['source_avis']
    for sem, grp in av[av['semaine'] >= pd.Timestamp('2025-10-06').date()].groupby('semaine'):
        if len(grp) < 20:
            continue
        psi_src = round(calculer_psi_categoriel(ref_src, grp['source_avis'], ['site', 'EchoAvis']), 4)
        etat = 'derive_critique' if psi_src >= SEUIL_PSI else ('vigilance' if psi_src >= 0.10 else 'stable')
        part_echo = round(100.0 * (grp['source_avis'] == 'EchoAvis').mean(), 1)
        enregistrements.append((sem, 'avis', 'plateforme_source_avis', psi_src, SEUIL_PSI, etat, f"Part EchoAvis={part_echo} %"))

    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.execute('TRUNCATE audit.surveillance_modele')
        cur.executemany(
            """
            INSERT INTO audit.surveillance_modele (semaine, flux, variable, psi, seuil, etat, detail)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            enregistrements,
        )
        critiques = [e for e in enregistrements if e[5] == 'derive_critique']
        for sem, flux, var, psi, _, _, det in critiques:
            cur.execute(
                """
                INSERT INTO audit.alertes (date_evenement, niveau, flux, message)
                SELECT %s, 'critique', %s, %s
                WHERE NOT EXISTS (
                    SELECT 1 FROM audit.alertes WHERE date_evenement = %s AND flux = %s AND message LIKE %s
                )
                """,
                (sem, f'ml_derive_{flux}', f'Dérive PSI={psi:.2f} (>= 0.25) sur {var} : {det}', sem, f'ml_derive_{flux}', f'%{var}%'),
            )

    df_res = pd.DataFrame(enregistrements, columns=['semaine', 'flux', 'variable', 'psi', 'seuil', 'etat', 'detail'])
    crit = df_res[df_res['etat'] == 'derive_critique']
    print(f"Surveillance PSI mise à jour : {len(df_res)} points hebdomadaires calculés, {len(crit)} alertes de dérive critique.")
    if not crit.empty:
        print(crit.to_string(index=False))
    return df_res


if __name__ == '__main__':
    evaluer_derive()
