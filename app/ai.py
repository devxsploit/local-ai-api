import os

import httpx
from fastapi import HTTPException

from .schemas import Pair

MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")


def ask_model(question: str) -> str:
    try:
        for budget in (1024, 2048):
            response = httpx.post(
                "http://127.0.0.1:11434/api/generate",
                json={
                    "model": MODEL,
                    "prompt": question,
                    "stream": False,
                    "options": {"num_predict": budget},
                },
                timeout=httpx.Timeout(240, connect=5),
                trust_env=False,
            )
            if response.status_code == 404:
                raise HTTPException(
                    503, f"Install the local model with ollama pull {MODEL}"
                )
            response.raise_for_status()
            data = response.json()
            if data["done"] is not True:
                raise ValueError
            if data.get("done_reason") != "length":
                break
        else:
            raise HTTPException(
                502,
                "Answer reached the length limit. Ask for a shorter answer. Nothing saved.",
            )
        pair = Pair(question=question, answer=data["response"])
    except httpx.TimeoutException:
        raise HTTPException(504, "Local generation timed out.")
    except httpx.RequestError:
        raise HTTPException(503, "Check that Ollama is running locally.")
    except (httpx.HTTPStatusError, KeyError, TypeError, ValueError):
        raise HTTPException(502, "Ollama returned an invalid response.")
    return pair.answer
