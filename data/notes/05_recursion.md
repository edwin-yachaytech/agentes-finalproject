# Recursión

## Idea clave
Una función recursiva se llama a sí misma para resolver una versión más pequeña del mismo problema. Necesita dos partes:
1. **Caso base**: la situación más simple, que se resuelve sin llamarse otra vez.
2. **Caso recursivo**: reduce el problema y se llama a sí misma, acercándose al caso base.

```python
def cuenta_atras(n):
    if n == 0:          # caso base
        print("¡Despegue!")
    else:
        print(n)
        cuenta_atras(n - 1)   # problema más pequeño
```

## Cómo pensar
Confía en que la llamada recursiva funciona para el caso más pequeño ("salto de fe") y pregúntate: ¿cómo uso ese resultado para resolver el caso actual?

## Recursión sobre estructuras
Para listas anidadas: recorre los elementos; si un elemento es a su vez una lista (`isinstance(x, list)`), aplica la misma función sobre él y combina el resultado.

## Errores frecuentes
- Falta el caso base o nunca se alcanza: `RecursionError: maximum recursion depth exceeded`.
- No devolver (`return`) el resultado de la llamada recursiva.
- No reducir el problema (llamar con el mismo argumento).
