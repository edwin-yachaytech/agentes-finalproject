# Funciones

## Idea clave
Una función agrupa código con un nombre, recibe **parámetros** y puede **devolver** un valor con `return`. Definirla (`def`) no la ejecuta; hay que llamarla.

```python
def area_circulo(r):
    return 3.1416 * r ** 2
```

## return frente a print
`print` muestra algo en pantalla pero la función devuelve `None`. `return` entrega el valor a quien llamó la función para que pueda usarlo. Si un test hace `assert f(2) == 4` y tu función usa `print`, el test falla porque `f(2)` vale `None`.

## Parámetros y variables locales
Las variables creadas dentro de una función son locales: no existen fuera. Los parámetros reciben los valores de los argumentos en el orden de la llamada.

## Buenas prácticas
- Una función, una tarea.
- Nombres descriptivos (`celsius_a_fahrenheit`, no `f1`).
- Prueba la función con varios valores, incluidos casos límite (0, negativos, vacío).

## Errores frecuentes
- Olvidar `return` (la función devuelve `None`).
- `return` dentro de un bucle que termina la función antes de tiempo.
- Llamar a la función antes de definirla.
