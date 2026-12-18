from __future__ import annotations

from pydantic import BaseModel

from app.models import ConceptNode, DrillPromptResponse, NodeAlignment
from app.providers.opencode_provider import get_opencode_provider


class _DrillLLM(BaseModel):
    drill_prompt: str
    coaching_tip: str


def generate_micro_drill(
    topic_title: str,
    node: ConceptNode,
    alignment: NodeAlignment,
    use_opencode: bool = False,
) -> DrillPromptResponse:
    """Create a focused 30-second micro-repair drill for a flagged Red/Amber node."""
    base_prompt = node.drill_prompt or (
        f"In 30 seconds without looking at notes, explain '{node.label}' and why it matters to {topic_title}."
    )
    if alignment.status == "acoustic_stumble":
        tip = (
            f"You paused or slowed down around '{node.label}' ({alignment.reason}). "
            f"Try anchoring your next sentence on 2-3 core terms: {', '.join(node.keywords[:3])}."
        )
    elif alignment.status == "fluent_skip":
        tip = (
            f"You glided past '{node.label}' smoothly ({alignment.reason}). "
            f"State the explicit cause-and-effect link using: {', '.join(node.keywords[:3])}."
        )
    else:
        tip = f"Solid recall on '{node.label}'. Try stating a concrete failure case if it breaks."

    if not use_opencode:
        return DrillPromptResponse(
            node_id=node.id,
            label=node.label,
            drill_prompt=base_prompt,
            target_keywords=node.keywords[:5],
            coaching_tip=tip,
            source="local-deterministic",
        )

    prompt = (
        f"You are a concise oral-exam coach for '{topic_title}'. "
        f"The student had status '{alignment.status}' on concept '{node.label}' ({node.short_desc}). "
        f"Reason: {alignment.reason}. "
        'Return ONLY valid JSON: {"drill_prompt":"one crisp 30-second speaking prompt",'
        '"coaching_tip":"one actionable sentence"}.'
    )
    result, source = get_opencode_provider().generate_json(
        prompt=prompt,
        schema=_DrillLLM,
        fallback=lambda: None,
        timeout_s=25,
    )
    if result is None:
        return DrillPromptResponse(
            node_id=node.id,
            label=node.label,
            drill_prompt=base_prompt,
            target_keywords=node.keywords[:5],
            coaching_tip=tip,
            source="local-deterministic",
        )
    return DrillPromptResponse(
        node_id=node.id,
        label=node.label,
        drill_prompt=result.drill_prompt,
        target_keywords=node.keywords[:5],
        coaching_tip=result.coaching_tip,
        source=source,
    )
