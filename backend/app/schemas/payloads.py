"""General question payloads decoupled from CV 7991 constants."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.blocks import ContentBlock

QuestionType = Literal["mcq", "true_false", "short_answer", "essay"]
CognitiveLevel = Literal["nb", "th", "vd", "vdc"]
QuestionStatus = Literal["draft", "reviewed", "approved", "archived"]


class McqOption(BaseModel):
    key: str
    blocks: list[ContentBlock] = Field(default_factory=list)
    is_correct: bool = False
    lock_position: bool = False


class McqPayload(BaseModel):
    options: list[McqOption] = Field(default_factory=list)


class TrueFalseStatement(BaseModel):
    key: str
    blocks: list[ContentBlock] = Field(default_factory=list)
    is_true: bool | None = None
    lock_position: bool = False
    explanation_blocks: list[ContentBlock] = Field(default_factory=list)


class TrueFalsePayload(BaseModel):
    statements: list[TrueFalseStatement] = Field(default_factory=list)


class ShortAnswerPayload(BaseModel):
    answer_display: str = ""
    accepted_values: list[str] = Field(default_factory=list)
    numeric_value: float | None = None
    tolerance: float | None = None
    decimal_separator: str | None = None
    max_cells_override: int | None = None


class EssaySubQuestion(BaseModel):
    key: str
    prompt_blocks: list[ContentBlock] = Field(default_factory=list)
    points: float | None = None
    solution_blocks: list[ContentBlock] = Field(default_factory=list)
    rubric_notes: str = ""


class EssayPayload(BaseModel):
    sub_questions: list[EssaySubQuestion] = Field(default_factory=list)


_PAYLOAD_MODEL_BY_TYPE: dict[str, type[BaseModel]] = {
    "mcq": McqPayload,
    "true_false": TrueFalsePayload,
    "short_answer": ShortAnswerPayload,
    "essay": EssayPayload,
}


def validate_payload_for_type(
    question_type: QuestionType | str,
    payload_json: Any,
) -> dict[str, Any]:
    """Validate payload_json against the matching question_type schema."""
    if not isinstance(payload_json, dict):
        raise ValueError("payload_json must be a JSON object.")
    model_cls = _PAYLOAD_MODEL_BY_TYPE.get(question_type)
    if model_cls is None:
        raise ValueError(f"Unsupported question_type: {question_type}")
    return model_cls.model_validate(payload_json).model_dump()
