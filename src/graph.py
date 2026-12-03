"""LangGraph workflow (R7): typed state, router, four paths, check loop, memory.

    START -> router --(conditional edge, R5)--> explain   ----------------> check
                                           --> exercise  ----------------> check
                                           --> check_code (tool) -> hint -> check
                                           --> off_topic ----------------> check
    check --(ok or retries exhausted)--> finalize -> END
    check --(failed)--> back to the node that wrote the answer (retry loop)

State is saved per conversation by a checkpointer (R6), so the chat history,
the current exercise and the student's weak topics survive across turns.
"""
from __future__ import annotations

import json
import re
import time
from typing import Annotated, Optional, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from . import chains
from .config import EXERCISES_FILE, HISTORY_WINDOW, MAX_RETRIES, ROUTER_STRATEGY, TOPICS
from .prompts import LANG_NAME
from .tools import detect_language, extract_code_blocks, extract_exercise_id, leaks_solution


class TutorState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]  # conversation buffer (R6)
    question: str
    route: str                      # explain | exercise | check_code | off_topic
    language: str                   # es | en
    topic: str
    code: str
    current_exercise: Optional[dict]
    test_result: Optional[dict]
    context: str                    # retrieved material used for the answer
    draft: str                      # answer text shown to the student
    draft_json: Optional[dict]      # validated JSON (exercise card or hint)
    feedback: str                   # why the previous attempt was rejected
    check_errors: list[str]
    retries: int
    weak_topics: list[str]          # long-term memory about the student
    seen_exercises: list[str]
    llm_calls: int
    trace: list[str]                # nodes visited in this turn (debugging)


def load_exercises() -> dict[str, dict]:
    return {ex["id"]: ex for ex in json.loads(EXERCISES_FILE.read_text(encoding="utf-8"))}


EXERCISES = load_exercises()

LABELS = {
    "es": {"task": "Tarea", "sig": "Firma", "ex": "Ejemplo", "tip": "Pista", "id": "Cuando lo tengas, envíame tu código indicando",
           "diag": "Diagnóstico", "hint": "Pista", "concept": "Concepto a repasar", "next": "Siguiente paso",
           "fail": "Lo siento, no pude generar una buena respuesta. ¿Puedes reformular tu pregunta?",
           "leak": "Prefiero no darte la solución completa. Revisa el resultado de los tests y vuelve a intentarlo; puedo explicarte el concepto si lo necesitas.",
           "nocode": "Pega tu código entre ``` para que pueda ejecutarlo.",
           "offtopic": "Lo siento, solo puedo ayudarte con Python: puedo explicarte conceptos, proponerte ejercicios o revisar tu código."},
    "en": {"task": "Task", "sig": "Signature", "ex": "Example", "tip": "Tip", "id": "When you are ready, send me your code mentioning",
           "diag": "Diagnosis", "hint": "Hint", "concept": "Concept to review", "next": "Next step",
           "fail": "Sorry, I could not produce a good answer. Could you rephrase your question?",
           "leak": "I'd rather not give you the full solution. Look at the test results and try again; I can explain the concept if you need it.",
           "nocode": "Paste your code between ``` so I can run it.",
           "offtopic": "Sorry, I can only help with Python: I can explain concepts, give you exercises or check your code."},
}


def _history(state: TutorState) -> list[AnyMessage]:
    return state.get("messages", [])[:-1][-HISTORY_WINDOW:]


def _feedback(state: TutorState) -> str:
    return state.get("feedback", "")


def select_exercise(topic: str, weak: list[str], seen: list[str]) -> dict:
    """Pick a bank exercise: requested topic > weak topics > any; unseen first."""
    if topic in TOPICS:
        pool = [e for e in EXERCISES.values() if e["topic"] == topic]
    elif weak:
        pool = [e for e in EXERCISES.values() if e["topic"] in weak]
    else:
        pool = list(EXERCISES.values())
    pool = sorted(pool or EXERCISES.values(), key=lambda e: e["id"])
    unseen = [e for e in pool if e["id"] not in seen]
    return (unseen or pool)[0]


