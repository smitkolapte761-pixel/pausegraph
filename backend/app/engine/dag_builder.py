from __future__ import annotations

import re
from collections import Counter
from io import BytesIO

import networkx as nx
from pydantic import BaseModel, Field
from pypdf import PdfReader

from app.models import CausalEdge, ConceptNode
from app.providers.opencode_provider import get_opencode_provider

_STOPWORDS = {
    "the", "and", "for", "that", "with", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "they", "their", "them", "been", "being",
    "into", "when", "where", "which", "while", "what", "will", "would", "could",
    "should", "than", "then", "also", "only", "more", "most", "some", "such",
    "each", "very", "just", "over", "under", "about", "after", "before", "because",
    "there", "these", "those", "through", "between", "within", "without", "using",
    "used", "uses", "make", "makes", "does", "every", "all", "can", "may", "one",
    "two", "new", "its", "it", "is", "in", "on", "at", "to", "of", "as", "by", "or",
}

_CAUSAL_MARKERS = [
    "because", "therefore", "so", "thus", "causes", "leads to", "prevents",
    "allows", "enables", "turning", "preserves", "ensures", "requires", "when",
    "once", "finally", "crucially", "however", "instead", "results in",
]


class _GeneratedDAG(BaseModel):
    nodes: list[ConceptNode] = Field(min_length=4, max_length=12)
    edges: list[CausalEdge] = Field(min_length=3, max_length=18)


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_bytes))
    parts: list[str] = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            parts.append(txt.strip())
    return "\n\n".join(parts)


def _slugify(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:28]
    return slug or fallback


def _extract_keywords(sentence: str, limit: int = 7) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9+/-]*", sentence.lower())
    filtered = [t for t in tokens if len(t) >= 3 and t not in _STOPWORDS and not t.isdigit()]
    counts = Counter(filtered)
    ordered = []
    seen = set()
    for t in filtered:
        if t not in seen:
            ordered.append(t)
            seen.add(t)
    ordered.sort(key=lambda w: (-counts[w], -len(w)))
    return ordered[:limit]


def _short_title(sentence: str, idx: int) -> str:
    kws = _extract_keywords(sentence, limit=3)
    if kws:
        return " ".join(k.replace("_", " ").title() for k in kws[:3])
    return f"Step {idx + 1}"


def build_dag_deterministic(title: str, notes: str, max_nodes: int = 8) -> tuple[list[ConceptNode], list[CausalEdge]]:
    """Deterministic zero-API-key causal DAG builder from structured/prose notes."""
    clean = re.sub(r"\s+", " ", notes).strip()
    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", clean) if len(s.strip()) >= 25]
    if not raw_sentences:
        raw_sentences = [clean[:240] or title]

    # Prioritize sentences with causal connectors while preserving narrative order
    scored = []
    for idx, sent in enumerate(raw_sentences):
        low = sent.lower()
        bonus = sum(1 for m in _CAUSAL_MARKERS if m in low)
        scored.append((idx, bonus, sent))

    if len(scored) > max_nodes:
        keep_indices = {
            x[0]
            for x in sorted(scored, key=lambda x: (-x[1], x[0]))[:max_nodes]
        }
        keep_indices.add(0)
        keep_indices.add(len(scored) - 1)
        selected = [x[2] for x in scored if x[0] in sorted(keep_indices)[:max_nodes]]
    else:
        selected = [x[2] for x in scored]

    nodes: list[ConceptNode] = []
    used_ids: set[str] = set()
    for idx, sent in enumerate(selected[:max_nodes]):
        label = _short_title(sent, idx)
        nid = _slugify(label, f"step_{idx + 1}")
        while nid in used_ids:
            nid = f"{nid}_{idx}"
        used_ids.add(nid)
        kws = _extract_keywords(sent, limit=8)
        nodes.append(
            ConceptNode(
                id=nid,
                label=label,
                short_desc=sent[:140] + ("..." if len(sent) > 140 else ""),
                keywords=kws,
                level=idx,
                drill_prompt=f"In 20 seconds, explain '{label}' in your own words and state how it connects to the next step.",
            )
        )

    edges: list[CausalEdge] = []
    for i in range(len(nodes) - 1):
        src = nodes[i]
        dst = nodes[i + 1]
        shared = [k for k in dst.keywords if len(k) >= 4][:4]
        mech_label = " ".join(shared[:3]) if shared else "leads to"
        edges.append(
            CausalEdge(
                source=src.id,
                target=dst.id,
                mechanism_label=mech_label,
                mechanism_keywords=list(dict.fromkeys(shared + src.keywords[:2]))[:6],
            )
        )

    return validate_dag(nodes, edges)


