# Bucles (for y while)

## Idea clave
Un bucle repite un bloque de código. `for` recorre los elementos de una secuencia (lista, cadena, `range`). `while` repite mientras una condición sea verdadera.

```python
for x in [3, 5, 8]:
    print(x)

i = 0
while i < 3:
    i += 1
```

## Patrón acumulador
Para sumar o contar, crea la variable **antes** del bucle y actualízala dentro:
```python
total = 0
for x in numeros:
    total += x
```
Error típico: escribir `total = x` (sobrescribe en vez de acumular) o crear `total = 0` dentro del bucle (se reinicia en cada vuelta).

## range
`range(n)` genera 0, 1, ..., n-1. `range(1, n + 1)` genera 1..n. Muchos errores "por uno" (off-by-one) vienen de aquí.

## Búsqueda
Para buscar un elemento, recorre con índices y usa `return` en cuanto lo encuentres; el valor de "no encontrado" (por ejemplo -1) se devuelve **después** del bucle, no dentro de un `else` del `if`.

## Errores frecuentes
- Bucle `while` infinito por no actualizar la variable de control.
- Poner el `return` dentro del bucle cuando debía ir fuera.
- Modificar una lista mientras se recorre.
