"""Registry of named grading prompt versions.

Prompts are pure functions of the assignment, rubric, and submission text. The
same registry is used by the production grader and the offline eval harness.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


class CriterionLike(Protocol):
    name: str
    description: str
    max_points: float


ANCHOR_LIBRARY: dict[str, list[tuple[float, str]]] = {
    "thesis": [
        (0.0, "No position, or only a topic summary"),
        (0.6, "A position is stated but vague, or no reasons are previewed"),
        (1.0, "Clear, arguable thesis that previews the reasons for the position"),
    ],
    "evidence": [
        (0.0, "Claims are asserted with no evidence"),
        (0.5, "One or two examples or statistics, lightly explained"),
        (0.8, "Several specific examples or named sources, mostly explained"),
        (1.0, "Consistent, well-explained evidence with citations or statistics"),
    ],
    "organization": [
        (0.0, "No discernible structure"),
        (0.5, "Introduction and body paragraphs, but few transitions"),
        (1.0, "Clear introduction, body, counterargument, and conclusion with transitions"),
    ],
    "mechanics": [
        (0.0, "Frequent errors impede reading"),
        (0.6, "Some errors, but the prose is readable"),
        (1.0, "Clean grammar, spelling, and punctuation with varied sentences"),
    ],
}

# v3 adds a level below full marks where v2 gave full marks too easily.
STRICTER_ANCHORS: dict[str, list[tuple[float, str]]] = {
    **ANCHOR_LIBRARY,
    "organization": [
        (0.0, "No discernible structure"),
        (0.4, "A few points in some order, but parts are missing or one sentence long"),
        (0.6, "All expected parts are there, but formulaic: a list of points (First, Second, "
              "Third) and a brief counterargument"),
        (0.8, "All parts are developed and linked, with a counterargument that gets an answer"),
        (1.0, "Each paragraph builds on the one before it, and the counterargument strengthens "
              "the case"),
    ],
    "mechanics": [
        (0.0, "Frequent errors impede reading"),
        (0.4, "Several errors, or almost only short, repeated sentence patterns"),
        (0.6, "Few errors, but plain and repetitive sentences"),
        (0.8, "Clean prose with some variety in sentence length and structure"),
        (1.0, "Clean and varied prose with precise word choice throughout"),
    ],
}

DEFAULT_ANCHORS = [
    (0.0, "Does not meet the criterion"),
    (0.5, "Partially meets the criterion"),
    (1.0, "Fully meets the criterion"),
]


def _criterion_type(name: str) -> str:
    lowered = name.lower()
    for key in ("thesis", "evidence", "organization", "mechanics"):
        if key in lowered:
            return key
    return "generic"


def _anchors(
    name: str, max_points: float, source: dict[str, list[tuple[float, str]]]
) -> list[dict[str, Any]]:
    library = source.get(_criterion_type(name), DEFAULT_ANCHORS)
    return [
        {"points": round(fraction * max_points, 1), "description": description}
        for fraction, description in library
    ]


@dataclass(frozen=True)
class PromptTemplate:
    version: str
    system: str
    user_template: str
    description: str
    anchor_library: dict[str, list[tuple[float, str]]] = field(
        default_factory=lambda: ANCHOR_LIBRARY
    )

    def render(
        self,
        assignment_title: str,
        prompt_text: str,
        submission_text: str,
        criteria: Sequence[CriterionLike],
        anchored: bool,
    ) -> str:
        rubric_items: list[dict[str, Any]] = []
        for criterion in criteria:
            item: dict[str, Any] = {
                "name": criterion.name,
                "max_points": criterion.max_points,
            }
            if anchored:
                item["description"] = criterion.description
                item["anchors"] = _anchors(
                    criterion.name, criterion.max_points, self.anchor_library
                )
            rubric_items.append(item)
        return (
            self.user_template.replace("__ASSIGNMENT_TITLE__", assignment_title)
            .replace("__PROMPT_TEXT__", prompt_text)
            .replace("__SUBMISSION_TEXT__", submission_text)
            .replace("__CRITERION_NAMES__", ", ".join(c.name for c in criteria))
            .replace("__RUBRIC_JSON__", json.dumps(rubric_items, indent=2, ensure_ascii=False))
        )


_RESPONSE_CONTRACT = """
Return exactly one JSON object, with no markdown fences and no commentary:
{"criteria": [{"criterion_name": "string", "points": number, "confidence": number,
"justification": "string"}], "summary_comment": "string"}

