"""Client sécurisé pour l'API Gemini Interactions (`gemini-3.5-flash-lite`) conforme à la Loi 09-08.

Garanties d'ingénierie :
  - Clé lue exclusivement depuis l'environnement (`.env` ignoré par Git, jamais en dur).
  - Garde-fou sortant Loi 09-08 : tout texte envoyé à l'API externe est passé au filtre de masquage PII avant l'appel HTTP.
  - Extraction robuste de la réponse JSON ou textuelle depuis le format `v1beta/interactions`.
"""
import json
import os
import re
from typing import Any

import httpx
from dotenv import load_dotenv

from ml.inference_utils import masquer_texte

load_dotenv()

GEMINI_API_URL = os.environ.get("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta/interactions")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def cle_gemini_disponible() -> bool:
    cle = os.environ.get("GEMINI_API_KEY", "").strip()
    return bool(cle and cle != "your_gemini_api_key_here")


def _extraire_texte_interaction(payload: Any) -> str:
    """Extrait récursivement le texte généré par le modèle depuis la réponse de l'API Gemini Interactions."""
    if isinstance(payload, dict):
        # Priorité aux champs de sortie directs (`outputs`, `steps`, `candidates`)
        for champ in ("outputs", "steps", "candidates"):
            if champ in payload and payload[champ]:
                morceaux = []
                for elem in payload[champ]:
                    t = _extraire_texte_interaction(elem)
                    if t:
                        morceaux.append(t)
                if morceaux:
                    return "\n".join(morceaux).strip()
        if payload.get("type") in ("thought", "thinking"):
            return ""
        if "text" in payload and isinstance(payload["text"], str):
            return payload["text"]
        for k, v in payload.items():
            if k not in ("id", "model", "status", "object", "created", "updated", "service_tier", "usage", "role"):
                t = _extraire_texte_interaction(v)
                if t:
                    return t
    elif isinstance(payload, list):
        morceaux = [_extraire_texte_interaction(x) for x in payload]
        return "\n".join(m for m in morceaux if m).strip()
    return ""


def appeler_gemini(prompt: str, timeout: float = 25.0) -> str | None:
    """Appelle `v1beta/interactions` sur un prompt préalablement purgé de toute PII (Loi 09-08)."""
    if not cle_gemini_disponible():
        return None
    cle = os.environ["GEMINI_API_KEY"].strip()
    prompt_securise = masquer_texte(prompt)
    try:
        r = httpx.post(
            GEMINI_API_URL,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": cle,
            },
            json={
                "model": GEMINI_MODEL,
                "input": prompt_securise,
            },
            timeout=timeout,
        )
        if r.status_code != 200:
            return None
        data = r.json()
        texte = _extraire_texte_interaction(data)
        return texte.strip() or None
    except Exception:
        return None


def extraire_json_llm(texte: str | None) -> dict | None:
    """Extrait proprement un objet JSON depuis une réponse LLM (avec ou sans bloc markdown ```json)."""
    if not texte:
        return None
    nettoye = re.sub(r"^```(?:json)?\s*|\s*```$", "", texte.strip(), flags=re.I | re.M)
    debut = nettoye.find("{")
    fin = nettoye.rfind("}")
    if debut != -1 and fin > debut:
        try:
            return json.loads(nettoye[debut : fin + 1])
        except json.JSONDecodeError:
            return None
    return None
