# Guía de trabajo y defensa (para Edwin)

## Plan hasta la entrega (menos de 1 semana)

| Día | Qué hacer | Resultado |
|---|---|---|
| 1 | Subir el zip a Colab (GPU T4), ejecutar `PyTutor_Colab.ipynb` hasta el paso 5. Correr `python -m tests.test_offline`. Probar en el chat una pregunta de cada ruta en español e inglés. Leer `src/graph.py` de arriba abajo. | Agente funcionando de punta a punta |
| 2 | Revisar y **ampliar tus apuntes** en `data/notes/` (son un borrador; deben ser tuyos). Volver a correr `scripts/build_index.py`. Si algún caso falla, ajustar prompts en `src/prompts.py`. Correr E2 y E1. | Tablas E1 y E2 |
| 3 | Correr E3. Abrir `eval/results/traces_with_check_loop.jsonl`, elegir un fallo o un reintento real para la sección de *debugging*. Descargar `results.zip` y subir `report/tables/*.tex` a Overleaf. | Tablas E3 y bilingüe, fallo documentado |
| 4 | Completar los `[TODO]` rojos del informe con tus números y análisis. Revisar que queden 4–6 páginas. Grabar el vídeo (guion en `docs/video_script.md`). | Informe PDF y vídeo |
| 5 | Crear el repo en GitHub, subir el código, revisar el README, completar el registro de uso de IA. Ensayar la defensa con las preguntas de abajo. | Entrega final |

Consejo: el modelo 7B tarda unos segundos por llamada en Colab; los experimentos completos llevan ~30–40 min. Si Colab va muy lento, usa el plan B: `PYTUTOR_LARGE_MODEL=qwen2.5:3b` (y anótalo en el informe).

## Cómo funciona, en una frase por archivo

- `config.py`: modelos, perfiles de temperatura/top-p/top-k por nodo, límites del sandbox.
- `schemas.py`: modelos Pydantic de las salidas JSON (router, ejercicio, pista).
- `prompts.py`: las 5 plantillas; el router tiene 3 variantes (zero-shot, few-shot, CoT).
- `tools.py`: el sandbox que ejecuta el código del estudiante, el test de filtración y la detección de idioma.
- `rag.py`: índice Chroma con el libro y los apuntes; dos retrievers filtrados.
- `chains.py`: cadenas LCEL secuenciales y las dos `RunnableParallel`.
- `graph.py`: el estado, los 8 nodos, las aristas condicionales y el bucle de verificación.
- `app.py`: Gradio y CLI.

## Preguntas probables en la defensa

**¿Por qué dos modelos?** El router solo clasifica y devuelve JSON corto: el 3B es suficiente y más rápido. Explicar y dar pistas requiere más calidad: 7B. La especificación lo permite.

**¿Por qué esos parámetros?** Router y pistas: T=0.1, top-k=20, porque necesitamos JSON estable y repetible. Explicaciones: 0.6/40, texto natural pero anclado al material. Ejercicios: 0.9/100, para que dos estudiantes no reciban el mismo enunciado. E1 lo comprueba.

**¿Dónde está el bucle?** En `after_check` (graph.py): si el nodo `check` encuentra errores y quedan reintentos, vuelve al nodo que generó la respuesta con el motivo del rechazo en `feedback`.

**¿Qué es la memoria?** El checkpointer `MemorySaver` guarda el estado por `thread_id`. Así se recuerda el historial (se pasan los últimos 6 mensajes al prompt), el ejercicio actual (puedes enviar código sin decir "ex04") y los temas débiles.

**¿Cómo sabes que no da la solución?** Test de filtración: cualquier bloque de código de la respuesta se ejecuta contra los tests del ejercicio; si los pasa todos, es una filtración y se reintenta. Si se agotan los reintentos, `finalize` lo sustituye por un mensaje seguro.

**¿Es seguro ejecutar código ajeno?** Subproceso aparte, timeout 5 s, 256 MB, límite de CPU, sin red, entorno vacío y carpeta temporal. Limitación: no es un contenedor; para producción usaría Docker o una VM.

**¿Qué es paralelo?** Explicar: busca en el libro y en los apuntes a la vez. Revisar código: ejecuta los tests y recupera el concepto a la vez.

## Cambios en vivo (practícalos antes)

- **Cambiar el modelo**: `PYTUTOR_LARGE_MODEL=llama3.2:3b python -m src.app --cli` (antes `ollama pull llama3.2:3b`), o editar `config.py`.
- **Cambiar un prompt**: editar el texto en `prompts.py` (por ejemplo, limitar la explicación a 100 palabras) y relanzar.
- **Cambiar parámetros**: editar `PROFILES` o `NODE_CONFIG` en `config.py`.
- **Añadir una ruta** (por ejemplo `quiz`):
  1. `schemas.py`: añadir `"quiz"` al `Literal` de `Route`.
  2. `prompts.py`: describir la ruta en `ROUTER_SYSTEM`, añadir un ejemplo y crear `QUIZ_PROMPT`.
  3. `chains.py`: `build_quiz_chain()` y añadir `"quiz"` a `NODE_CONFIG` en `config.py`.
  4. `graph.py`: función `quiz(state)`, `g.add_node("quiz", quiz)`, añadir `"quiz"` a la lista del `add_conditional_edges` del router, `g.add_edge("quiz", "check")`, y `"quiz": "quiz"` en el diccionario de `after_check` y en la lista del segundo `add_conditional_edges`.
