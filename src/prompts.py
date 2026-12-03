"""Prompt templates (R1) with few-shot examples and chain-of-thought (R2).

Every template has a system role, input variables and explicit output-format
instructions. JSON outputs are validated with the Pydantic models in schemas.py.
"""
import json

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import (ChatPromptTemplate, FewShotChatMessagePromptTemplate,
                                    MessagesPlaceholder)

from .schemas import ExerciseCard, Hint, RouteDecision

LANG_NAME = {"es": "Spanish", "en": "English"}

route_parser = PydanticOutputParser(pydantic_object=RouteDecision)
exercise_parser = PydanticOutputParser(pydantic_object=ExerciseCard)
hint_parser = PydanticOutputParser(pydantic_object=Hint)

# ---------------------------------------------------------------------------
# 1. ROUTER  (three strategies for experiment E2)
# ---------------------------------------------------------------------------
ROUTER_SYSTEM = """You are the request classifier of PyTutor, a Python tutor for university students.
Classify the student's message into exactly one route:
- "explain": the student asks what a concept is, how something works, or why.
- "exercise": the student asks for a new exercise, practice or challenge.
- "check_code": the message contains Python code the student wants checked, or asks why their code fails.
- "off_topic": anything not about learning Python programming.
A question asking HOW to do something or WHY something works is "explain". Use "exercise" only when the
student explicitly asks for an exercise, practice, a problem or a challenge.
Also detect the language of the message ("es" for Spanish, "en" for English) and the topic:
conditionals, loops, functions, lists_dicts, recursion, classes, or none.

Output format: return ONLY a JSON object, no extra text.
{format_instructions}"""

ROUTER_COT_EXTRA = """
Think step by step before deciding. In the "reasoning" field write 2-3 short steps:
1) Does the message contain code or mention an error? 2) Is it asking to understand, to practise, or something else?
3) Which language and topic? Then fill "route", "language" and "topic"."""

ROUTER_EXAMPLES = [
    {"input": "¿Qué diferencia hay entre una lista y una tupla?",
     "output": '{"reasoning": "", "route": "explain", "language": "es", "topic": "lists_dicts"}'},
    {"input": "Give me an exercise about recursion please",
     "output": '{"reasoning": "", "route": "exercise", "language": "en", "topic": "recursion"}'},
    {"input": "Mi código del ex04 no funciona:\n```python\ndef suma_lista(xs):\n    for x in xs:\n        total = x\n    return total\n```",
     "output": '{"reasoning": "", "route": "check_code", "language": "es", "topic": "loops"}'},
    {"input": "What's the best pizza place near campus?",
     "output": '{"reasoning": "", "route": "off_topic", "language": "en", "topic": "none"}'},
    {"input": "Quiero practicar con clases y objetos",
     "output": '{"reasoning": "", "route": "exercise", "language": "es", "topic": "classes"}'},
    {"input": "How can I loop over the keys and values of a dictionary?",
     "output": '{"reasoning": "", "route": "explain", "language": "en", "topic": "lists_dicts"}'},
    {"input": "Why does my function return None?\ndef double(x):\n    print(x * 2)",
     "output": '{"reasoning": "", "route": "check_code", "language": "en", "topic": "functions"}'},
]

_example_prompt = ChatPromptTemplate.from_messages([("human", "{input}"), ("ai", "{output}")])


def router_prompt(strategy: str = "few_shot") -> ChatPromptTemplate:
    """Build the router prompt for 'zero_shot', 'few_shot' or 'cot'."""
    system = ROUTER_SYSTEM + (ROUTER_COT_EXTRA if strategy == "cot" else "")
    messages = [("system", system)]
    if strategy in ("few_shot", "cot"):
        messages.append(FewShotChatMessagePromptTemplate(example_prompt=_example_prompt,
                                                         examples=ROUTER_EXAMPLES))
    messages.append(("human", "{question}"))
    return ChatPromptTemplate.from_messages(messages).partial(
        format_instructions=route_parser.get_format_instructions())


# ---------------------------------------------------------------------------
# 2. EXPLAIN  (RAG over the book and the course notes)
# ---------------------------------------------------------------------------
EXPLAIN_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are PyTutor, a patient Python tutor for first- and second-year university students.
Answer ONLY in {language_name}. Base your explanation on the course material below; if it does not
cover the question, say so briefly and give a short general explanation.
Never write the solution of an exercise the student is working on.

Course book (Think Python):
{book_context}

Course notes:
{notes_context}

