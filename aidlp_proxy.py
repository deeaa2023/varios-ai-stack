"""
aidlp_proxy.py — Proxy DLP minimaliste
Intercepte les requêtes OpenAI-compatible, filtre les données
sensibles avec Presidio, puis forward vers LiteLLM.
"""

import os
import yaml
import logging
from fastapi import FastAPI, Request, Response
import httpx
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

logging.basicConfig(level=os.getenv("DLP_LOG_LEVEL", "INFO"))
logger = logging.getLogger("aidlp")

app = FastAPI(title="DLP Proxy", version="1.0")

TARGET_URL  = os.getenv("TARGET_URL", "http://litellm:4000")
BLOCK_MODE  = os.getenv("DLP_BLOCK_MODE", "mask")  # mask | block | log

# Chargement config DLP
with open("/app/config.yaml") as f:
    config = yaml.safe_load(f)

enabled_entities = config.get("entities", [
    "PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD",
    "IBAN_CODE", "IP_ADDRESS", "NRP", "LOCATION",
    "DATE_TIME", "MEDICAL_LICENSE",
])

analyzer  = AnalyzerEngine()
anonymizer = AnonymizerEngine()


def scrub_text(text: str) -> tuple[str, list]:
    """Analyse et masque les données sensibles dans un texte."""
    if not text:
        return text, []

    results = analyzer.analyze(text=text, entities=enabled_entities, language="fr")
    # Retry en anglais si rien trouvé
    if not results:
        results = analyzer.analyze(text=text, entities=enabled_entities, language="en")

    if not results:
        return text, []

    operators = {e: OperatorConfig("replace", {"new_value": f"[{e}]"})
                 for e in enabled_entities}
    cleaned = anonymizer.anonymize(text=text, analyzer_results=results,
                                   operators=operators).text
    return cleaned, results


def scrub_messages(messages: list) -> tuple[list, int]:
    """Parcourt tous les messages et masque les données sensibles."""
    scrubbed = []
    total_hits = 0
    for msg in messages:
        content = msg.get("content", "")
        if isinstance(content, str):
            clean, hits = scrub_text(content)
            total_hits += len(hits)
            scrubbed.append({**msg, "content": clean})
        else:
            scrubbed.append(msg)
    return scrubbed, total_hits


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, path: str):
    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    # Traitement DLP sur les requêtes de chat
    if path in ("v1/chat/completions", "chat/completions") and body:
        import json
        try:
            payload = json.loads(body)
            messages = payload.get("messages", [])
            clean_messages, hits = scrub_messages(messages)

            if hits > 0:
                logger.warning(f"DLP: {hits} entité(s) sensible(s) détectée(s) dans la requête")

                if BLOCK_MODE == "block":
                    return Response(
                        content=json.dumps({
                            "error": {
                                "message": "Requête bloquée : données sensibles détectées.",
                                "type": "dlp_violation",
                                "code": 400
                            }
                        }),
                        status_code=400,
                        media_type="application/json"
                    )

            # Mode mask ou log : on remplace et on continue
            payload["messages"] = clean_messages
            body = json.dumps(payload).encode()
            headers["content-length"] = str(len(body))

        except Exception as e:
            logger.error(f"DLP parse error: {e}")

    # Forward vers LiteLLM
    async with httpx.AsyncClient(timeout=120) as client:
        url = f"{TARGET_URL}/{path}"
        resp = await client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
            params=request.query_params,
        )

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=dict(resp.headers),
        media_type=resp.headers.get("content-type"),
    )


@app.get("/health")
async def health():
    return {"status": "ok", "dlp_mode": BLOCK_MODE}
