from __future__ import annotations

from app.models import DiffItem, NodeAlignment, SessionAnalysis, SessionDiff

_RANK = {
    "unmentioned": 0,
    "acoustic_stumble": 1,
    "fluent_skip": 2,
    "fluent_covered": 3,
}


def compute_session_diff(before: SessionAnalysis, after: SessionAnalysis) -> SessionDiff:
    """Compare Attempt 1 vs Attempt 2 node states and readiness score."""
    before_map: dict[str, NodeAlignment] = {n.node_id: n for n in before.node_alignments}
    after_map: dict[str, NodeAlignment] = {n.node_id: n for n in after.node_alignments}

    items: list[DiffItem] = []
    resolved = 0
    remaining = 0
    for na in before.node_alignments:
        nb = after_map.get(na.node_id)
        if nb is None:
            continue
        improved = _RANK[nb.status] > _RANK[na.status]
        regressed = _RANK[nb.status] < _RANK[na.status]
        if na.status in ("acoustic_stumble", "fluent_skip", "unmentioned") and nb.status == "fluent_covered":
            resolved += 1
        if nb.status in ("acoustic_stumble", "fluent_skip", "unmentioned"):
            remaining += 1
        items.append(
            DiffItem(
                node_id=na.node_id,
                label=na.label,
                before_status=na.status,
                after_status=nb.status,
                improved=improved,
                regressed=regressed,
                pause_delta_s=round(nb.max_pause_s - na.max_pause_s, 3),
                wpm_ratio_before=na.wpm_ratio,
                wpm_ratio_after=nb.wpm_ratio,
            )
        )

    return SessionDiff(
        topic_id=before.topic_id,
        before_session_id=before.id,
        after_session_id=after.id,
        readiness_before=before.readiness_score,
        readiness_after=after.readiness_score,
        readiness_delta=round(after.readiness_score - before.readiness_score, 1),
        resolved_gaps=resolved,
        remaining_gaps=remaining,
        node_diffs=items,
    )
