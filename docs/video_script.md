# Guion del vídeo de demostración (3–5 min)

Graba la pantalla de Colab con el chat de Gradio abierto (`python -m src.app --share`).
Deja visible la línea pequeña bajo cada respuesta (ruta, idioma, reintentos, llamadas al LLM, tiempo).
Consejo: haz una pregunta de calentamiento antes de grabar para que los modelos ya estén cargados.

| Tiempo | Pantalla | Qué decir |
|---|---|---|
| 0:00–0:30 | Diagrama (figura del informe) | Problema: estudiantes atascados fuera de clase y chatbots que dan la solución completa. PyTutor: tutor bilingüe con LangGraph y modelos abiertos en Colab. |
| 0:30–1:00 | `src/graph.py` o el diagrama | Router con 4 rutas, herramienta de ejecución de código, RAG en paralelo, nodo de verificación con reintento, memoria. |
| 1:00–1:45 | Chat: **ruta explain (ES)** – "¿Qué diferencia hay entre return y print en una función?" | Señalar: respuesta en español, basada en el libro y los apuntes, con ejemplo y pregunta de comprobación. |
| 1:45–2:30 | Chat: **ruta exercise (EN)** – "I want a challenge with loops" | El ejercicio viene del banco con tests; el enunciado se reescribe en el idioma del estudiante. Anotar el id (p. ej. ex04). |
| 2:30–3:30 | Chat: **ruta check_code (ES)** – pegar el código con error de `tc11` (sum_list con `total = x`) sin escribir el id | La memoria recuerda el ejercicio actual. El sandbox ejecuta los tests (2/4). La pista no da la solución. Si aparece `retries: 1`, explicar que el nodo check detectó una filtración y regeneró. |
| 3:30–3:50 | Chat: **ruta off_topic (EN)** – "What's the weather like in Quito today?" | Redirección educada. |
| 3:50–4:30 | Terminal: `python -m eval.run_eval` o las tablas del informe | Resultados de E1–E3 en una frase cada uno y el caso de fallo documentado. |
| 4:30–4:50 | Cierre | Limitaciones (sandbox sin contenedor, test pequeño) y trabajo futuro. |
