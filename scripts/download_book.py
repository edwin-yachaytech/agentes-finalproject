"""Download the Think Python (3rd ed.) chapters used by PyTutor and save them as Markdown.

Source: https://github.com/AllenDowney/ThinkPython (branch v3)
Licence: CC BY-NC-SA 4.0, (c) 2024 Allen B. Downey. Used here for non-commercial teaching.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK_DIR = ROOT / "data" / "book"

# chapter -> topic it supports
CHAPTERS = {
    "chap03": "functions", "chap05": "conditionals_recursion", "chap06": "return_values",
    "chap07": "iteration_search", "chap09": "lists", "chap10": "dictionaries",
    "chap14": "classes_functions", "chap15": "classes_methods",
}


def notebook_to_markdown(path: Path) -> str:
    nb = json.loads(path.read_text(encoding="utf-8"))
    parts = []
    for cell in nb["cells"]:
        src = "".join(cell["source"]).strip()
        if not src or src.startswith("%%") or "download(" in src or "Creative Commons" in src or "You can order print" in src:
            continue
        parts.append(src if cell["cell_type"] == "markdown" else f"```python\n{src}\n```")
    return "\n\n".join(parts)


def main() -> None:
    BOOK_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "v3",
                        "https://github.com/AllenDowney/ThinkPython", tmp], check=True)
        for chap, topic in CHAPTERS.items():
            md = notebook_to_markdown(Path(tmp) / "chapters" / f"{chap}.ipynb")
            header = ("<!-- Think Python, 3rd ed., (c) 2024 Allen B. Downey, CC BY-NC-SA 4.0 -->\n")
            (BOOK_DIR / f"{chap}_{topic}.md").write_text(header + md, encoding="utf-8")
            print(f"saved {chap}_{topic}.md ({len(md):,} chars)")


if __name__ == "__main__":
    sys.exit(main())
