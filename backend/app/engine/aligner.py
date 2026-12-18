from __future__ import annotations

import re
from dataclasses import dataclass

from app.config import EDGE_MECHANISM_THRESHOLD, NODE_COVERAGE_THRESHOLD
from app.models import (
    CausalEdge,
    ConceptNode,
    DSPProfile,
    DisfluencyEvent,
    EdgeAlignment,
    EdgeStatus,
    NodeAlignment,
    NodeStatus,
    WordTimestamp,
)


@dataclass
class AlignThresholds:
    node_coverage: float = NODE_COVERAGE_THRESHOLD
    edge_mechanism: float = EDGE_MECHANISM_THRESHOLD
    stumble_pre_pad_s: float = 0.65
    stumble_post_pad_s: float = 0.40
    min_stumble_severity: float = 0.95
    clip_pre_s: float = 1.2
    clip_post_s: float = 2.0


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+]+", " ", text.lower()).strip()


def _stem(tok: str) -> str:
    t = re.sub(r"[^a-z0-9]+", "", tok.lower())
    for suf in ("ing", "tion", "ions", "ment", "ness", "ers", "ed", "es", "s"):
        if len(t) > 5 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def _tokenize(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-zA-Z0-9]+", text.lower()) if len(t) >= 2]


def _term_match_positions(term: str, word_norms: list[str], word_stems: list[str]) -> list[int]:
    """Return word indices where a keyword or multi-word phrase matches."""
    t_toks = _tokenize(term)
    if not t_toks:
        return []
    hits: list[int] = []
    if len(t_toks) == 1:
        tgt = t_toks[0]
        tgt_stem = _stem(tgt)
        for i, (wn, ws) in enumerate(zip(word_norms, word_stems)):
            if wn == tgt or (len(tgt_stem) >= 4 and ws == tgt_stem):
                hits.append(i)
    else:
        n = len(t_toks)
        for i in range(len(word_norms) - n + 1):
            window = word_norms[i : i + n]
            if window == t_toks or all(
                window[j] == t_toks[j] or (len(_stem(t_toks[j])) >= 4 and word_stems[i + j] == _stem(t_toks[j]))
                for j in range(n)
            ):
                hits.append(i)
    return hits


def _best_node_cluster(hit_indices: list[int], words: list[WordTimestamp], window_s: float = 6.5) -> tuple[int, int]:
    """Pick the densest spoken time cluster for a node's matched keyword hits."""
    if not hit_indices:
        return 0, 0
    sorted_hits = sorted(set(hit_indices))
    best = (sorted_hits[0], sorted_hits[0])
    best_count = 0
    for i_idx, start_i in enumerate(sorted_hits):
        t0 = words[start_i].start
        j_idx = i_idx
        while j_idx < len(sorted_hits) and words[sorted_hits[j_idx]].end - t0 <= window_s:
            j_idx += 1
        count = j_idx - i_idx
        if count > best_count:
            best_count = count
            best = (start_i, sorted_hits[j_idx - 1])
    return best


def _local_wpm(words: list[WordTimestamp], s_idx: int, e_idx: int, dsp: DSPProfile) -> tuple[float | None, float | None]:
    lo = max(0, s_idx - 2)
    hi = min(len(words) - 1, e_idx + 2)
    if hi <= lo:
        return None, None
    span = max(0.4, words[hi].end - words[lo].start)
    wpm = (hi - lo + 1) / span * 60.0
    ratio = wpm / dsp.baseline_wpm if dsp.baseline_wpm > 0 else 1.0
    return round(wpm, 1), round(ratio, 3)


def _node_terms(node: ConceptNode) -> list[str]:
    terms = list(node.keywords)
    for tok in _tokenize(node.label):
        if len(tok) >= 3 and tok not in terms:
            terms.append(tok)
    return terms


