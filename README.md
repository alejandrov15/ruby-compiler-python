# Compilador de Ruby en Python

Compilador e IDE de escritorio desarrollado en **Python** con interfaz gráfica en **Tkinter**. Implementa las fases clásicas de compilación para un amplio subconjunto de **Ruby**: análisis léxico, sintáctico (con construcción de AST), semántico (tabla de símbolos e inferencia de tipos) y generación de código objeto en **ensamblador x86 de 32 bits (sintaxis Intel / NASM)**.

## Características principales

### Fases del compilador
* **Análisis léxico:** Tokenización basada en expresiones regulares (`tokenizar_ruby`) con seguimiento de línea y columna, detección de cadenas sin cerrar, comentarios multilínea (`=begin` / `=end`) y números/identificadores mal formados.
* **Análisis sintáctico (AST):** Parser descendente recursivo (`ParserRuby`) con recuperación ante errores que soporta:
  * Tipos de datos y literales (`Integer`, `Float`, `String` con interpolación `#{...}`, `Symbol`, `Boolean`, `nil`, `Array`, `Hash`, `Range`).
  * Estructuras de control: `if / elsif / else / unless`, `case / when`, `while / until`, `begin ... end while` (do-while) y `for ... in`.
  * Definición y llamada de métodos (`def`), clases/módulos y bloques/lambdas.
* **Analizadores especializados por estructura:** Validación detallada y mensajes comparativos frente a sintaxis de C/C++ para `case/when`, `for/in` y `while` con `if` anidado (detección de ciclos infinitos, conteo de iteraciones y validación de rangos).
* **Análisis semántico:** `AnalizadorSemanticoRuby` con tabla de símbolos por ámbito, inferencia dinámica de tipos, verificación de compatibilidad de operadores, aridad y retorno en métodos, detección de variables no definidas, índices fuera de rango en arreglos, código inalcanzable y ambigüedades de tipo.
* **Autómata semántico de expresiones:** Módulo independiente (`Lexer` + `Analizador`) para evaluar paso a paso expresiones aritméticas (`+`, `-`, `*`, `/`) con control de división entre cero y promoción de tipos.
* **Generación de código objeto (x86 NASM):** Traducción del AST a ensamblador de 32 bits (`GeneradorEnsamblador`) con:
  * Variables globales en sección `.data` y variables locales/parámetros de métodos en la pila (`cdecl`).
  * Evaluación de expresiones en `EAX` y comparaciones de punto flotante con FPU.
  * Llamadas a rutinas de biblioteca estándar (`_printf`, `_strcmp`, `_strlen`, `_atoi`) y helpers de entorno (`_rb_*`).

### Interfaz gráfica (IDE en Tkinter)
* Editor con **numeración de líneas**, resaltado de palabras reservadas de Ruby e indicadores visuales de líneas con error o advertencia.
* Panel de resultados con pestañas: **Análisis línea por línea**, **Tokens** y **Tabla de símbolos**.
* Panel lateral dedicado al **código ensamblador x86 generado**.
* Doble clic sobre cualquier error en el reporte para saltar directamente a esa línea en el editor.
* Historial **Deshacer / Rehacer**, **Buscar y reemplazar**, recuperación automática mediante archivo temporal (`temporal_estado.txt`) y menús con **ejemplos precargados** (correctos y con errores) para cada estructura.

## Requisitos
* **Python 3.x** (no requiere instalación de paquetes externos).
* Utiliza únicamente módulos de la biblioteca estándar: `os`, `re`, `math`, `textwrap`, `difflib`, `enum` y `tkinter`.

