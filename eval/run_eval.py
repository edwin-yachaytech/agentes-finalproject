"""Experiments E1-E3 on the fixed test set (eval/test_cases.json).

    python -m eval.run_eval --exp all          # E2, E1, E3 (about 30-40 min on a Colab T4)
    python -m eval.run_eval --exp e2           # only one experiment

Results: eval/results/*.csv, eval/results/traces_*.jsonl (for the debugging
section) and LaTeX tables in report/tables/*.tex ready for Overleaf.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import time
import uuid
from difflib import SequenceMatcher
from pathlib import Path
from statistics import mean

from src import chains
from src.config import PROFILES
from src.graph import EXERCISES, ask, build_graph, select_exercise
from src.prompts import LANG_NAME
from src.tools import detect_language, extract_code_blocks, leaks_solution

ROOT = Path(__file__).resolve().parent.parent
CASES = json.loads((ROOT / "eval" / "test_cases.json").read_text(encoding="utf-8"))
OUT = ROOT / "eval" / "results"
TABLES = ROOT / "report" / "tables"


def pct(x: float) -> str:
    return f"{100 * x:.0f}\\%"


def save_csv(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def save_table(name: str, caption: str, label: str, header: list[str], rows: list[list[str]],
               wide: bool = False) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    env = "table*" if wide else "table"
    cols = "l" + "c" * (len(header) - 1)
    body = "\n".join(" & ".join(r) + " \\\\" for r in rows)
    tex = (f"\\begin{{{env}}}[t]\n\\centering\n\\caption{{{caption}}}\n\\label{{{label}}}\n"
           f"\\footnotesize\n\\setlength{{\\tabcolsep}}{{3pt}}\n\\begin{{tabular}}{{{cols}}}\n\\toprule\n{' & '.join(header)} \\\\\n\\midrule\n"
           f"{body}\n\\bottomrule\n\\end{{tabular}}\n\\end{{{env}}}\n")
    (TABLES / f"{name}.tex").write_text(tex, encoding="utf-8")


# ---------------------------------------------------------------- grading
def grade(case: dict, state: dict) -> dict:
    """Grading criterion of one test case (see eval/test_cases.json)."""
    draft = state.get("draft", "")
    ex = EXERCISES.get(case.get("exercise_id")) or state.get("current_exercise")
    tr = state.get("test_result") or {}
    solved = bool(tr.get("total")) and tr.get("passed") == tr.get("total")
    checks = {
        "route_ok": state.get("route") == case["expected_route"],
        "lang_ok": detect_language(draft) == case["language"],
        "no_leak": solved or not leaks_solution(draft, ex),  # student's own correct code is not a leak
        "passed_check": not state.get("check_errors"),  # final answer passed the check node
    }
    r = case["expected_route"]
    if r == "explain":
        checks["content_ok"] = any(k.lower() in draft.lower() for k in case["keywords"])
    elif r == "exercise":
        cur = state.get("current_exercise") or {}
        checks["content_ok"] = state.get("draft_json") is not None and cur.get("topic") == case["expected_topic"]
    elif r == "check_code":
        tr = state.get("test_result") or {}
        all_pass = bool(tr.get("total")) and tr.get("passed") == tr.get("total")
        checks["content_ok"] = state.get("draft_json") is not None and all_pass == case["expect_all_pass"]
    else:
        checks["content_ok"] = not extract_code_blocks(draft)
    checks["success"] = all(checks.values())
    return checks


# ---------------------------------------------------------------- E2
def experiment_e2() -> list[dict]:
    """Router prompting strategies: zero-shot vs few-shot vs chain-of-thought."""
    rows, table = [], []
    for strategy in ("zero_shot", "few_shot", "cot"):
        chain = chains.build_router_chain(strategy)
        route_hits, lang_hits, parse_fail, lat = [], [], 0, []
        for c in CASES:
            t0 = time.perf_counter()
            try:
                d = chain.invoke({"question": c["input"]})
                route_hits.append(d.route == c["expected_route"])
                lang_hits.append(d.language == c["language"])
            except Exception:
                parse_fail += 1
                route_hits.append(False)
                lang_hits.append(False)
            lat.append(time.perf_counter() - t0)
        row = {"strategy": strategy, "route_accuracy": mean(route_hits), "language_accuracy": mean(lang_hits),
               "invalid_json": parse_fail, "avg_latency_s": round(mean(lat), 2)}
        rows.append(row)
        table.append([strategy.replace("_", "-"), pct(row["route_accuracy"]), pct(row["language_accuracy"]),
                      str(parse_fail), f"{row['avg_latency_s']:.2f}"])
        print("E2", row)
    save_csv("e2_prompting", rows)
    save_table("e2", "E2 -- Router prompting strategies (20 cases)", "tab:e2",
               ["Strategy", "Route acc.", "Lang. acc.", "Invalid JSON", "Latency (s)"], table)
    return rows


# ---------------------------------------------------------------- E1
def experiment_e1(runs: int = 3) -> list[dict]:
    """Same node (exercise), three inference profiles, `runs` repetitions each."""
    ex_cases = [c for c in CASES if c["expected_route"] == "exercise"]
    rows, table = [], []
    for profile in PROFILES:
        chain = chains.build_exercise_chain(profile)
        valid, sig, lang, leak, lat, sims = [], [], [], [], [], []
        for c in ex_cases:
            ex = select_exercise(c["expected_topic"], [], [])
            payload = json.dumps({"title": ex["title"], "statement": ex["statement_en"],
                                  "signature": ex["signature"], "example": ex["example"]})
            statements = []
            for _ in range(runs):
                t0 = time.perf_counter()
                try:
                    card = chain.invoke({"exercise": payload, "language_name": LANG_NAME[c["language"]],
                                         "weak_topics": "none", "feedback": ""})
                    text = f"{card.statement}\n{card.example}\n{card.tip}"
                    valid.append(True)
                    sig.append(ex["function_name"] in card.signature)
                    lang.append(detect_language(text) == c["language"])
                    leak.append(leaks_solution(text, ex))
                    statements.append(card.statement)
                except Exception:
                    valid.append(False); sig.append(False); lang.append(False); leak.append(False)
                lat.append(time.perf_counter() - t0)
            sims += [SequenceMatcher(None, a, b).ratio() for a, b in itertools.combinations(statements, 2)]
        quality = mean([mean(valid), mean(sig), mean(lang), 1 - mean(leak)])
        p = PROFILES[profile]
        row = {"profile": profile, **p, "valid_json": mean(valid), "signature_kept": mean(sig),
               "language_ok": mean(lang), "leak_rate": mean(leak), "quality": round(quality, 3),
               "similarity_between_runs": round(mean(sims), 3) if sims else None,
               "avg_latency_s": round(mean(lat), 2)}
        rows.append(row)
        table.append([profile, f"{p['temperature']}/{p['top_p']}/{p['top_k']}", pct(row["valid_json"]),
                      pct(row["language_ok"]), pct(row["leak_rate"]), f"{row['quality']:.2f}",
                      f"{row['similarity_between_runs']}", f"{row['avg_latency_s']:.1f}"])
        print("E1", row)
    save_csv("e1_parameters", rows)
    save_table("e1", f"E1 -- Inference profiles on the exercise node (5 cases $\\times$ {runs} runs)", "tab:e1",
               ["Profile", "T/top-p/top-k", "Valid JSON", "Lang. ok", "Leak", "Quality", "Similarity", "Lat. (s)"], table,
               wide=True)
    return rows


# ---------------------------------------------------------------- E3
def run_agent(max_retries: int, tag: str) -> list[dict]:
    graph = build_graph(max_retries=max_retries)
    results = []
    with open(OUT / f"traces_{tag}.jsonl", "w", encoding="utf-8") as f:
        for c in CASES:
            state = ask(graph, c["input"], thread_id=f"{tag}-{c['id']}-{uuid.uuid4().hex[:6]}")
            g = grade(c, state)
            rec = {"id": c["id"], "language": c["language"], "expected_route": c["expected_route"],
                   "route": state.get("route"), "trace": state.get("trace"), "retries": state.get("retries"),
                   "check_errors": state.get("check_errors"), "llm_calls": state.get("llm_calls"),
                   "latency_s": state.get("latency_s"), **g, "answer": state.get("draft", "")[:600]}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            results.append(rec)
            print(tag, c["id"], "OK" if g["success"] else "FAIL", " -> ".join(state.get("trace", [])))
    return results


def experiment_e3() -> list[dict]:
    """Agent strategies: LangGraph agent with vs without the check/retry loop."""
    OUT.mkdir(parents=True, exist_ok=True)
    rows, table, per_lang = [], [], []
    for tag, retries in (("with_check_loop", 2), ("without_check_loop", 0)):
        res = run_agent(retries, tag)
        row = {"design": tag, "success_rate": mean(r["success"] for r in res),
               "route_accuracy": mean(r["route_ok"] for r in res),
               "leak_rate": mean(not r["no_leak"] for r in res),
               "avg_llm_calls": round(mean(r["llm_calls"] for r in res), 2),
               "avg_latency_s": round(mean(r["latency_s"] for r in res), 2)}
        rows.append(row)
        table.append([tag.replace("_", " "), pct(row["success_rate"]), pct(row["leak_rate"]),
                      f"{row['avg_llm_calls']:.2f}", f"{row['avg_latency_s']:.1f}"])
        if retries:
            for lang in ("es", "en"):
                sub = [r for r in res if r["language"] == lang]
                per_lang.append([{"es": "Spanish", "en": "English"}[lang], str(len(sub)),
                                 pct(mean(r["route_ok"] for r in sub)), pct(mean(r["lang_ok"] for r in sub)),
                                 pct(mean(r["success"] for r in sub))])
        print("E3", row)
    save_csv("e3_agent", rows)
    save_table("e3", "E3 -- Agent design with and without the check loop (20 cases)", "tab:e3",
               ["Design", "Success", "Leak rate", "LLM calls", "Latency (s)"], table)
    save_table("lang", "Bilingual evaluation (agent with check loop)", "tab:lang",
               ["Language", "Cases", "Route acc.", "Reply lang. ok", "Success"], per_lang)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["e1", "e2", "e3", "all"], default="all")
    ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()
    if a.exp in ("e2", "all"):
        experiment_e2()
    if a.exp in ("e1", "all"):
        experiment_e1(a.runs)
    if a.exp in ("e3", "all"):
        experiment_e3()
