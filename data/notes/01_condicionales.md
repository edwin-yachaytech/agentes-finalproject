# Condicionales (if, elif, else)

## Idea clave
Un condicional permite que el programa tome decisiones. Python evalúa la condición del `if`; si es `True` ejecuta su bloque, si no, prueba cada `elif` en orden y, si ninguno se cumple, ejecuta el `else`. Solo se ejecuta **un** bloque.

## Operadores
- Comparación: `==`, `!=`, `<`, `<=`, `>`, `>=`. Ojo: `=` asigna, `==` compara.
- Lógicos: `and`, `or`, `not`. `a and b` es verdadero solo si ambos lo son.
- Pertenencia: `x in lista`.

## El orden importa
En una cadena `if/elif`, pon primero la condición más restrictiva. Si preguntas `if nota >= 7` antes que `if nota >= 9`, una nota de 9.5 entrará en el primer bloque y nunca llegará al segundo.

## Errores frecuentes
- Usar `=` en lugar de `==` dentro del `if` (SyntaxError).
- Olvidar los dos puntos `:` al final de la línea del `if`.
- Indentación inconsistente: todo el bloque debe tener la misma sangría (4 espacios).
- Comparar con límites equivocados: `>` frente a `>=` en los casos frontera (por ejemplo, exactamente 7).
- Escribir `if x == 1 or 2:` en lugar de `if x == 1 or x == 2:` (la segunda parte siempre es verdadera).

## Consejo de prueba
Prueba siempre los valores frontera: justo en el límite, justo por debajo y justo por encima.
