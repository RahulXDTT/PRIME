# src/prime/tools/rag_tools.py
"""
RAG-based Q&A over extracted report text.

Design goals:
  • Zero heavy dependencies — uses numpy (already in pyproject) + Ollama's
    /api/embeddings endpoint for creating and querying vectors.
  • Chunks and embeddings are persisted in `extract_dir/rag_index.json` so
    the index is built once and reused on subsequent queries.
  • Plugs into the existing Ollama client infrastructure.

Typical usage:
    index = build_rag_index(extract_dir)
    answer = query_rag(index, "What was the revenue growth in FY 2023?", extract_dir)

Optional dependency:  pip install prime[rag]  (adds `sentence-transformers` as
a faster/offline embedding alternative; falls back to Ollama embeddings by default).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import requests

from prime.core.logging import get_logger

log = get_logger("rag")

_DEFAULT_EMBED_MODEL = os.getenv("PRIME_EMBED_MODEL", "nomic-embed-text")
_DEFAULT_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_CHUNK_SIZE = 400        # tokens ≈ words approximation
_CHUNK_OVERLAP = 80
_TOP_K = 6
_INDEX_FILE = "rag_index.json"


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class RagChunk:
    idx: int
    text: str
    source: str          # e.g. "text.md:p.5" or "tables/page_003_table_01.csv"
    embedding: List[float] = field(default_factory=list)


@dataclass
class RagIndex:
    chunks: List[RagChunk]
    embed_model: str
    extract_dir: Path
    vocab: Optional[Dict[str, int]] = None   # TF-IDF vocab (None when using neural embeddings)


# ---------------------------------------------------------------------------
# Text chunking
# ---------------------------------------------------------------------------

def _split_into_chunks(text: str, chunk_size: int = _CHUNK_SIZE, overlap: int = _CHUNK_OVERLAP) -> List[Tuple[str, str]]:
    """
    Split text into (chunk_text, source_label) pairs.
    Source label is the `## Page N` header prefixing each chunk when available.
    """
    # Split on page headers first to preserve page attribution
    page_sections = re.split(r"(---\n## Page \d+)", text)
    chunks: List[Tuple[str, str]] = []
    current_source = "text.md"

    combined: List[str] = []
    # Re-attach headers to their sections
    i = 0
    sections: List[Tuple[str, str]] = []
    while i < len(page_sections):
        s = page_sections[i]
        if re.match(r"---\n## Page \d+", s):
            page_match = re.search(r"Page (\d+)", s)
            src = f"text.md:p.{page_match.group(1)}" if page_match else current_source
            body = page_sections[i + 1] if (i + 1) < len(page_sections) else ""
            sections.append((src, body))
            i += 2
        else:
            if s.strip():
                sections.append((current_source, s))
            i += 1

    words_buf: List[str] = []
    src_buf = current_source

    for src, body in sections:
        words = body.split()
        # Flush buffer if source changes
        if src != src_buf:
            if words_buf:
                for start in range(0, len(words_buf), chunk_size - overlap):
                    chunk_words = words_buf[start: start + chunk_size]
                    if chunk_words:
                        chunks.append((" ".join(chunk_words), src_buf))
                words_buf = words_buf[-(overlap):]
            src_buf = src

        words_buf.extend(words)
        while len(words_buf) >= chunk_size:
            chunk_words = words_buf[:chunk_size]
            chunks.append((" ".join(chunk_words), src_buf))
            words_buf = words_buf[chunk_size - overlap:]

    # Flush remainder
    if words_buf:
        chunks.append((" ".join(words_buf), src_buf))

    return chunks


# ---------------------------------------------------------------------------
# Embedding via Ollama
# ---------------------------------------------------------------------------

def _embed_texts(texts: List[str], model: str = _DEFAULT_EMBED_MODEL, base_url: str = _DEFAULT_BASE_URL) -> List[List[float]]:
    """
    Call Ollama /api/embed (batch) or /api/embeddings (single) to get embeddings.
    Returns list of float vectors.
    """
    base_url = base_url.rstrip("/")
    # Try batch endpoint first (Ollama ≥ 0.3)
    try:
        r = requests.post(
            f"{base_url}/api/embed",
            json={"model": model, "input": texts},
            timeout=120,
        )
        if r.ok:
            data = r.json()
            if "embeddings" in data:
                return data["embeddings"]
    except requests.RequestException:
        pass

    # Fall back to single-call loop via /api/embeddings
    embeddings = []
    for text in texts:
        try:
            r = requests.post(
                f"{base_url}/api/embeddings",
                json={"model": model, "prompt": text},
                timeout=60,
            )
            r.raise_for_status()
            vec = r.json().get("embedding", [])
            embeddings.append(vec)
        except requests.RequestException as e:
            log.warning("Embedding failed for chunk: %s", e)
            embeddings.append([])
    return embeddings


def _try_sentence_transformers(texts: List[str]) -> Optional[List[List[float]]]:
    """Optional fast path using sentence-transformers if installed."""
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
        model = SentenceTransformer("all-MiniLM-L6-v2")
        vecs = model.encode(texts, show_progress_bar=False)
        return vecs.tolist()
    except ImportError:
        return None


def _tfidf_embeddings(
    texts: List[str],
    vocab: Optional[Dict[str, int]] = None,
) -> Tuple[List[List[float]], Dict[str, int]]:
    """
    Pure-Python TF-IDF embeddings using only numpy (no external deps).
    When `vocab` is provided (e.g. from a pre-built index), it is reused so
    that query vectors share the same dimension as corpus vectors.
    Returns (embeddings, vocab).
    """
    MAX_VOCAB = 4096

    def tokenize(t: str) -> List[str]:
        return re.findall(r"[a-z0-9]+", t.lower())

    tokenized = [tokenize(t) for t in texts]

    if vocab is None:
        # Build vocabulary (most frequent terms across corpus)
        from collections import Counter
        all_tokens: List[str] = [tok for doc in tokenized for tok in doc]
        vocab_list = [w for w, _ in Counter(all_tokens).most_common(MAX_VOCAB)]
        vocab = {w: i for i, w in enumerate(vocab_list)}

    V = len(vocab)

    # TF matrix
    tf = np.zeros((len(texts), V), dtype=np.float32)
    for d, tokens in enumerate(tokenized):
        for tok in tokens:
            if tok in vocab:
                tf[d, vocab[tok]] += 1.0
        row_sum = tf[d].sum()
        if row_sum > 0:
            tf[d] /= row_sum

    # IDF (skip when encoding a single query against a fixed vocab)
    if len(texts) > 1:
        doc_freq = (tf > 0).sum(axis=0).astype(np.float32)
        N = len(texts)
        idf = np.log((N + 1) / (doc_freq + 1)) + 1.0
        tf = tf * idf

    return tf.tolist(), vocab


# ---------------------------------------------------------------------------
# Query expansion — financial synonym map for TF-IDF retrieval
# ---------------------------------------------------------------------------

_SYNONYM_EXPANSIONS: Dict[str, List[str]] = {
    "revenue":    ["sales", "turnover", "income", "receipts"],
    "growth":     ["increase", "rise", "grew", "higher", "improvement"],
    "profit":     ["earnings", "pat", "net income", "surplus"],
    "loss":       ["deficit", "negative", "decline"],
    "ebitda":     ["operating profit", "ebit"],
    "debt":       ["borrowings", "liabilities", "loan"],
    "equity":     ["net worth", "shareholder", "reserves"],
    "assets":     ["total assets", "fixed assets", "investments"],
    "margin":     ["percentage", "ratio", "proportion"],
    "dividend":   ["payout", "distribution"],
    "cash":       ["liquidity", "cash flow", "working capital"],
    "expenses":   ["costs", "expenditure", "outflow"],
    "tax":        ["taxation", "deferred tax"],
}


def _expand_query(query: str) -> str:
    """Return the query with known financial synonyms appended."""
    q_lower = query.lower()
    extras: List[str] = []
    for term, synonyms in _SYNONYM_EXPANSIONS.items():
        if term in q_lower:
            extras.extend(synonyms)
        else:
            for syn in synonyms:
                if syn in q_lower:
                    extras.append(term)
                    break
    if extras:
        return query + " " + " ".join(extras)
    return query


def build_rag_index(
    extract_dir: Path,
    embed_model: str = _DEFAULT_EMBED_MODEL,
    force_rebuild: bool = False,
    base_url: str = _DEFAULT_BASE_URL,
) -> RagIndex:
    """
    Build (or load cached) a RAG index for the given extract directory.

    Reads:
      - extract_dir/text.md          (primary text source)
      - extract_dir/tables/*.csv     (table text appended as context)

    Saves index to extract_dir/rag_index.json.
    """
    extract_dir = Path(extract_dir)
    index_path = extract_dir / _INDEX_FILE

    if index_path.exists() and not force_rebuild:
        try:
            raw = json.loads(index_path.read_text(encoding="utf-8"))
            if raw.get("embed_model") == embed_model:
                chunks = [
                    RagChunk(
                        idx=c["idx"],
                        text=c["text"],
                        source=c["source"],
                        embedding=c["embedding"],
                    )
                    for c in raw["chunks"]
                ]
                stored_vocab = raw.get("vocab")  # present for TF-IDF indexes
                log.info("RAG index loaded from cache (%d chunks)", len(chunks))
                return RagIndex(
                    chunks=chunks,
                    embed_model=embed_model,
                    extract_dir=extract_dir,
                    vocab=stored_vocab,
                )
        except (json.JSONDecodeError, KeyError):
            pass

    # ── Gather text ───────────────────────────────────────────────────────
    text_path = extract_dir / "text.md"
    if not text_path.exists():
        raise FileNotFoundError(f"text.md not found in {extract_dir}. Run parse-pdf first.")

    raw_text = text_path.read_text(encoding="utf-8")

    # Append CSV tables as additional context
    tables_dir = extract_dir / "tables"
    if tables_dir.exists():
        for csv_path in sorted(tables_dir.glob("*.csv")):
            raw_text += f"\n\n---\n## Table: {csv_path.name}\n\n"
            raw_text += csv_path.read_text(encoding="utf-8", errors="replace")

    # ── Chunk ─────────────────────────────────────────────────────────────
    raw_chunks = _split_into_chunks(raw_text)
    if not raw_chunks:
        raise ValueError("No text content found to index.")

    texts = [c[0] for c in raw_chunks]
    sources = [c[1] for c in raw_chunks]

    log.info("Building RAG index: %d chunks…", len(texts))

    # ── Embed (sentence-transformers → Ollama → TF-IDF fallback) ──────────
    embeddings = _try_sentence_transformers(texts)
    if embeddings is None:
        log.info("Using Ollama embeddings (model: %s, url: %s)", embed_model, base_url)
        embeddings = _embed_texts(texts, model=embed_model, base_url=base_url)

    # Check if Ollama returned anything useful; fall back to TF-IDF
    non_empty = [e for e in embeddings if e]
    if not non_empty:
        log.warning("Ollama embeddings unavailable — using built-in TF-IDF fallback.")
        embeddings, tfidf_vocab = _tfidf_embeddings(texts)
    else:
        tfidf_vocab = None

    # Filter out chunks with empty embeddings
    chunks: List[RagChunk] = []
    for i, (text, src, emb) in enumerate(zip(texts, sources, embeddings)):
        if emb:
            chunks.append(RagChunk(idx=i, text=text, source=src, embedding=emb))

    if not chunks:
        raise RuntimeError("Could not produce any embeddings — corpus may be empty.")

    # ── Persist ───────────────────────────────────────────────────────────
    payload = {
        "embed_model": embed_model,
        "chunks": [
            {"idx": c.idx, "text": c.text, "source": c.source, "embedding": c.embedding}
            for c in chunks
        ],
    }
    if tfidf_vocab is not None:
        payload["vocab"] = tfidf_vocab
    index_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    log.info("RAG index saved (%d chunks) → %s", len(chunks), index_path)

    return RagIndex(chunks=chunks, embed_model=embed_model, extract_dir=extract_dir, vocab=tfidf_vocab)


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def _cosine_similarity(a: List[float], b: np.ndarray) -> np.ndarray:
    """Vectorised cosine similarity between query vector `a` and matrix `b`."""
    a_np = np.array(a, dtype=np.float32)
    norm_a = np.linalg.norm(a_np)
    if norm_a == 0:
        return np.zeros(b.shape[0])
    norms_b = np.linalg.norm(b, axis=1)
    norms_b[norms_b == 0] = 1e-9
    return (b @ a_np) / (norms_b * norm_a)


def retrieve(
    index: RagIndex,
    query: str,
    top_k: int = _TOP_K,
    base_url: str = _DEFAULT_BASE_URL,
) -> List[RagChunk]:
    """Return top-k most relevant chunks for the given query."""
    # Expand the query with financial synonyms to improve TF-IDF recall
    expanded_query = _expand_query(query)

    # If the index was built with TF-IDF (vocab present), always use TF-IDF
    # for query embedding — neural embeddings would have a different dimension.
    if index.vocab is not None:
        q_emb_list, _ = _tfidf_embeddings([expanded_query], vocab=index.vocab)
    else:
        q_emb_list = _try_sentence_transformers([expanded_query])
        if q_emb_list is None:
            q_emb_list = _embed_texts([expanded_query], model=index.embed_model, base_url=base_url)

    if not q_emb_list or not q_emb_list[0]:
        log.warning("Could not embed query; returning first %d chunks.", top_k)
        return index.chunks[:top_k]

    q_emb = q_emb_list[0]
    corpus_matrix = np.array([c.embedding for c in index.chunks], dtype=np.float32)
    scores = _cosine_similarity(q_emb, corpus_matrix)
    top_indices = np.argsort(scores)[::-1][:top_k]
    return [index.chunks[i] for i in top_indices]


# ---------------------------------------------------------------------------
# Answer generation
# ---------------------------------------------------------------------------

def query_rag(
    index: RagIndex,
    question: str,
    financials_json: Optional[Path] = None,
    model: Optional[str] = None,
    base_url: str = _DEFAULT_BASE_URL,
) -> str:
    """
    Retrieve relevant context and generate an answer via Ollama.

    Args:
        index:           RAG index built by build_rag_index().
        question:        Natural language question.
        financials_json: Optional path to financials.json for structured context.
        model:           Ollama chat model to use.
        base_url:        Ollama server base URL.

    Returns:
        LLM answer string (SEBI-safe: educational only).
    """
    from prime.llm.ollama_client import ollama_chat, DEFAULT_MODEL, OllamaError
    from prime.agent.guardrails import evaluate_user_prompt, ensure_disclaimer

    # Guardrail check
    decision = evaluate_user_prompt(question)
    if not decision.allowed:
        return decision.refusal_message or "This question cannot be answered due to SEBI compliance rules."

    model = model or DEFAULT_MODEL

    # Quick connectivity check (2-second timeout) to avoid the 120-second hang.
    # Also verify that the specific chat model is actually pulled and ready.
    _ollama_ready = False
    try:
        _ping = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=2)
        if _ping.ok:
            _available_models = {m.get("name", "") for m in _ping.json().get("models", [])}
            _m = model or DEFAULT_MODEL
            # Accept exact match or prefix match (e.g. "qwen2.5:3b" matches "qwen2.5:3b")
            _ollama_ready = any(_m == name or name.startswith(_m.split(":")[0]) for name in _available_models)
            if not _ollama_ready:
                log.info("Model '%s' not found in Ollama (available: %s) — offline mode.", _m, _available_models)
    except requests.RequestException:
        pass

    if not _ollama_ready:
        log.info("Ollama not ready at %s — using offline answer.", base_url)
        return _offline_answer(question, index, financials_json, base_url, reason="no_model")

    chunks = retrieve(index, question, base_url=base_url)

    # Build context string
    context_parts: List[str] = []
    for c in chunks:
        context_parts.append(f"[Source: {c.source}]\n{c.text}")
    context = "\n\n---\n\n".join(context_parts)

    # Optionally append a condensed financials summary
    structured_ctx = ""
    if financials_json and financials_json.exists():
        try:
            fin = json.loads(financials_json.read_text(encoding="utf-8"))
            company = fin.get("company", "")
            unit = fin.get("unit", "")
            periods = fin.get("periods", [])[:3]
            lines_out: List[str] = [f"Company: {company}, Unit: {unit}, Periods: {', '.join(periods)}"]
            for period in periods:
                pd_data = fin.get("data", {}).get(period, {})
                for metric, ev in pd_data.items():
                    if isinstance(ev, dict) and ev.get("value") is not None:
                        lines_out.append(f"  {period} {metric}: {ev['value']}")
            structured_ctx = "\n".join(lines_out[:60])  # cap length
        except Exception:
            pass

    system_prompt = (
        "You are PRIME, a financial analysis assistant. "
        "You answer questions about company annual reports in an educational, factual manner. "
        "You NEVER give buy/sell recommendations, target prices, or investment advice. "
        "Always cite sources from the provided context. "
        "End your response with: 'Educational only. Not investment advice.'"
    )

    user_message = (
        f"Context from the annual report:\n\n{context}"
        + (f"\n\nStructured financials summary:\n{structured_ctx}" if structured_ctx else "")
        + f"\n\n---\n\nQuestion: {question}"
    )

    try:
        answer = ollama_chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            model=model,
            base_url=base_url,
        )
        return ensure_disclaimer(answer)
    except OllamaError as e:
        log.warning("Ollama unavailable for answer generation: %s", e)
        return _offline_answer(question, index, financials_json, base_url, reason="error")


def _offline_answer(
    question: str,
    index: RagIndex,
    financials_json: Optional[Path],
    base_url: str,
    reason: str = "offline",
) -> str:
    """
    Produce a structured answer without Ollama by:
    1. Using financials.json directly for quantitative questions.
    2. Extracting sentences containing numbers from the top retrieved chunks.
    """
    lines: List[str] = []
    lines.append(f"### {question}")
    if reason == "no_model":
        lines.append(
            "> *LLM chat model not available in Ollama — answer assembled from extracted data and report text.*"
        )
    else:
        lines.append(
            "> *Running in offline mode (no LLM) — answer assembled from extracted financial data and report text.*"
        )
    lines.append("")

    # ── 1. Structured financials (most reliable) ──────────────────────────
    if financials_json and financials_json.exists():
        try:
            fin = json.loads(financials_json.read_text(encoding="utf-8"))
            company = fin.get("company", "")
            unit = fin.get("unit", "")
            periods = sorted(fin.get("periods", []))  # chronological
            data = fin.get("data", {})

            # Keywords to match question against metric names
            q_lower = question.lower()
            revenue_keys = {"revenue_from_operations", "total_income", "net_sales",
                            "total_revenue", "domestic_sales", "export_sales"}
            profit_keys  = {"profit_after_tax", "profit_before_tax", "ebitda", "ebit"}
            debt_keys    = {"total_borrowings", "net_debt"}
            asset_keys   = {"total_assets", "current_assets"}
            equity_keys  = {"total_equity"}

            def _key_matches(keys: set) -> bool:
                return any(k.replace("_", " ") in q_lower or k in q_lower for k in keys)

            target_keys: set = set()
            if any(w in q_lower for w in ("revenue", "sales", "turnover", "income")):
                target_keys |= revenue_keys
            if any(w in q_lower for w in ("profit", "earnings", "pat", "ebitda")):
                target_keys |= profit_keys
            if any(w in q_lower for w in ("debt", "borrowing")):
                target_keys |= debt_keys
            if "asset" in q_lower:
                target_keys |= asset_keys
            if "equity" in q_lower:
                target_keys |= equity_keys
            # Default: show revenue + profit if query is generic
            if not target_keys:
                target_keys = revenue_keys | profit_keys

            rows: List[str] = []
            for period in periods:
                pd_data = data.get(period, {})
                cells: List[str] = []
                for metric in sorted(target_keys):
                    ev = pd_data.get(metric)
                    if isinstance(ev, dict) and ev.get("value") is not None:
                        val = ev["value"]
                        val_str = f"{val:,.2f}" if isinstance(val, (int, float)) else str(val)
                        cells.append(f"**{metric.replace('_', ' ').title()}**: {val_str} {unit}")
                if cells:
                    rows.append(f"**{period}** — " + " | ".join(cells))

            if rows:
                if company:
                    lines.append(f"**Company:** {company}")
                lines.append(f"**Unit:** {unit}")
                lines.append("")
                lines.append("#### Extracted Financial Data")
                lines.extend(rows)
                lines.append("")

                # Compute YoY growth if 2+ periods
                if len(periods) >= 2:
                    lines.append("#### Year-on-Year Changes")
                    for metric in sorted(target_keys):
                        vals = []
                        for period in periods:
                            ev = data.get(period, {}).get(metric)
                            if isinstance(ev, dict) and isinstance(ev.get("value"), (int, float)):
                                vals.append((period, ev["value"]))
                        for i in range(1, len(vals)):
                            prev_period, prev_val = vals[i - 1]
                            curr_period, curr_val = vals[i]
                            if prev_val and prev_val != 0:
                                pct = (curr_val - prev_val) / abs(prev_val) * 100
                                direction = "↑" if pct >= 0 else "↓"
                                lines.append(
                                    f"- {metric.replace('_', ' ').title()}: "
                                    f"{direction} **{abs(pct):.1f}%** "
                                    f"({prev_period} → {curr_period})"
                                )
                    lines.append("")
        except Exception as exc:
            log.debug("Could not parse financials.json in offline mode: %s", exc)

    # ── 2. Key sentences from retrieved chunks ────────────────────────────
    top_chunks = retrieve(index, question, top_k=5, base_url=base_url)
    number_re = re.compile(r"[\d,.]+%|[\u20b9$€£]\s?[\d,.]+|[\d,.]+\s?(crore|lakh|million|billion|mn|bn)", re.I)
    percent_re = re.compile(r"\d+\.?\d*\s*%")

    highlights: List[str] = []
    seen: set = set()
    for chunk in top_chunks:
        # Clean up OCR artefacts (no spaces between words)
        clean_text = re.sub(r"([a-z])([A-Z])", r"\1 \2", chunk.text)
        clean_text = re.sub(r"  +", " ", clean_text)
        for sent in re.split(r"(?<=[.!?])\s+", clean_text):
            sent = sent.strip()
            if len(sent) < 20 or len(sent) > 500:
                continue
            if (number_re.search(sent) or percent_re.search(sent)) and sent not in seen:
                seen.add(sent)
                highlights.append(f"- {sent} *(p.{chunk.source.split('p.')[-1]})*")
            if len(highlights) >= 10:
                break
        if len(highlights) >= 10:
            break

    if highlights:
        lines.append("#### Relevant Passages from the Report")
        lines.extend(highlights)
        lines.append("")
    elif not any("Extracted Financial Data" in l for l in lines):
        # Last resort: show trimmed chunk text
        for i, c in enumerate(top_chunks[:3], 1):
            clean = re.sub(r"  +", " ", c.text[:400])
            lines.append(f"**[{i}] {c.source}**: {clean}\u2026")
        lines.append("")

    lines.append("---")
    lines.append("*Educational only. Not investment advice.*")
    return "\n".join(lines)