def build_graph(router_strategy: str | None = None, max_retries: int | None = None, checkpointer=None):
    """Compile the agent. Arguments let the experiments change the design."""
    router_strategy = router_strategy or ROUTER_STRATEGY
    max_retries = MAX_RETRIES if max_retries is None else max_retries
    router_chain = chains.build_router_chain(router_strategy)

    # ------------------------------------------------------------------ nodes
    def router(state: TutorState) -> dict:
        q = state["question"]
        code_blocks = extract_code_blocks(q)
        try:
            d = router_chain.invoke({"question": q})
            route, language, topic = d.route, d.language, d.topic
            trace = ["router"]
        except Exception:  # invalid JSON from the model -> safe heuristic fallback
            route = "check_code" if code_blocks else "explain"
            language, topic, trace = detect_language(q), "none", ["router(fallback)"]
        if code_blocks:  # the model judges language from code tokens; use the prose instead
            language = detect_language(q)
        if route == "check_code" and not code_blocks:
            route = "explain"
        ex_id = extract_exercise_id(q)
        current = EXERCISES.get(ex_id) if ex_id else state.get("current_exercise")
        return {"route": route, "language": language, "topic": topic,
                "code": code_blocks[0] if code_blocks else "", "current_exercise": current,
                "retries": 0, "feedback": "", "check_errors": [], "draft": "", "draft_json": None,
                "test_result": None, "context": "", "llm_calls": 1, "trace": trace,
                "weak_topics": state.get("weak_topics", []), "seen_exercises": state.get("seen_exercises", [])}

    def explain(state: TutorState) -> dict:
        out = chains.build_explain_chain().invoke({
            "question": state["question"], "history": _history(state),
            "language_name": LANG_NAME[state["language"]], "feedback": _feedback(state)})
        return {"draft": out["answer"], "context": out["book_context"] + "\n" + out["notes_context"],
                "llm_calls": state["llm_calls"] + 1, "trace": state["trace"] + ["explain"]}

    def exercise(state: TutorState) -> dict:
        lang = state["language"]
        ex = state.get("current_exercise") if state.get("retries") else None
        if ex is None:
            ex = select_exercise(state["topic"], state.get("weak_topics", []), state.get("seen_exercises", []))
        payload = json.dumps({"title": ex["title"], "statement": ex["statement_en"],
                              "signature": ex["signature"], "example": ex["example"]})
        try:
            card = chains.build_exercise_chain().invoke({
                "exercise": payload, "language_name": LANG_NAME[lang],
                "weak_topics": ", ".join(state.get("weak_topics", [])) or "none",
                "feedback": _feedback(state)})
            data = card.model_dump()
            L = LABELS[lang]
            text = (f"### {data['title']} ({ex['id']})\n\n**{L['task']}:** {data['statement']}\n\n"
                    f"**{L['sig']}:** `{data['signature']}`\n\n**{L['ex']}:** {data['example']}\n\n"
                    f"**{L['tip']}:** {data['tip']}\n\n_{L['id']} **{ex['id']}**._")
        except Exception:
            data, text = None, ""
        seen = state.get("seen_exercises", [])
        return {"draft": text, "draft_json": data, "current_exercise": ex,
                "seen_exercises": seen if ex["id"] in seen else seen + [ex["id"]],
                "llm_calls": state["llm_calls"] + 1, "trace": state["trace"] + ["exercise"]}

    def check_code(state: TutorState) -> dict:
        """Tool node: run the code in the sandbox + retrieve the concept, in parallel."""
        ex = state.get("current_exercise")
        topic = ex["topic"] if ex else (state["topic"] if state["topic"] != "none" else "functions")
        out = chains.build_code_check_chain().invoke(
            {"code": state["code"], "tests": ex["tests"] if ex else [], "topic": topic})
        return {"test_result": out["test_result"], "context": out["concept_context"],
                "trace": state["trace"] + ["check_code(tool)"]}

    def hint(state: TutorState) -> dict:
        ex = state.get("current_exercise")
        lang = state["language"]
        try:
            h = chains.build_hint_chain().invoke({
                "language_name": LANG_NAME[lang], "concept_context": state["context"],
                "history": _history(state), "feedback": _feedback(state),
                "exercise": f"{ex['id']} - {ex['statement_en']} ({ex['signature']})" if ex else "(free code, no exercise)",
                "code": state["code"], "test_report": chains.format_test_report(state["test_result"])})
            data = h.model_dump()
            L = LABELS[lang]
            r = state["test_result"]
            icon = "✅" if r and r["passed"] == r["total"] else "❌"
            score = f"{icon} {r['passed']}/{r['total']} tests\n\n" if r and r["total"] else ""
            text = (f"{score}**{L['diag']}:** {data['diagnosis']}\n\n**{L['hint']}:** {data['hint']}\n\n"
                    f"**{L['concept']}:** {data['concept']}\n\n**{L['next']}:** {data['next_step']}")
        except Exception:
            data, text = None, ""
        return {"draft": text, "draft_json": data, "llm_calls": state["llm_calls"] + 1,
                "trace": state["trace"] + ["hint"]}

    def off_topic(state: TutorState) -> dict:
        text = chains.build_off_topic_chain().invoke({
            "question": state["question"], "history": _history(state),
            "language_name": LANG_NAME[state["language"]], "feedback": _feedback(state)})
        return {"draft": text, "llm_calls": state["llm_calls"] + 1, "trace": state["trace"] + ["off_topic"]}

    def check(state: TutorState) -> dict:
        """Validate the answer: JSON, language, signature and no leaked solution."""
        errors = []
        draft, route = state.get("draft", ""), state["route"]
        if not draft.strip():
            errors.append("empty answer or JSON that does not match the required schema")
        if route in ("exercise", "check_code") and state.get("draft_json") is None:
            errors.append("the output was not valid JSON for the required schema")
        if route == "exercise" and state.get("draft_json"):
            fn = state["current_exercise"]["function_name"]
            if fn not in state["draft_json"]["signature"]:
                errors.append(f"the signature must keep the name '{fn}'")
        if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", draft):  # Qwen language drift
            errors.append("the answer contains Chinese/Japanese/Korean text; write only in " + LANG_NAME[state["language"]])
        if draft.strip() and detect_language(draft) != state["language"]:
            errors.append(f"the answer must be written in {LANG_NAME[state['language']]}")
        tr = state.get("test_result") or {}
        already_solved = route == "check_code" and tr.get("total") and tr.get("passed") == tr.get("total")
        # repeating the student's own correct code is not a leak
        if route != "off_topic" and not already_solved and leaks_solution(draft, state.get("current_exercise")):
            errors.append("LEAK: the answer contains code that solves the exercise; give hints only")
        retries = state["retries"] + (1 if errors else 0)
        feedback = ("\nIMPORTANT: your previous answer was rejected because: " + "; ".join(errors)
                    + ". Fix these problems.") if errors else ""
        return {"check_errors": errors, "retries": retries, "feedback": feedback,
                "trace": state["trace"] + ["check:" + ("ok" if not errors else "fail")]}

    def finalize(state: TutorState) -> dict:
        lang, errors = state["language"], state.get("check_errors", [])
        text = state.get("draft", "")
        if state["route"] == "check_code" and not state.get("code"):
            text = LABELS[lang]["nocode"]
        elif any(e.startswith("LEAK") for e in errors):
            text = LABELS[lang]["leak"]
        elif state["route"] == "off_topic" and errors:
            text = LABELS[lang]["offtopic"]   # safe fixed redirect
        elif not text.strip():
            text = LABELS[lang]["fail"]
        weak = list(state.get("weak_topics", []))
        r, ex = state.get("test_result"), state.get("current_exercise")
        if state["route"] == "check_code" and r and r["total"] and ex:
            if r["passed"] < r["total"] and ex["topic"] not in weak:
                weak.append(ex["topic"])
            elif r["passed"] == r["total"] and ex["topic"] in weak:
                weak.remove(ex["topic"])
        return {"draft": text, "weak_topics": weak, "messages": [AIMessage(content=text)],
                "trace": state["trace"] + ["finalize"]}

    # ------------------------------------------------------------------ edges
    def pick_route(state: TutorState) -> str:
        return state["route"]

    def after_check(state: TutorState) -> str:
        if not state["check_errors"] or state["retries"] > max_retries:
            return "finalize"
        return {"explain": "explain", "exercise": "exercise",
                "check_code": "hint", "off_topic": "off_topic"}[state["route"]]

    g = StateGraph(TutorState)
    for name, fn in [("router", router), ("explain", explain), ("exercise", exercise),
                     ("check_code", check_code), ("hint", hint), ("off_topic", off_topic),
                     ("check", check), ("finalize", finalize)]:
        g.add_node(name, fn)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", pick_route, ["explain", "exercise", "check_code", "off_topic"])
    g.add_edge("check_code", "hint")
    for n in ("explain", "exercise", "hint", "off_topic"):
        g.add_edge(n, "check")
    g.add_conditional_edges("check", after_check, ["finalize", "explain", "exercise", "hint", "off_topic"])
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())


def ask(graph, question: str, thread_id: str = "default") -> dict:
    """Run one conversation turn and return the final state plus latency."""
    t0 = time.perf_counter()
    state = graph.invoke({"question": question, "messages": [HumanMessage(content=question)]},
                         config={"configurable": {"thread_id": thread_id}})
    state["latency_s"] = round(time.perf_counter() - t0, 2)
    return state
