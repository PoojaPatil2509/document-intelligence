"""Open-source LLM/SLM client over an OpenAI-compatible endpoint.

Works with Ollama (default), vLLM, LM Studio, LocalAI, or any server speaking the
OpenAI Chat Completions API — no proprietary or paid API required. Configure via
LLM_BASE_URL / LLM_MODEL (see app.config).

The model plays the OKF "enrichment agent": it reads a passage and returns
concepts (graph nodes) with links to other concepts (graph edges) as JSON.
"""

from __future__ import annotations

import json

from openai import OpenAI

from app.config import settings
from app.okf.schema import ConceptExtraction

ENRICH_SYSTEM_PROMPT = """\
You convert text into an Open Knowledge Format (OKF) — a graph of concepts.

From the passage, identify the distinct concepts it describes (people,
organizations, locations, products, events, metrics, dates, ideas, etc.). For
each concept produce:
- type: a short Capitalized class name (e.g. Person, Organization, Metric, Event).
- title: the canonical name of the concept.
- description: one concise sentence.
- body: optional extra markdown detail drawn ONLY from the passage.
- tags: a few lowercase keywords.
- links: relationships to OTHER concepts you also return, each as
  {"target": "<the other concept's title>", "relation": "<snake_case verb>"}.

Rules:
- Only use information supported by the passage; do not invent facts.
- Use the most canonical title for each concept (variants go in the body).
- Keep concepts deduplicated: one entry per real-world thing.
- Respond with ONLY a JSON object of the form:
  {"concepts": [{"type": "...", "title": "...", "description": "...",
   "body": "...", "tags": ["..."], "links": [{"target": "...", "relation": "..."}]}]}
- If there is nothing to extract, return {"concepts": []}.\
"""


def _extract_json_object(text: str) -> str:
    """Best-effort: slice out the outermost JSON object from a model reply."""
    start = text.find("{")
    end = text.rfind("}")
    return text[start : end + 1] if start != -1 and end != -1 else "{}"


class LLMClient:
    def __init__(self) -> None:
        self._client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)
        self.model = settings.llm_model

    def extract_concepts(self, text: str) -> ConceptExtraction:
        """Extract OKF concepts (nodes + links) from a passage of text."""
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": ENRICH_SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        content = response.choices[0].message.content or "{}"
        try:
            return ConceptExtraction.model_validate_json(content)
        except Exception:
            try:
                return ConceptExtraction.model_validate_json(_extract_json_object(content))
            except Exception:
                return ConceptExtraction()

    def summarize(self, text: str, *, instructions: str | None = None) -> str:
        directive = instructions or "Summarize the following clearly and concisely."
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": f"{directive}\n\n{text}"}],
            temperature=0,
        )
        return response.choices[0].message.content or ""

    def answer(self, question: str, contexts: list[str]) -> dict:
        """Answer a question grounded in retrieved OKF contexts.

        Open models lack a native citation feature, so sources are numbered and
        the model is asked to cite them inline as [n]; we surface which sources
        it used.
        """
        numbered = "\n\n".join(f"[source {i}]\n{ctx}" for i, ctx in enumerate(contexts))
        system = (
            "Answer the question using only the numbered sources. Cite the sources "
            "that support each statement inline as [n]. If the sources do not "
            "contain the answer, say so."
        )
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"Sources:\n{numbered}\n\nQuestion: {question}"},
            ],
            temperature=0,
        )
        answer_text = response.choices[0].message.content or ""
        import re

        used = sorted({int(n) for n in re.findall(r"\[(?:source\s*)?(\d+)\]", answer_text)})
        return {"answer": answer_text, "cited_sources": used}

    def extract_structured(self, instruction: str, contexts: list[str]) -> object:
        """Extract structured data from contexts per a natural-language instruction.

        Returns parsed JSON (dict/list); falls back to {"raw": <text>} if the model
        does not emit valid JSON.
        """
        sources = "\n\n".join(f"[source {i}]\n{ctx}" for i, ctx in enumerate(contexts))
        system = (
            "Extract the requested information from the sources. Use only the "
            "sources; do not invent data. Respond with ONLY a JSON object."
        )
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"Instruction: {instruction}\n\nSources:\n{sources}"},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        content = response.choices[0].message.content or "{}"
        for candidate in (content, _extract_json_object(content)):
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
        return {"raw": content}
