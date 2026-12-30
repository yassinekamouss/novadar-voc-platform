"""Lot 6 — Classification batch vectorisée haute performance des verbatims vers `or.fait_theme_verbatim`.

Classe tous les avis (avec texte), tickets SAV et verbatims NPS non encore scorés par la version active du modèle,
calcule pour chaque prédiction ses termes les plus contributifs et son poids 1/K, puis alimente PostgreSQL par COPY.
"""
import io
import os

import joblib
import numpy as np
import pandas as pd
import psycopg2
from dotenv import load_dotenv

from ml.inference_utils import ARTIFACT_DIR, extraire_termes_lot, predire_avec_seuils

load_dotenv()
DSN = os.environ.get('VOC_DSN', 'host=localhost port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev')
SCHEMA_OR = os.environ.get('VOC_SCHEMA_OR', 'or')


def extraire_termes_lot(textes: list[str], preds: np.ndarray, vec_expl, clf_expl, top_k: int = 3) -> list[list[str]]:
    """Extrait de manière vectorisée les n-grammes les plus contributifs par texte et par thème prédit."""
    X_mots = vec_expl.transform(textes).tocsr()
    vocab = np.array(vec_expl.get_feature_names_out())
    coefs = np.vstack([est.coef_[0] for est in clf_expl.estimators_])  # (n_classes, n_vocab)

    resultat = []
    for i in range(X_mots.shape[0]):
        debut, fin = X_mots.indptr[i], X_mots.indptr[i + 1]
        cols = X_mots.indices[debut:fin]
        vals = X_mots.data[debut:fin]
        themes_i = np.where(preds[i] == 1)[0]
        termes_par_theme = []
        for j in themes_i:
            if len(cols) == 0:
                termes_par_theme.append('')
                continue
            scores = vals * coefs[j, cols]
            ordre = np.argsort(-scores)[:top_k]
            retenus = [vocab[cols[idx]] for idx in ordre if scores[idx] > 0]
            if not retenus and len(ordre) > 0:
                retenus = [vocab[cols[ordre[0]]]]
            termes_par_theme.append(', '.join(retenus))
        resultat.append(termes_par_theme)
    return resultat


def scorer_nouveaux_verbatims() -> int:
    chemin_modele = os.path.join(ARTIFACT_DIR, 'classifieur_themes.joblib')
    bundle = joblib.load(chemin_modele)
    version = bundle['version_modele']
    classes = bundle['classes']
    seuils = bundle['seuils']
    vec = bundle['vectoriseur']
    modeles_cal = bundle['modeles_calibres']
    vec_expl = bundle['vec_explicatif']
    clf_expl = bundle['clf_explicatif']
    clf_pol = bundle['clf_polarite']

    with psycopg2.connect(DSN) as c:
        requete = f"""
        SELECT a.id_avis AS id_verbatim, 'avis'::text AS type_source, a.texte_masque AS texte,
               CASE WHEN a.note_sur_5 <= 2 THEN 'negatif' WHEN a.note_sur_5 = 3 THEN 'neutre' ELSE 'positif' END AS polarite_connue
        FROM "{SCHEMA_OR}".fait_avis a
        WHERE a.a_texte = 1
          AND NOT EXISTS (
              SELECT 1 FROM "{SCHEMA_OR}".fait_theme_verbatim f
              WHERE f.id_verbatim = a.id_avis AND f.type_source = 'avis' AND f.version_modele = %s
          )
        UNION ALL
        SELECT t.id_ticket, 'ticket'::text, t.description_masquee, NULL::text
        FROM "{SCHEMA_OR}".fait_ticket t
        WHERE length(trim(t.description_masquee)) > 0
          AND NOT EXISTS (
              SELECT 1 FROM "{SCHEMA_OR}".fait_theme_verbatim f
              WHERE f.id_verbatim = t.id_ticket AND f.type_source = 'ticket' AND f.version_modele = %s
          )
        UNION ALL
        SELECT n.id_reponse, 'nps'::text, n.verbatim_masque,
               CASE WHEN n.score_brut <= 6 THEN 'negatif' WHEN n.score_brut <= 8 THEN 'neutre' ELSE 'positif' END
        FROM "{SCHEMA_OR}".fait_reponse_nps n
        WHERE n.a_verbatim = 1
          AND NOT EXISTS (
              SELECT 1 FROM "{SCHEMA_OR}".fait_theme_verbatim f
              WHERE f.id_verbatim = n.id_reponse AND f.type_source = 'nps' AND f.version_modele = %s
          )
        """
        df = pd.read_sql(requete, c, params=[version, version, version])

    if df.empty:
        print(f"Aucun nouveau verbatim à classer pour {version} dans {SCHEMA_OR}.")
        return 0

    textes = df['texte'].tolist()
    X_mat = vec.transform(textes)
    probas = np.column_stack([m.predict_proba(X_mat)[:, 1] for m in modeles_cal])
    preds = predire_avec_seuils(probas, classes, seuils)
    termes = extraire_termes_lot(textes, preds, vec_expl, clf_expl)

    # Polarité prédite uniquement lorsque aucune note explicite n'est disponible (tickets)
    polarites = df['polarite_connue'].copy()
    masque_sans_pol = polarites.isna()
    if masque_sans_pol.any():
        polarites.loc[masque_sans_pol] = clf_pol.predict(df.loc[masque_sans_pol, 'texte'].tolist())

    lignes_out = []
    for i in range(len(df)):
        id_v = df['id_verbatim'].iloc[i]
        tsrc = df['type_source'].iloc[i]
        pol = polarites.iloc[i]
        themes_idx = np.where(preds[i] == 1)[0]
        poids = round(1.0 / len(themes_idx), 4)
        for k_pos, j in enumerate(themes_idx):
            lignes_out.append((
                id_v,
                tsrc,
                classes[j],
                round(float(probas[i, j]), 4),
                poids,
                pol,
                termes[i][k_pos],
                version,
            ))

    df_out = pd.DataFrame(lignes_out, columns=[
        'id_verbatim', 'type_source', 'code_theme', 'probabilite',
        'poids', 'polarite_predite', 'termes_contributifs', 'version_modele',
    ])

    buf = io.StringIO()
    df_out.to_csv(buf, index=False, header=False)
    buf.seek(0)

    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.copy_expert(
            f"""
            COPY "{SCHEMA_OR}".fait_theme_verbatim (
                id_verbatim, type_source, code_theme, probabilite,
                poids, polarite_predite, termes_contributifs, version_modele
            ) FROM STDIN WITH (FORMAT csv)
            """,
            buf,
        )
    print(f"Scoring NLP terminé : {len(df)} verbatims classés -> {len(df_out)} lignes écrites dans {SCHEMA_OR}.fait_theme_verbatim.")
    return len(df_out)


if __name__ == '__main__':
    scorer_nouveaux_verbatims()
