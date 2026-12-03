"""Entry point: Gradio chat (R13) or a clean CLI.

    python -m src.app            # Gradio (public link on Colab)
    python -m src.app --cli      # terminal chat, prints the node trace
"""
import argparse
import uuid

from .graph import ask, build_graph

WELCOME = ("👋 Hola, soy **PyTutor**. Puedo explicarte conceptos de Python, darte ejercicios y revisar tu código "
           "(pégalo entre ```). / Hi, I'm **PyTutor**: ask me about Python concepts, exercises, or paste your code.")


def footer(state: dict) -> str:
    return (f"\n\n<sub>route: {state['route']} · lang: {state['language']} · retries: {state['retries']} · "
            f"LLM calls: {state['llm_calls']} · {state['latency_s']} s · weak topics: "
            f"{', '.join(state.get('weak_topics', [])) or '-'}</sub>")


def run_cli(graph) -> None:
    thread = str(uuid.uuid4())
    print(WELCOME, "\n(type 'exit' to quit; finish multi-line code with an empty line)")
    while True:
        lines = [input("\nYou> ")]
        if lines[0].strip().lower() in ("exit", "quit", "salir"):
            break
        if "```" in lines[0] and lines[0].count("```") == 1:   # multi-line code block
            while True:
                lines.append(input("... "))
                if lines[-1].strip() == "```" or lines[-1] == "":
                    break
        state = ask(graph, "\n".join(lines), thread)
        print(f"\nPyTutor> {state['draft']}")
        print(f"[trace: {' -> '.join(state['trace'])} | {state['latency_s']} s]")


def run_gradio(graph, share: bool) -> None:
    import gradio as gr

    def respond(message, history, request: gr.Request):
        thread = getattr(request, "session_hash", None) or "gradio"
        state = ask(graph, message, thread)
        return state["draft"] + footer(state)

    gr.ChatInterface(
        respond, title="PyTutor", description=WELCOME,
        examples=["¿Qué es la recursión?", "Give me an exercise about loops",
                  "Revisa mi código del ex01:\n```python\ndef grade_label(score):\n    if score >= 7:\n        return 'pass'\n    elif score >= 9:\n        return 'excellent'\n    return 'fail'\n```"],
    ).launch(share=share)


def main() -> None:
    parser = argparse.ArgumentParser(description="PyTutor")
    parser.add_argument("--cli", action="store_true", help="terminal chat instead of Gradio")
    parser.add_argument("--share", action="store_true", help="public Gradio link (needed on Colab)")
    args = parser.parse_args()
    graph = build_graph()
    run_cli(graph) if args.cli else run_gradio(graph, args.share)


if __name__ == "__main__":
    main()