def validate_dag(
    nodes: list[ConceptNode], edges: list[CausalEdge]
) -> tuple[list[ConceptNode], list[CausalEdge]]:
    """Ensure node IDs are unique, edges reference valid nodes, and graph stays acyclic."""
    dedup_nodes: list[ConceptNode] = []
    seen: set[str] = set()
    for i, n in enumerate(nodes):
        nid = _slugify(n.id or n.label, f"node_{i}")
        while nid in seen:
            nid = f"{nid}_{i}"
        seen.add(nid)
        dedup_nodes.append(n.model_copy(update={"id": nid}))

    valid_ids = {n.id for n in dedup_nodes}
    g = nx.DiGraph()
    for n in dedup_nodes:
        g.add_node(n.id)

    clean_edges: list[CausalEdge] = []
    seen_pairs: set[tuple[str, str]] = set()
    for e in edges:
        if e.source not in valid_ids or e.target not in valid_ids or e.source == e.target:
            continue
        pair = (e.source, e.target)
        if pair in seen_pairs:
            continue
        g.add_edge(e.source, e.target)
        if not nx.is_directed_acyclic_graph(g):
            g.remove_edge(e.source, e.target)
            continue
        seen_pairs.add(pair)
        clean_edges.append(e)

    # Recompute topological levels cleanly
    for level_idx, layer in enumerate(nx.topological_generations(g)):
        layer_set = set(layer)
        for i, n in enumerate(dedup_nodes):
            if n.id in layer_set:
                dedup_nodes[i] = n.model_copy(update={"level": level_idx})

    return dedup_nodes, clean_edges


def build_concept_dag(
    title: str,
    notes: str,
    use_opencode: bool = True,
) -> tuple[list[ConceptNode], list[CausalEdge], str]:
    """Build a 6-10 node causal DAG via OpenCode free model, with deterministic local fallback."""
    if not use_opencode:
        nodes, edges = build_dag_deterministic(title, notes)
        return nodes, edges, "local-deterministic"

    prompt = (
        "You are a technical curriculum architect. Extract a crisp 6-to-8 node directed acyclic causal "
        "concept graph (DAG) from the study notes below. Return ONLY valid JSON (no markdown, no explanation) "
        "matching this exact schema:\n"
        '{"nodes":[{"id":"snake_case","label":"3-4 Word Title","short_desc":"One concise sentence",'
        '"keywords":["lowercase","terms"],"level":0,"drill_prompt":"20-second recall question"}],'
        '"edges":[{"source":"node_id","target":"node_id","mechanism_label":"short causal verb phrase",'
        '"mechanism_keywords":["bridge","terms"]}]}\n'
        f"Topic title: {title}\nNotes:\n{notes[:4500]}"
    )

    provider = get_opencode_provider()
    result, source = provider.generate_json(
        prompt=prompt,
        schema=_GeneratedDAG,
        fallback=lambda: None,
        timeout_s=35,
    )
    if result is None:
        nodes, edges = build_dag_deterministic(title, notes)
        return nodes, edges, "local-deterministic"

    nodes, edges = validate_dag(result.nodes, result.edges)
    if len(nodes) < 3:
        nodes, edges = build_dag_deterministic(title, notes)
        return nodes, edges, "local-deterministic"
    return nodes, edges, source
