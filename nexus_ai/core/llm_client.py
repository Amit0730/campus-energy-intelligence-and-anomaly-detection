"""Local Language Model Adapter (Ollama / llama.cpp with Qwen3 4B/8B + Honest Fallback)."""

import json
import logging
from typing import Any, Dict, List, Optional
import httpx

from backend.config import get_settings

logger = logging.getLogger("campus_nexus.llm")


class LocalLLMClient:
    """Connects to local Ollama or llama.cpp OpenAI-compatible runtime; never calls paid cloud APIs."""

    def __init__(self):
        self.settings = get_settings()

    def status(self) -> Dict[str, Any]:
        """Probe local Ollama / llama.cpp daemon availability honestly."""
        provider = self.settings.llm_provider
        if provider == "none":
            return {"available": False, "provider": "none", "model": self.settings.llm_model, "reason": "Disabled by configuration"}
        try:
            if provider == "ollama":
                r = httpx.get(f"{self.settings.ollama_url}/api/tags", timeout=1.5)
                if r.status_code == 200:
                    models = [m.get("name", "") for m in r.json().get("models", [])]
                    return {"available": True, "provider": "ollama", "model": self.settings.llm_model, "installed_models": models}
            elif provider == "llamacpp":
                r = httpx.get(f"{self.settings.llamacpp_url}/v1/models", timeout=1.5)
                if r.status_code == 200:
                    return {"available": True, "provider": "llamacpp", "model": self.settings.llm_model, "installed_models": r.json()}
        except Exception as exc:
            return {"available": False, "provider": provider, "model": self.settings.llm_model, "reason": f"Local daemon unreachable: {exc}"}
        return {"available": False, "provider": provider, "model": self.settings.llm_model, "reason": "Local LLM endpoint unavailable"}

    def embed_texts(self, texts: List[str]) -> Optional[List[List[float]]]:
        """Obtain embeddings via local Ollama embedding endpoint if available."""
        if self.settings.llm_provider != "ollama":
            return None
        try:
            vectors = []
            for text in texts:
                r = httpx.post(
                    f"{self.settings.ollama_url}/api/embeddings",
                    json={"model": self.settings.embedding_model, "prompt": text},
                    timeout=3.0,
                )
                if r.status_code != 200:
                    return None
                vectors.append(r.json()["embedding"])
            return vectors
        except Exception:
            return None

    def generate_structured_explanation(
        self,
        system_prompt: str,
        user_query: str,
        evidence: Dict[str, Any],
        tool_schemas: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Generate grounded natural-language explanation using local LLM or transparent deterministic synthesis."""
        st = self.status()
        if st["available"] and self.settings.llm_provider == "ollama":
            try:
                prompt_payload = {
                    "model": self.settings.llm_model,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "num_gpu": 99 if self.settings.resolved_device() == "cuda" else 0,
                    },
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {
                            "role": "user",
                            "content": (
                                f"Question: {user_query}\n\n"
                                f"Verified Backend Evidence (do NOT alter any numbers):\n"
                                f"{json.dumps(evidence, indent=2, default=str)[:4500]}"
                            ),
                        },
                    ],
                }
                if tool_schemas:
                    prompt_payload["tools"] = tool_schemas
                resp = httpx.post(
                    f"{self.settings.ollama_url}/api/chat",
                    json=prompt_payload,
                    timeout=self.settings.llm_timeout_seconds,
                )
                if resp.status_code == 200:
                    msg = resp.json().get("message", {})
                    return {
                        "llm_used": True,
                        "provider": "ollama",
                        "model": self.settings.llm_model,
                        "text": msg.get("content", "").strip(),
                        "tool_calls": msg.get("tool_calls", []),
                    }
            except Exception as exc:
                logger.warning("Local Ollama chat failed, falling back cleanly: %s", exc)

        elif st["available"] and self.settings.llm_provider == "llamacpp":
            try:
                resp = httpx.post(
                    f"{self.settings.llamacpp_url}/v1/chat/completions",
                    json={
                        "model": self.settings.llm_model,
                        "temperature": 0.1,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"Question: {user_query}\n\nEvidence:\n{json.dumps(evidence, default=str)[:4500]}"},
                        ],
                    },
                    timeout=self.settings.llm_timeout_seconds,
                )
                if resp.status_code == 200:
                    text = resp.json()["choices"][0]["message"]["content"].strip()
                    return {"llm_used": True, "provider": "llamacpp", "model": self.settings.llm_model, "text": text, "tool_calls": []}
            except Exception as exc:
                logger.warning("Local llama.cpp chat failed, falling back cleanly: %s", exc)

        # Deterministic verified evidence summary when local LLM daemon is unavailable
        return {
            "llm_used": False,
            "provider": "deterministic_backend_synthesis",
            "model": "none (local LLM unavailable)",
            "text": _deterministic_synthesis(user_query, evidence),
            "tool_calls": [],
        }


def _deterministic_synthesis(query: str, evidence: Dict[str, Any]) -> str:
    """Synthesize a strictly grounded technical summary directly from backend tool outputs."""
    parts = [f"[Verified Backend Synthesis — Local LLM offline] Query: {query or 'Automated Campus Intelligence Cycle'}"]
    if "building_summary" in evidence:
        bs = evidence["building_summary"]
        parts.append(
            f"Building {bs.get('building_id', '')}: mean={bs.get('avg_kwh', 'N/A')} kWh, "
            f"peak={bs.get('peak_kwh', 'N/A')} kWh, EUI={bs.get('eui_kwh_m2_yr', 'N/A')} kWh/m2/yr."
        )
    if "forecast" in evidence:
        fc = evidence["forecast"]
        parts.append(
            f"Forecast ({fc.get('model', 'XGBoost')}, horizon={fc.get('horizon_hours', 24)}h): "
            f"expected_total={fc.get('total_kwh', 'N/A')} kWh, peak={fc.get('peak_kw', 'N/A')} kW."
        )
    if "anomaly_check" in evidence:
        ac = evidence["anomaly_check"]
        parts.append(
            f"Anomaly Sentinel: status={ac.get('status', 'Normal')}, score={ac.get('score', 0)}, "
            f"top_cause={ac.get('likely_cause', 'None')}."
        )
    if "optimization" in evidence:
        op = evidence["optimization"]
        parts.append(
            f"Optimizer ({op.get('status', 'N/A')}): cost_savings_inr={op.get('cost_savings_inr', 0)}, "
            f"peak_reduction_kw={op.get('peak_reduction_kw', 0)}."
        )
    if "rag_sources" in evidence and evidence["rag_sources"]:
        titles = ", ".join(s.get("title", s.get("doc_id", "")) for s in evidence["rag_sources"][:3])
        parts.append(f"Retrieved Knowledge Base Sources: {titles}.")
    return " ".join(parts)
