# Clases y objetos

## Idea clave
Una clase es un molde que define los **atributos** (datos) y **métodos** (comportamiento) de sus objetos. Cada objeto es una instancia con sus propios valores.

```python
class Punto:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def distancia_origen(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5
```

## __init__ y self
`__init__` se ejecuta al crear el objeto (`p = Punto(3, 4)`) e inicializa sus atributos. `self` es el propio objeto: todo método lo recibe como primer parámetro y los atributos se guardan como `self.nombre`.

## Métodos
Un método es una función definida dentro de la clase. Para modificar el estado del objeto, cambia `self.atributo`. Para validar datos, puedes lanzar excepciones: `raise ValueError("mensaje")`.

## Errores frecuentes
- Olvidar `self` como primer parámetro del método.
- Escribir `saldo = saldo + x` en lugar de `self.saldo = self.saldo + x` (crea una variable local).
- Llamar al método sin paréntesis (`cuenta.saldo_actual` en vez de `cuenta.saldo_actual()`).
- Confundir la clase (`Rectangle`) con una instancia (`Rectangle(2, 3)`).