Rules:
- Use every rubric criterion name exactly once; do not invent criteria.
- points must be between 0 and that criterion's max_points.
- confidence is a number from 0 to 1 expressing your certainty in that score.
- summary_comment is 2-4 sentences of feedback addressed to the student.
"""

V1_SYSTEM = (
    "You are an experienced writing instructor grading a student essay against a rubric. "
    "Be consistent and fair. Return only valid JSON."
)

V2_SYSTEM = (
    "You are a rigorous writing instructor calibrating each score against explicit rubric "
    "anchors. For every criterion, quote or closely paraphrase a phrase from the submission "
    "that justifies the score you awarded. Do not award points the submission has not earned. "
    "Return only valid JSON."
)

V1_USER = (
    "ASSIGNMENT: __ASSIGNMENT_TITLE__\n"
    "ASSIGNMENT PROMPT:\n__PROMPT_TEXT__\n\n"
    'SUBMISSION:\n"""\n__SUBMISSION_TEXT__\n"""\nEND_SUBMISSION\n\n'
    "RUBRIC_JSON:\n__RUBRIC_JSON__\nEND_RUBRIC_JSON\n"
    + _RESPONSE_CONTRACT
)

V2_USER = (
    "ASSIGNMENT: __ASSIGNMENT_TITLE__\n"
    "ASSIGNMENT PROMPT:\n__PROMPT_TEXT__\n\n"
    'SUBMISSION:\n"""\n__SUBMISSION_TEXT__\n"""\nEND_SUBMISSION\n\n'
    "RUBRIC_JSON:\n__RUBRIC_JSON__\nEND_RUBRIC_JSON\n\n"
    "For each criterion:\n"
    "1. Compare the submission to every anchor level and choose the closest one.\n"
    "2. Quote a short phrase from the submission in the justification.\n"
    "3. Lower confidence when the submission is short or sits between anchors.\n"
    + _RESPONSE_CONTRACT
)

V3_USER = V2_USER + (
    "- The criteria array has one object per criterion, in this order: __CRITERION_NAMES__. "
    "Give only your final score. Never list a criterion twice.\n"
    "- Full marks are for the top anchor only. Having every expected part, or having no errors, "
    "is not enough.\n"
)

REGISTRY: dict[str, PromptTemplate] = {
    "v1_basic": PromptTemplate(
        version="v1_basic",
        system=V1_SYSTEM,
        user_template=V1_USER,
        description="Basic rubric prompt: criterion names, max points, JSON contract.",
    ),
    "v2_criterion_anchored": PromptTemplate(
        version="v2_criterion_anchored",
        system=V2_SYSTEM,
        user_template=V2_USER,
        description=(
            "Criterion-anchored prompt: inlines each criterion description and point anchors, "
            "requires per-criterion justification quoting the submission."
        ),
    ),
    "v3_stricter_anchors": PromptTemplate(
        version="v3_stricter_anchors",
        system=V2_SYSTEM,
        user_template=V3_USER,
        description=(
            "v2 with a level below full marks for organization and mechanics, and an explicit "
            "list of the criteria to return."
        ),
        anchor_library=STRICTER_ANCHORS,
    ),
}

ANCHORED_VERSIONS = {"v2_criterion_anchored", "v3_stricter_anchors"}


def get_prompt(version: str) -> PromptTemplate:
    try:
        return REGISTRY[version]
    except KeyError as exc:
        raise ValueError(
            f"Unknown prompt version {version!r}; available: {', '.join(REGISTRY)}"
        ) from exc

