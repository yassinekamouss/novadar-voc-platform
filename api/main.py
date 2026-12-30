"""Lot 6 — Microservice FastAPI conteneurisé de classification des verbatims Voix du Client (< 200 ms).

Expose :
  - GET  /health        : état du modèle chargé et version MLflow
  - POST /predict       : masquage PII Loi 09-08 + prédiction multi-label calibrée + poids table de pont + termes contributifs
  - POST /predict_batch : classification vectorisée d'un lot de verbatims
"""
import os
import time
from contextlib import asynccontextmanager

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ml.inference_utils import (
    ARTIFACT_DIR,
    extraire_termes_lot,
    masquer_texte,
    predire_avec_seuils,
)

STATE: dict = {}


class RequeteVerbatim(BaseModel):
    texte: str = Field(..., min_length=1, max_length=5000, description="Texte brut ou masqué du client")
    note_sur_5: float | None = Field(default=None, ge=1.0, le=5.0, description="Note éventuelle sur 5")


class ThemePredit(BaseModel):
    code_theme: str
    probabilite: float
    poids_pont: float
    termes_contributifs: str


class ReponseClassification(BaseModel):
    texte_masque: str
    polarite: str
    themes: list[ThemePredit]
    version_modele: str
    latence_ms: float


class RequeteBatch(BaseModel):
    items: list[RequeteVerbatim] = Field(..., min_length=1, max_length=500)


def charger_modele_si_present():
    chemin = os.path.join(ARTIFACT_DIR, 'classifieur_themes.joblib')
    if os.path.exists(chemin):
        STATE['bundle'] = joblib.load(chemin)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    charger_modele_si_present()
    yield


app = FastAPI(
    title="NovaDar VoC — API Intelligence Textuelle",
    version="1.0.0",
    description="Classification multi-label calibrée des thèmes et polarité avec masquage Loi 09-08.",
    lifespan=lifespan,
)


def _classer_liste(items: list[RequeteVerbatim]) -> list[ReponseClassification]:
    t0 = time.perf_counter()
    if 'bundle' not in STATE:
        charger_modele_si_present()
    if 'bundle' not in STATE:
        raise HTTPException(status_code=503, detail="Modèle NLP non encore entraîné (exécuter python -m ml.entrainer).")

    b = STATE['bundle']
    textes_masques = [masquer_texte(it.texte) for it in items]
    X_mat = b['vectoriseur'].transform(textes_masques)
    probas = np.column_stack([m.predict_proba(X_mat)[:, 1] for m in b['modeles_calibres']])
    preds = predire_avec_seuils(probas, b['classes'], b['seuils'])
    termes = extraire_termes_lot(textes_masques, preds, b['vec_explicatif'], b['clf_explicatif'])
    pols_auto = b['clf_polarite'].predict(textes_masques)
    latence_unitaire = round((time.perf_counter() - t0) * 1000.0 / max(len(items), 1), 2)

    sorties = []
    for i, it in enumerate(items):
        if it.note_sur_5 is not None:
            pol = 'negatif' if it.note_sur_5 <= 2.0 else ('neutre' if it.note_sur_5 < 4.0 else 'positif')
        else:
            pol = str(pols_auto[i])
        idx_th = np.where(preds[i] == 1)[0]
        poids = round(1.0 / len(idx_th), 4)
        th_objs = [
            ThemePredit(
                code_theme=b['classes'][j],
                probabilite=round(float(probas[i, j]), 4),
                poids_pont=poids,
                termes_contributifs=termes[i][k_pos],
            )
            for k_pos, j in enumerate(idx_th)
        ]
        sorties.append(ReponseClassification(
            texte_masque=textes_masques[i],
            polarite=pol,
            themes=th_objs,
            version_modele=b['version_modele'],
            latence_ms=latence_unitaire,
        ))
    return sorties


@app.get("/health")
def health():
    if 'bundle' not in STATE:
        charger_modele_si_present()
    charge = 'bundle' in STATE
    return {
        "status": "ok" if charge else "waiting_for_model",
        "version_modele": STATE['bundle']['version_modele'] if charge else None,
        "nb_themes": len(STATE['bundle']['classes']) if charge else 0,
    }


@app.post("/predict", response_model=ReponseClassification)
def predict(req: RequeteVerbatim):
    return _classer_liste([req])[0]


@app.post("/predict_batch", response_model=list[ReponseClassification])
def predict_batch(req: RequeteBatch):
    return _classer_liste(req.items)