def align_transcript_to_dag(
    nodes: list[ConceptNode],
    edges: list[CausalEdge],
    words: list[WordTimestamp],
    dsp: DSPProfile,
    thresholds: AlignThresholds | None = None,
) -> tuple[list[NodeAlignment], list[EdgeAlignment], float]:
    """Align spoken timestamps, acoustic stumbles, and skipped causal links onto DAG nodes & edges."""
    cfg = thresholds or AlignThresholds()
    word_norms = [_norm(w.word).replace(" ", "") for w in words]
    word_stems = [_stem(w.word) for w in words]
    duration = max(dsp.duration_s, words[-1].end if words else 0.0)

    raw_nodes: dict[str, NodeAlignment] = {}
    node_spoken_order: dict[str, float] = {}
    node_by_id = {n.id: n for n in nodes}

    # Build single-owner mapping for each acoustic stall (prevents one pause bleeding onto 3 neighboring nodes)
    node_spans: dict[str, tuple[int, int, float, float, list[int]]] = {}
    for node in nodes:
        terms = _node_terms(node)
        matched_terms: list[str] = []
        hit_positions: list[int] = []
        for term in terms:
            pos = _term_match_positions(term, word_norms, word_stems)
            if pos:
                matched_terms.append(term)
                hit_positions.extend(pos)
        coverage = round(min(1.0, len(set(matched_terms)) / max(1, min(len(terms), 5))), 3)
        is_covered = bool(matched_terms) and (coverage >= cfg.node_coverage or len(set(matched_terms)) >= 2)
        if not is_covered or not words:
            continue
        s_idx, e_idx = _best_node_cluster(hit_positions, words)
        node_spans[node.id] = (s_idx, e_idx, words[s_idx].start, words[e_idx].end, sorted(set(hit_positions)))

    # Map each pause_spike / self_repair / filler to its single best-owning covered node
    owned_events: dict[str, list[DisfluencyEvent]] = {n.id: [] for n in nodes}
    for ev in dsp.disfluencies:
        if ev.kind == "wpm_collapse":
            continue
        ev_mid = 0.5 * (ev.start + ev.end)
        best_nid: str | None = None
        best_score = -1e9
        for nid, (_si, _ei, ns, ne, hits) in node_spans.items():
            # Only consider nodes near this acoustic event
            if ev.end < ns - 1.2 or ev.start > ne + 1.0:
                continue
            # Prefer nodes with more matched keywords right inside [ev.start-2.5, ev.end+3.5]
            local_hits = sum(
                1 for h in hits if ev.start - 2.5 <= words[h].start <= ev.end + 3.5
            )
            # Distance from event to node span (0 if strictly inside the node's span)
            if ns <= ev_mid <= ne:
                dist = 0.0
            else:
                dist = min(abs(ev_mid - ns), abs(ev_mid - ne))
            # Slightly prefer the node whose keyword immediately follows a hesitation pause
            score = local_hits * 2.0 - dist
            if score > best_score:
                best_score = score
                best_nid = nid
        if best_nid is not None:
            owned_events[best_nid].append(ev)

    for node in nodes:
        terms = _node_terms(node)
        matched_terms = []
        hit_positions = []
        for term in terms:
            pos = _term_match_positions(term, word_norms, word_stems)
            if pos:
                matched_terms.append(term)
                hit_positions.extend(pos)

        coverage = len(set(matched_terms)) / max(1, min(len(terms), 5))
        coverage = round(min(1.0, coverage), 3)
        if node.id not in node_spans or not words:
            raw_nodes[node.id] = NodeAlignment(
                node_id=node.id,
                label=node.label,
                short_desc=node.short_desc,
                level=node.level,
                status="unmentioned",
                coverage_score=coverage,
                matched_terms=matched_terms,
                drill_prompt=node.drill_prompt,
                reason="Concept terms were not clearly articulated in the explanation.",
            )
            continue

        s_idx, e_idx, start_s, end_s, _ = node_spans[node.id]
        node_spoken_order[node.id] = start_s
        local_wpm, wpm_ratio = _local_wpm(words, s_idx, e_idx, dsp)

        # Acoustic stumble events owned exclusively by this node
        stumbles: list[DisfluencyEvent] = owned_events[node.id]
        pause_events = [ev for ev in stumbles if ev.kind == "pause_spike"]
        repair_events = [ev for ev in stumbles if ev.kind in ("self_repair", "repetition")]
        filler_events = [ev for ev in stumbles if ev.kind == "filler"]
        # Attach local wpm_collapse only if overlapping this node
        wpm_events = [ev for ev in dsp.disfluencies if ev.kind == "wpm_collapse" and ev.severity >= 1.15 and ev.end >= start_s and ev.start <= end_s]
        strong_events = pause_events + repair_events + wpm_events
        is_stumble = bool(pause_events or repair_events) or (bool(wpm_events) and bool(filler_events)) or len(filler_events) >= 2

        max_pause = 0.0
        for ev in pause_events:
            max_pause = max(max_pause, round(ev.end - ev.start, 3))

        # Choose exact 3.2s replay clip centered on worst stumble or node midpoint
        if strong_events:
            worst = max(strong_events, key=lambda e: e.severity)
            anchor = 0.5 * (worst.start + worst.end)
        elif filler_events:
            anchor = filler_events[0].start
        else:
            anchor = 0.5 * (start_s + end_s)

        clip_start = round(max(0.0, anchor - cfg.clip_pre_s), 3)
        clip_end = round(min(duration, max(clip_start + 0.6, anchor + cfg.clip_post_s)), 3)

        # Transcript excerpt around cluster
        ex_lo = max(0, s_idx - 5)
        ex_hi = min(len(words), e_idx + 6)
        excerpt = " ".join(w.word for w in words[ex_lo:ex_hi])

        if is_stumble:
            reasons = []
            if max_pause > 0:
                reasons.append(f"{max_pause:.2f}s mid-clause pause")
            if any(ev.kind == "wpm_collapse" for ev in strong_events):
                reasons.append(f"pace collapse ({int((wpm_ratio or 0.65) * 100)}% of baseline)")
            if any(ev.kind in ("self_repair", "repetition") for ev in strong_events):
                reasons.append("self-repair / repetition")
            if len(filler_events) >= 2:
                reasons.append(f"{len(filler_events)} hesitation fillers")
            status: NodeStatus = "acoustic_stumble"
            reason = "Vocal hesitation detected: " + ", ".join(reasons) + "."
        else:
            status = "fluent_covered"
            reason = "Explained smoothly at normal baseline pace without mid-clause stalls."

        raw_nodes[node.id] = NodeAlignment(
            node_id=node.id,
            label=node.label,
            short_desc=node.short_desc,
            level=node.level,
            status=status,
            coverage_score=coverage,
            matched_terms=matched_terms,
            start_s=round(start_s, 3),
            end_s=round(end_s, 3),
            clip_start_s=clip_start,
            clip_end_s=clip_end,
            local_wpm=local_wpm,
            wpm_ratio=wpm_ratio,
            max_pause_s=round(max_pause, 3),
            stumble_events=stumbles[:5],
            reason=reason,
            drill_prompt=node.drill_prompt,
            transcript_excerpt=excerpt,
        )

    # Second pass: promote bypassed interior unmentioned nodes to AMBER (fluent_skip)
    if node_spoken_order:
        max_spoken_level = max(node_by_id[nid].level for nid in node_spoken_order)
        min_spoken_level = min(node_by_id[nid].level for nid in node_spoken_order)
        for node in nodes:
            na = raw_nodes[node.id]
            if na.status == "unmentioned" and min_spoken_level <= node.level < max_spoken_level:
                raw_nodes[node.id] = na.model_copy(
                    update={
                        "status": "fluent_skip",
                        "reason": "Skipped smoothly between earlier and later concepts (illusion of completeness).",
                    }
                )
            elif na.status == "unmentioned" and node.level == max_spoken_level and len(node_spoken_order) >= 2:
                # Check if sibling/downstream jump happened past a key final node
                if any(e.target == node.id and raw_nodes[e.source].status != "unmentioned" for e in edges):
                    raw_nodes[node.id] = na.model_copy(
                        update={
                            "status": "fluent_skip",
                            "reason": "Upstream premise was explained smoothly, but this causal conclusion was omitted.",
                        }
                    )

    # Third pass: evaluate causal edges (detect FLUENT HAND-WAVES even when endpoints sound smooth)
    edge_alignments: list[EdgeAlignment] = []
    for edge in edges:
        src_na = raw_nodes[edge.source]
        dst_na = raw_nodes[edge.target]

        if src_na.status == "unmentioned" and dst_na.status == "unmentioned":
            edge_alignments.append(
                EdgeAlignment(
                    source=edge.source,
                    target=edge.target,
                    mechanism_label=edge.mechanism_label,
                    status="unreached",
                    reason="Neither endpoint was reached.",
                )
            )
            continue

        # Check mechanism keywords in the connecting window spanning src..dst (or around whichever endpoint was spoken)
        if src_na.start_s is not None and dst_na.start_s is not None:
            t_lo = min(src_na.start_s, dst_na.start_s) - 2.0
            t_hi = max(src_na.end_s or src_na.start_s, dst_na.end_s or dst_na.start_s) + 2.0
        elif src_na.start_s is not None:
            t_lo = src_na.start_s - 2.0
            t_hi = (src_na.end_s or src_na.start_s) + 5.0
        else:
            t_lo = max(0.0, (dst_na.start_s or 0.0) - 5.0)
            t_hi = (dst_na.end_s or dst_na.start_s or 0.0) + 2.0

        win_indices = [i for i, w in enumerate(words) if w.end >= t_lo and w.start <= t_hi]
        win_norms = [word_norms[i] for i in win_indices]
        win_stems = [word_stems[i] for i in win_indices]

        mech_terms = edge.mechanism_keywords or _tokenize(edge.mechanism_label)
        mech_hits = [t for t in mech_terms if _term_match_positions(t, win_norms, win_stems)]
        mech_score = round(min(1.0, len(set(mech_hits)) / max(1, min(len(mech_terms), 4))), 3)

        if src_na.status in ("fluent_covered", "acoustic_stumble") and dst_na.status in ("fluent_covered", "acoustic_stumble"):
            if mech_score >= cfg.edge_mechanism or len(set(mech_hits)) >= 2:
                estatus: EdgeStatus = "covered"
                ereason = f"Bridge mechanism '{edge.mechanism_label}' articulated."
            else:
                estatus = "fluent_skip"
                ereason = f"Both concepts mentioned, but causal bridge '{edge.mechanism_label}' was skipped."
        elif src_na.status != "unmentioned" and dst_na.status == "fluent_skip":
            estatus = "fluent_skip"
            ereason = f"Skipped target concept '{dst_na.label}' and bridge '{edge.mechanism_label}'."
        elif dst_na.status != "unmentioned" and src_na.status == "fluent_skip":
            estatus = "fluent_skip"
            ereason = f"Jumped to '{dst_na.label}' without prerequisite '{src_na.label}'."
        else:
            estatus = "weak_link"
            ereason = "Incomplete causal link."

        edge_alignments.append(
            EdgeAlignment(
                source=edge.source,
                target=edge.target,
                mechanism_label=edge.mechanism_label,
                status=estatus,
                mechanism_score=mech_score,
                matched_keywords=mech_hits,
                reason=ereason,
            )
        )

    # Promote a fluent node to AMBER only if its incoming causal bridge was smoothly skipped while its source was covered
    incoming_skips = {
        ea.target
        for ea in edge_alignments
        if ea.status == "fluent_skip"
        and raw_nodes[ea.source].status in ("fluent_covered", "acoustic_stumble")
        and raw_nodes[ea.target].status == "fluent_covered"
    }
    for nid in incoming_skips:
        na = raw_nodes[nid]
        edge_reason = next(
            (ea.reason for ea in edge_alignments if ea.target == nid and ea.status == "fluent_skip"),
            "Skipped causal bridge leading into this node.",
        )
        raw_nodes[nid] = na.model_copy(
            update={
                "status": "fluent_skip",
                "reason": edge_reason,
            }
        )

    ordered = [raw_nodes[n.id] for n in nodes]
    # Readiness score: Green=100, Amber=45, Red=30, Slate=0
    if ordered:
        weights = {
            "fluent_covered": 100.0,
            "fluent_skip": 45.0,
            "acoustic_stumble": 30.0,
            "unmentioned": 0.0,
        }
        readiness = round(sum(weights[n.status] for n in ordered) / len(ordered), 1)
    else:
        readiness = 0.0

    return ordered, edge_alignments, readiness
