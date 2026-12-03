"""LangChain components: LLM factory, sequential chains (R3) and parallel chains (R4).

The router chain is used by the LangGraph router node; the conditional edge in
graph.py does the actual routing (R5).
"""
from operator import itemgetter

from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough

from . import rag
from .config import NODE_CONFIG, OLLAMA_URL, PROFILES
from .schemas import ExerciseCard, Hint, RouteDecision
from .prompts import (EXERCISE_PROMPT, EXPLAIN_PROMPT, HINT_PROMPT, OFF_TOPIC_PROMPT,
                      exercise_parser, hint_parser, route_parser, router_prompt)
from .tools import run_python_tests


def get_llm(node: str, profile: str | None = None, json_mode=False):
    """Open-weight chat model for a node, with that node's temperature/top-p/top-k (R10, R11).

    `profile` overrides the node's default profile (used by experiment E1).
    `json_mode` = a Pydantic model -> Ollama structured output: decoding is
    constrained to that JSON schema, so small models cannot invent keys or values.
    """
    from langchain_ollama import ChatOllama

    model, default_profile = NODE_CONFIG[node]
    params = PROFILES[profile or default_profile]
    if json_mode is True:
        extra = {"format": "json"}
    elif json_mode:
        extra = {"format": json_mode.model_json_schema()}
    else:
        extra = {}
    return ChatOllama(model=model, base_url=OLLAMA_URL, num_ctx=8192, num_predict=600, **params, **extra)


# --- sequential chains: prompt | llm | parser (R3) ---------------------------
def build_router_chain(strategy: str):
    return router_prompt(strategy) | get_llm("router", json_mode=RouteDecision) | route_parser


def build_exercise_chain(profile: str | None = None):
    return EXERCISE_PROMPT | get_llm("exercise", profile, json_mode=ExerciseCard) | exercise_parser


def build_hint_chain():
    return HINT_PROMPT | get_llm("hint", json_mode=Hint) | hint_parser


def build_off_topic_chain():
    return OFF_TOPIC_PROMPT | get_llm("off_topic") | StrOutputParser()


# --- parallel chains (R4) ----------------------------------------------------
def build_explain_chain():
    """Retrieve from the book and the notes in parallel, then generate.

    Returns a dict with book_context, notes_context and answer.
    """
    book, notes = rag.get_retrievers()
    retrieve = RunnableParallel(
        book_context=itemgetter("question") | book | rag.format_docs,
        notes_context=itemgetter("question") | notes | rag.format_docs,
        question=itemgetter("question"),
        history=itemgetter("history"),
        language_name=itemgetter("language_name"),
        feedback=itemgetter("feedback"),
    )
    return retrieve | RunnablePassthrough.assign(
        answer=EXPLAIN_PROMPT | get_llm("explain") | StrOutputParser())


def format_test_report(result: dict) -> str:
    if result["status"] == "timeout":
        return result["error"]
    if result["status"] in ("error", "memory"):
        return f"The code could not run: {result['error']}"
    if result["total"] == 0:
        return "The code ran without errors (no unit tests for this exercise)."
    lines = [f"{result['passed']}/{result['total']} tests passed."]
    for f in result["failures"][:3]:
        lines.append(f"FAILED `{f['test']}` -> {f['error'][:200]}")
    return "\n".join(lines)


def build_code_check_chain():
    """Run the sandbox tool and retrieve the related concept in parallel.

    Input: {code, tests, topic}. Output: {test_result, concept_context}.
    """
    book, _ = rag.get_retrievers()
    return RunnableParallel(
        test_result=RunnableLambda(lambda x: run_python_tests.invoke({"code": x["code"], "tests": x["tests"]})),
        concept_context=RunnableLambda(lambda x: f"Python {x['topic']} explanation") | book | rag.format_docs,
    )
