"""Utilitaires légers d'inférence et de masquage PII Loi 09-08 partagés entre l'API, le batch scorer et l'assistant.

Isolé de MLflow/pandas pour maintenir une image Docker `nlp-api` minimale.
"""
import os
import re

import numpy as np

ARTIFACT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'artifacts')

EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
TEL_RE = re.compile(r'(?:(?:\+212|00212)\s*[5-7]\d{8}|\b0[5-7]\d{8}\b)')


def masquer_texte(texte: str) -> str:
    t = EMAIL_RE.sub('[COURRIEL]', str(texte or ''))
    return TEL_RE.sub('[TÉLÉPHONE]', t)


def predire_avec_seuils(probas: np.ndarray, classes: list[str], seuils: dict[str, float]) -> np.ndarray:
    preds = np.zeros_like(probas, dtype=int)
    for j, code in enumerate(classes):
        preds[:, j] = (probas[:, j] >= seuils[code]).astype(int)
    sans_theme = np.where(preds.sum(axis=1) == 0)[0]
    for idx in sans_theme:
        preds[idx, int(np.argmax(probas[idx]))] = 1
    return preds


def extraire_termes_lot(textes: list[str], preds: np.ndarray, vec_expl, clf_expl, top_k: int = 3) -> list[list[str]]:
    """Extrait de manière vectorisée les n-grammes les plus contributifs par texte et par thème prédit."""
    X_mots = vec_expl.transform(textes).tocsr()
    vocab = np.array(vec_expl.get_feature_names_out())
    coefs = np.vstack([est.coef_[0] for est in clf_expl.estimators_])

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
