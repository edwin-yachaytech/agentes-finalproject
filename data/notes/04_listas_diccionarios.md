# Listas y diccionarios

## Listas
Secuencia ordenada y mutable: `xs = [3, 1, 2]`. Índices desde 0; `xs[-1]` es el último. Métodos útiles: `append`, `extend`, `pop`, `sort`, `index`. `len(xs)` da el tamaño.
- Una lista vacía es `[]`.
- `xs.sort()` modifica la lista y devuelve `None`; `sorted(xs)` devuelve una lista nueva.
- Asignar `ys = xs` **no** copia: ambas variables apuntan a la misma lista. Usa `xs.copy()` o `list(xs)`.

## Diccionarios
Asocian claves con valores: `edad = {"ana": 20, "luis": 22}`. Acceso con `edad["ana"]`; si la clave no existe, `KeyError`. `edad.get("eva", 0)` devuelve 0 en ese caso.

### Patrón contador
```python
conteo = {}
for palabra in texto.split():
    conteo[palabra] = conteo.get(palabra, 0) + 1
```

### Recorrer
`for clave, valor in d.items():` recorre pares. Las claves deben ser inmutables (números, cadenas, tuplas).

## Errores frecuentes
- Modificar la lista que recibe la función cuando se pedía devolver una nueva.
- Acceder a una clave inexistente sin `get`.
- Confundir `append` (añade un elemento) con `extend` (añade varios).
