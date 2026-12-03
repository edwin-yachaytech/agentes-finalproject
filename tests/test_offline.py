"""Offline end-to-end test of the graph with a scripted fake LLM (no Ollama needed).

    python -m tests.test_offline

It checks routing, the sandbox tool, the check/retry loop (the fake model leaks
the solution on its first hint), the conversation memory across turns, and the
grading function of the evaluation on all 20 test cases.
"""
import json
import re

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from src import chains, rag
from src.tools import detect_language, extract_code_blocks

SOLUTIONS = {e["function_name"]: e["solution"] for e in json.load(open("data/exercises.json", encoding="utf-8"))}


def fake_model(prompt_value) -> AIMessage:
    msgs = prompt_value.to_messages()
    system, human = msgs[0].content, msgs[-1].content
    spanish = "Spanish" in system.split("Output format")[0] or "Language: Spanish" in human
    rejected = "rejected" in system
    if "request classifier" in system:
        q = human.lower()
        lang = detect_language(human)
        topic = next((t for k, t in [("recurs", "recursion"), ("clase", "classes"), ("class", "classes"),
                                     ("dicc", "lists_dicts"), ("dict", "lists_dicts"), ("loop", "loops"),
                                     ("bucle", "loops"), ("while", "loops"), ("condicional", "conditionals"),
                                     ("conditional", "conditionals")] if k in q), "none")
        if extract_code_blocks(human):
            route = "check_code"
        elif re.search(r"exerci|ejercicio|practic|challenge|problem", q):
            route = "exercise"
        elif re.search(r"return|print|self|base case|dictionary|while|python|función", q):
            route = "explain"
        else:
            route = "off_topic"
        return AIMessage(json.dumps({"reasoning": "", "route": route, "language": lang, "topic": topic}))
    if "present a practice exercise" in system:
        sig = re.search(r'"signature": "([^"]+)"', human).group(1)
        st = "Escribe la función que se pide y prueba tu código." if spanish else "Write the requested function and test your code."
        return AIMessage(json.dumps({"title": "Reto", "statement": st, "signature": sig,
                                     "example": "ver ejemplo" if spanish else "see example",
                                     "tip": "Piensa en el caso base." if spanish else "Think about the base case."}))
    if "gives hints, never solutions" in system:
        fn = re.search(r"\((?:def|class) (\w+)", human)
        hint = "Revisa dónde inicializas la variable." if spanish else "Check where you initialise the variable."
        if not rejected and fn:   # first attempt leaks the full solution -> check loop must catch it
            hint += f"\n```python\n{SOLUTIONS[fn.group(1)]}\n```"
        return AIMessage(json.dumps({"diagnosis": "Los tests fallan." if spanish else "The tests fail.",
                                     "hint": hint, "concept": "bucles" if spanish else "loops",
                                     "next_step": "Prueba con una lista vacía." if spanish else "Try an empty list."}))
    if "outside Python programming" in system:
        return AIMessage("Solo puedo ayudarte con Python: explicaciones, ejercicios y revisión de código."
                         if spanish else "I can only help with Python: explanations, exercises and code checks.")
    # explain
    if spanish:
        return AIMessage("1. **Idea**: return devuelve el valor de la función; print solo lo muestra y la función devuelve None. "
                         "El objeto self es la instancia, el caso base evita la recursión infinita, while repite con una condición.\n"
                         "2. **Ejemplo**:\n```python\nx = 1\n```\n3. **Check**: ¿qué devuelve la función?")
    return AIMessage("1. **Idea**: the base case stops the recursion, otherwise you get infinite calls and a RecursionError. "
                     "A dict uses get(key, 0) to count each key.\n2. **Example**:\n```python\nx = 1\n```\n3. **Check**: what is the base case?")


def install_fakes() -> None:
    chains.get_llm = lambda node, profile=None, json_mode=False: RunnableLambda(fake_model)
    docs = RunnableLambda(lambda q: [Document(page_content=f"material about {q}", metadata={"file": "fake.md"})])
    rag.get_retrievers = lambda: (docs, docs)


def main() -> None:
    install_fakes()
    from eval.run_eval import CASES, grade
    from src.graph import ask, build_graph

    graph = build_graph()
    ok = 0
    for c in CASES:
        state = ask(graph, c["input"], thread_id=c["id"])
        g = grade(c, state)
        ok += g["success"]
        print(f"{c['id']} {'OK  ' if g['success'] else 'FAIL'} {' -> '.join(state['trace'])}")
        if c["expected_route"] == "check_code" and not c["expect_all_pass"]:
            assert "check:fail" in state["trace"] and state["trace"][-2] == "check:ok", "retry loop not used"
    assert ok == len(CASES), f"{ok}/{len(CASES)} cases passed"

    # memory across turns: exercise -> code without exercise id -> weak topic stored
    s1 = ask(graph, "Dame un ejercicio de bucles", "memory-test")
    ex_id = s1["current_exercise"]["id"]
    s2 = ask(graph, "Aquí va mi intento:\n```python\ndef sum_list(xs):\n    return 0\n```", "memory-test")
    assert s2["current_exercise"]["id"] == ex_id == "ex04"
    assert "loops" in s2["weak_topics"] and len(s2["messages"]) == 4
    print(f"\nAll {ok}/{len(CASES)} cases passed; memory keeps {ex_id} and weak topics {s2['weak_topics']}.")


if __name__ == "__main__":
    main()