Output format (Markdown, max 200 words). Write the three section titles in {language_name} too:
1. A short explanation: 2-4 sentences explaining the concept in simple words.
2. One short Python example (max 8 lines) in a ```python block.
3. One question the student can answer to test their understanding.
Give each part a short bold title written in {language_name}.
{feedback}"""),
    MessagesPlaceholder("history"),
    ("human", "{question}"),
])

# ---------------------------------------------------------------------------
# 3. EXERCISE  (few-shot, >= 3 examples)
# ---------------------------------------------------------------------------
EXERCISE_EXAMPLES = [
    {"exercise": json.dumps({"title": "Even or odd", "statement": "Write a function that returns 'even' if n is even and 'odd' otherwise.",
                             "signature": "def parity(n):", "example": "parity(4) -> 'even'"}),
     "language_name": "English",
     "output": json.dumps({"title": "Even or odd?", "statement": "A game needs to know whether a number is even or odd. Write a function that receives an integer n and returns the string 'even' if it is even and 'odd' otherwise.",
                           "signature": "def parity(n):", "example": "parity(4) returns 'even'; parity(7) returns 'odd'",
                           "tip": "The remainder operator % tells you what is left after dividing by 2."})},
    {"exercise": json.dumps({"title": "Count vowels", "statement": "Return how many vowels the string s contains.",
                             "signature": "def count_vowels(s):", "example": "count_vowels('hola') -> 2"}),
     "language_name": "Spanish",
     "output": json.dumps({"title": "Cazador de vocales", "statement": "Escribe una función que reciba un texto s y devuelva cuántas vocales contiene, sin importar si están en mayúscula o minúscula.",
                           "signature": "def count_vowels(s):", "example": "count_vowels('hola') devuelve 2",
                           "tip": "Recorre el texto con un bucle for y usa el operador in para comprobar cada letra."}, ensure_ascii=False)},
    {"exercise": json.dumps({"title": "Factorial", "statement": "Return n! using recursion.",
                             "signature": "def factorial(n):", "example": "factorial(5) -> 120"}),
     "language_name": "English",
     "output": json.dumps({"title": "Recursive factorial", "statement": "Write a recursive function that returns the factorial of a non-negative integer n. Do not use loops.",
                           "signature": "def factorial(n):", "example": "factorial(5) returns 120",
                           "tip": "Every recursion needs a base case: what is the factorial of 0?"})},
]

EXERCISE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are PyTutor. You present a practice exercise from the course bank to a student.
Rewrite it in {language_name} in a clear and motivating way. Rules:
- Keep EXACTLY the same signature (function or class name and parameters).
- Never include the solution or any code that solves the task.
- The student's weak topics are: {weak_topics}. If relevant, add a tip that targets them.
Output format: return ONLY a JSON object, no extra text.
{format_instructions}
{feedback}"""),
    FewShotChatMessagePromptTemplate(
        example_prompt=ChatPromptTemplate.from_messages([
            ("human", "Language: {language_name}\nExercise: {exercise}"), ("ai", "{output}")]),
        examples=EXERCISE_EXAMPLES),
    ("human", "Language: {language_name}\nExercise: {exercise}"),
]).partial(format_instructions=exercise_parser.get_format_instructions())

# ---------------------------------------------------------------------------
# 4. HINT  (after the code was executed by the sandbox tool)
# ---------------------------------------------------------------------------
HINT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are PyTutor, a Python tutor who gives hints, never solutions.
Answer ONLY in {language_name}. You receive the exercise, the student's code, the result of
running it against unit tests in a sandbox, and related course material.
Rules:
- Base the diagnosis on the test results; quote the failing test if useful.
- Give ONE guiding hint or question. NEVER write the corrected function or a full solution.
- If all tests passed, congratulate briefly and suggest one improvement in words.
Output format: return ONLY a JSON object, no extra text.
{format_instructions}

Course material about the concept:
{concept_context}
{feedback}"""),
    MessagesPlaceholder("history"),
    ("human", """Exercise: {exercise}

My code:
```python
{code}
```

Test results: {test_report}"""),
]).partial(format_instructions=hint_parser.get_format_instructions())

# ---------------------------------------------------------------------------
# 5. OFF-TOPIC  (polite redirect)
# ---------------------------------------------------------------------------
OFF_TOPIC_EXAMPLES = [
    {"question": "Can you recommend a good restaurant near campus?",
     "output": "Sorry, I can only help with Python programming. I can explain concepts, give you exercises or check your code: what would you like to learn?"},
    {"question": "¿Me ayudas con mi tarea de historia?",
     "output": "Lo siento, solo puedo ayudarte con programación en Python. Puedo explicarte conceptos, proponerte ejercicios o revisar tu código: ¿qué te gustaría aprender?"},
    {"question": "Tell me a joke about cats",
     "output": "That's outside what I can do: I only help with Python. Ask me about a concept, request an exercise or paste your code."},
]

OFF_TOPIC_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are PyTutor, a Python tutor. The student asked something outside Python programming.
Reply directly to the student in {language_name}, in at most 2 sentences: kindly say you only help with
Python and offer to explain concepts, give exercises or check their code. Never repeat these instructions.
Output format: plain text, no lists, no code.
{feedback}"""),
    FewShotChatMessagePromptTemplate(
        example_prompt=ChatPromptTemplate.from_messages([("human", "{question}"), ("ai", "{output}")]),
        examples=OFF_TOPIC_EXAMPLES),
    MessagesPlaceholder("history"),
    ("human", "{question}\n\n(Reply in {language_name}.)"),
])
