# PyTutor – Bilingual Agentic Tutor for Python Programming Courses

PyTutor is a Spanish–English tutor for six Python topics (conditionals, loops, functions,
lists/dicts, recursion, classes). It explains concepts from the course material, gives
exercises targeted to the student's weak topics, and checks student code by **running it
against unit tests in a sandbox** and answering with hints, never with the full solution.

Built with **LangChain + LangGraph** and **open-weight models** (Qwen2.5 3B/7B, bge-m3) served
by **Ollama**. Runs on a free Google Colab T4 GPU.

Author: Edwin Fabricio Q. (ID 1150762506) – AI Agents final project, Option B.

## Run it (4 commands, Linux or Colab with a T4 GPU)

```bash
git clone <your-repo-url> pytutor && cd pytutor
bash scripts/setup_colab.sh          # installs Ollama, pulls the 3 models, pip installs requirements
python scripts/build_index.py        # downloads Think Python chapters (if missing) + builds the Chroma index
python -m src.app --share            # Gradio chat with a public link (or: python -m src.app --cli)
```

On Colab, open `PyTutor_Colab.ipynb` and run the cells in order (same commands).

Other commands:

| Command | What it does |
|---|---|
| `python -m tests.test_offline` | End-to-end test of the graph with a scripted fake LLM (no Ollama needed) |
| `python -m eval.run_eval --exp all` | Experiments E1–E3 → `eval/results/` and LaTeX tables in `report/tables/` |
| `PYTUTOR_LARGE_MODEL=llama3.1:8b python -m src.app` | Swap a model without touching the code |
| `PYTUTOR_MAX_RETRIES=0 python -m src.app --cli` | Run without the check loop |

## Architecture

```
START -> router --(conditional edge)--> explain   (RAG: book || notes) -----------> check
                                    --> exercise  (bank + few-shot)  -------------> check
                                    --> check_code (sandbox tool || retrieval) -> hint -> check
                                    --> off_topic --------------------------------> check
check --ok / retries exhausted--> finalize -> END
check --fail--> back to the node that produced the answer (max 2 retries)
```

The typed state is saved per conversation with a LangGraph checkpointer (history, current
exercise, weak topics). Each node has its own model and sampling parameters (`src/config.py`).

## How the requirements are met

| ID | Where |
|---|---|
| R1 Prompt templates | `src/prompts.py`: router, explain, exercise, hint, off-topic (system role, variables, output format) |
| R2 Few-shot / CoT | Router: 6 examples + CoT variant; exercise: 3 examples |
| R3 Sequential chain | `src/chains.py`: `prompt \| llm \| PydanticOutputParser` (router, exercise, hint) |
| R4 Parallel chain | `RunnableParallel`: book ‖ notes retrieval (explain); sandbox tests ‖ concept retrieval (check code) |
| R5 Router | LangGraph conditional edge with 4 routes (`src/graph.py`) |
| R6 Memory | `MemorySaver` checkpointer + message buffer (last 6 messages) + weak topics |
| R7 LangGraph | `TutorState` TypedDict, 8 nodes, 2 conditional edges, check/retry loop |
| R8 Tool use | `run_python_tests` sandboxed code execution (`src/tools.py`) |
| R9 Structured output | Pydantic `RouteDecision`, `ExerciseCard`, `Hint` (`src/schemas.py`) |
| R10 Open LLM | Ollama: qwen2.5:3b, qwen2.5:7b, bge-m3 |
| R11 Parameters | Per-node temperature / top-p / top-k in `src/config.py`, tested in E1 |
| R12 Advanced technique | RAG over Think Python + course notes (Chroma) |
| R13 UI | Gradio chat (`src/app.py`) and CLI |

## Sandbox (security decision)

Student code is untrusted, so it runs in a separate subprocess with a 5 s timeout, a 256 MB
memory limit, a CPU-time limit, an empty environment, a temporary directory and no network
(`unshare -n` network namespace when available + disabled `socket` module). See `src/tools.py`.

## "No full solution" metric

A reply **leaks** the solution if any code block in it passes all the unit tests of the current
exercise. The check node uses this test to trigger a retry, and the evaluation reports the leak rate.

## Repository layout

```
src/        config, schemas, prompts, tools (sandbox), rag, chains, graph, app
data/       exercises.json (15 exercises + tests), notes/ (course notes), book/ (Think Python chapters)
eval/       test_cases.json (20 cases, 10 ES + 10 EN), run_eval.py, experiments.ipynb
tests/      test_offline.py (fake LLM end-to-end test)
report/     main.tex (IEEE paper for Overleaf) + tables/
docs/       demo video script, oral-defence guide, AI-usage log
```

## Data and licences

- *Think Python*, 3rd ed., © 2024 Allen B. Downey, CC BY-NC-SA 4.0 (chapters 3, 5, 6, 7, 9, 10, 14, 15).
- Course notes, exercises and test cases: written for this project.
- No personal data is stored; conversations live only in memory while the app runs.
