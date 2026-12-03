"""Pydantic models for every structured (JSON) LLM output (R9)."""
from typing import Literal

from pydantic import BaseModel, Field

Route = Literal["explain", "exercise", "check_code", "off_topic"]
Topic = Literal["conditionals", "loops", "functions", "lists_dicts", "recursion", "classes", "none"]


class RouteDecision(BaseModel):
    """Output of the router node."""
    reasoning: str = Field(default="", description="Short step-by-step reasoning (only used by the CoT router).")
    route: Route = Field(description="Which path of the graph handles the request.")
    language: Literal["es", "en"] = Field(description="Language of the student's message.")
    topic: Topic = Field(description="Python topic the request is about, or 'none'.")


class ExerciseCard(BaseModel):
    """Output of the exercise node: a bank exercise presented to the student."""
    title: str = Field(description="Short, motivating title.")
    statement: str = Field(description="Task description in the student's language, without any solution code.")
    signature: str = Field(description="The exact function or class signature the student must write.")
    example: str = Field(description="One example call and its expected result.")
    tip: str = Field(description="One short tip about the concept, without code.")


class Hint(BaseModel):
    """Output of the hint node after the code was executed against the unit tests."""
    diagnosis: str = Field(description="What the test results reveal, in plain words.")
    hint: str = Field(description="A guiding hint or question. Never the corrected code.")
    concept: str = Field(description="The Python concept the student should review.")
    next_step: str = Field(description="One concrete thing to try next.")
