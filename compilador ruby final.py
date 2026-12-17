import os
import re
import math
import textwrap
import difflib
from enum import Enum
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

tipos_validos = {
    "int": "tipo de dato entero corto",
    "double": "tipo de dato entero largo",
    "str": "tipo de dato cadena de caracteres",
    "bool": "tipo de dato booleano",
}

palabras_reservadas_c = {"main", "if", "else", "while", "for", "return", "void", "printf", "scanf"}

palabras_reservadas_ruby = [
    "__ENCODING__", "__LINE__", "__FILE__",
    "BEGIN", "END",
    "alias", "and", "begin", "break", "case", "class", "def", "defined?",
    "do", "else", "elsif", "end", "ensure", "false", "for", "if", "in",
    "module", "next", "nil", "not", "or", "redo", "rescue", "retry",
    "return", "self", "super", "then", "true", "undef", "unless", "until",
    "when", "while", "yield",
]

ROL_SWITCH = {
    "case": "SWITCH",
    "when": "CASE",
    "then": "THEN",
    "else": "ELSE",
    "break": "BREAK",
    "end": "END",
}

COLOR_RESERVADA = "#254DC4"

def construir_patron_ruby(palabra):
    if palabra.endswith("?"):
        final = r'(?!\w)'
    else:
        final = r'(?![\w?!])'
    return re.compile(r'(?<![\w@$.:])' + re.escape(palabra) + final)

patrones_ruby = {p: construir_patron_ruby(p) for p in palabras_reservadas_ruby}

patron_cadenas_comentarios = re.compile(
    r'^=begin\b.*?^=end\b[^\n]*'
    r'|"(?:\\.|[^"\\])*"'
    r"|'(?:\\.|[^'\\])*'"
    r'|#[^\n]*',
    re.MULTILINE | re.DOTALL
)

patron_identificador = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
patron_funcion = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*\)\s*\{?$')

carpeta_temporales = os.path.dirname(os.path.abspath(__file__))
archivo_temporal = os.path.join(carpeta_temporales, "temporal_estado.txt")

archivo_actual = None
modificado = False
historial_deshacer = [""]
historial_rehacer = []

def actualizar_texto_editor(texto):
    editor.delete("1.0", tk.END)
    editor.insert("1.0", texto)
    resaltar_palabras_reservadas()
    limpiar_marcas()

def encontrar_reservadas(texto):
    excluidos = [(m.start(), m.end()) for m in patron_cadenas_comentarios.finditer(texto)]
    encontradas = {}
    for palabra in palabras_reservadas_ruby:
        posiciones = []
        for m in patrones_ruby[palabra].finditer(texto):
            ini = m.start()
            if not any(a <= ini < b for a, b in excluidos):
                posiciones.append(ini)
        if posiciones:
            encontradas[palabra] = posiciones
    return encontradas

def resaltar_palabras_reservadas(event=None):
    for palabra in palabras_reservadas_ruby:
        editor.tag_remove("rw_" + palabra, "1.0", "end")

    texto = editor.get("1.0", "end-1c")
    for palabra, posiciones in encontrar_reservadas(texto).items():
        etiqueta = "rw_" + palabra
        for pos in posiciones:
            inicio_index = f"1.0+{pos}c"
            fin_index = f"1.0+{pos + len(palabra)}c"
            editor.tag_add(etiqueta, inicio_index, fin_index)

def mostrar_checklist_reservadas():
    texto = editor.get("1.0", "end-1c")
    encontradas = encontrar_reservadas(texto)
    total = len(palabras_reservadas_ruby)

    resultados = [
        "CHECKLIST DE PALABRAS RESERVADAS DE RUBY",
        f"Encontradas: {len(encontradas)} de {total}",
        "",
    ]
    for palabra in palabras_reservadas_ruby:
        if palabra in encontradas:
            posiciones = encontradas[palabra]
            lineas = sorted({texto.count("\n", 0, p) + 1 for p in posiciones})
            resultados.append(
                f"[x] {palabra:<12} {len(posiciones)} vez/veces  "
                f"(linea(s): {', '.join(map(str, lineas))})"
            )

    no_encontradas = [p for p in palabras_reservadas_ruby if p not in encontradas]
    if no_encontradas:
        resultados.append("")
        resultados.extend(textwrap.wrap(
            "[ ] No encontradas: " + ", ".join(no_encontradas), width=110,
            subsequent_indent="    "))

    escribir_salida("\n".join(resultados))

def abrir_archivo():
    global archivo_actual, modificado, historial_deshacer, historial_rehacer
    ruta = filedialog.askopenfilename(
        defaultextension=".txt",
        filetypes=[("Archivos de texto", "*.txt"), ("Archivos Ruby", "*.rb")]
    )
    if ruta:
        with open(ruta, "r", encoding="utf-8") as archivo:
            contenido = archivo.read()

        actualizar_texto_editor(contenido)
        archivo_actual = ruta
        modificado = False
        historial_deshacer = [contenido]
        historial_rehacer.clear()

        if os.path.exists(archivo_temporal):
            os.remove(archivo_temporal)

def guardar_archivo():
    global archivo_actual, modificado

    if not archivo_actual:
        ruta = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Archivos de texto", "*.txt"), ("Archivos Ruby", "*.rb")]
        )
        if not ruta:
            return False
        archivo_actual = ruta

    contenido = editor.get("1.0", "end-1c")
    with open(archivo_actual, "w", encoding="utf-8") as archivo:
        archivo.write(contenido)

    modificado = False

    if os.path.exists(archivo_temporal):
        os.remove(archivo_temporal)

    messagebox.showinfo("Guardado", "Archivo guardado exitosamente.")
    return True

def accion_vacia():
    pass

def guardar_estado(event=None):
    global modificado

    if event and hasattr(event, 'keysym'):
        teclas_ignoradas = ('Control_L', 'Control_R', 'Shift_L', 'Shift_R', 'Alt_L', 'Alt_R', 'Caps_Lock')
        con_control = bool(getattr(event, 'state', 0) & 0x4)
        if event.keysym in teclas_ignoradas or (con_control and event.keysym.lower() in ('z', 'y')):
            return

    contenido_actual = editor.get("1.0", "end-1c")
    estado_anterior = historial_deshacer[-1] if historial_deshacer else ""

    if contenido_actual != estado_anterior:
        historial_deshacer.append(contenido_actual)
        historial_rehacer.clear()

        with open(archivo_temporal, "w", encoding="utf-8") as archivo:
            archivo.write(contenido_actual)

        modificado = True

def deshacer(event=None):
    global modificado
    if len(historial_deshacer) > 1:
        estado_actual = historial_deshacer.pop()
        historial_rehacer.append(estado_actual)

        estado_anterior = historial_deshacer[-1]
        actualizar_texto_editor(estado_anterior)

        with open(archivo_temporal, "w", encoding="utf-8") as archivo:
            archivo.write(estado_anterior)

        modificado = True
    return "break"

def rehacer(event=None):
    global modificado
    if historial_rehacer:
        estado_siguiente = historial_rehacer.pop()
        historial_deshacer.append(estado_siguiente)

        actualizar_texto_editor(estado_siguiente)

        with open(archivo_temporal, "w", encoding="utf-8") as archivo:
            archivo.write(estado_siguiente)

        modificado = True
    return "break"

def limpiar_pantalla():
    editor.delete("1.0", tk.END)
    for area in (salida, salida_asm, salida_tokens, salida_simbolos):
        area.delete("1.0", tk.END)
    limpiar_marcas()
    guardar_estado()

def cerrar_aplicacion(event=None):
    if modificado or os.path.exists(archivo_temporal):
        respuesta = messagebox.askyesnocancel(
            "Cambios sin guardar",
            "Tienes cambios sin guardar en el editor.\n\n¿Deseas guardarlos antes de salir?"
        )
        if respuesta is True:
            if guardar_archivo():
                root.destroy()
        elif respuesta is False:
            if os.path.exists(archivo_temporal):
                os.remove(archivo_temporal)
            root.destroy()
    else:
        root.destroy()

PATRON_TOKENS = re.compile(r'''(?P<ESPACIO>[ \t\r]+)|(?P<COMENTARIO>\#[^\n]*)|
    (?P<CADENA>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|
    (?P<CADENA_ABIERTA>"(?:\\.|[^"\\])*$|'(?:\\.|[^'\\])*$)|
    (?P<LISTA_W>%[wWiI](?:\[[^\]]*\]|\([^)]*\)|\{[^}]*\}))|
    (?P<SIMBOLO>:[A-Za-z_][A-Za-z0-9_]*(?:[!?]|=(?![>=~]))?)|
    (?P<NUMERO>\d[\d_]*(?:\.\d+)?(?![A-Za-z_\d]))|
    (?P<NUM_MALO>\d\w*)|
    (?P<IDENTIFICADOR>(?:@@?|\$)?[A-Za-z_][A-Za-z0-9_]*(?:[!?](?!=))?|\$\d)|
    (?P<OPERADOR>\*\*=|<=>|===|\.\.\.|<<=|>>=|\|\|=|&&=|\*\*|==|!=|<=|>=|=>|=~|!~|&&|\|\||\+=|-=|\*=|/=|%=|
                 <<|>>|\.\.|&\.|::|->|[+*/%=<>!&|^~.:?-])|
    (?P<DELIMITADOR>[()\[\]{};,])|(?P<DESCONOCIDO>.)''', re.VERBOSE)

def tokenizar_ruby(contenido):
    """Analizador lexico: devuelve (tokens, errores). Cada token lleva tipo, valor, linea y columna."""
    tokens, errores = [], []
    en_comentario, linea_comentario = False, 0
    for numero, linea in enumerate(contenido.splitlines(), 1):
        if en_comentario:
            if linea.startswith("=end"):
                en_comentario = False
        elif linea.startswith("=begin"):
            en_comentario, linea_comentario = True, numero
        else:
            previo = None
            for m in PATRON_TOKENS.finditer(linea):
                clase, valor = m.lastgroup, m.group()
                if clase in ("ESPACIO", "COMENTARIO"):
                    continue
                if clase == "DESCONOCIDO":
                    errores.append(f"Linea {numero}, columna {m.start()+1}: caracter no reconocido {valor!r}.")
                    continue
                if clase == "CADENA_ABIERTA":
                    errores.append(
                        f"Linea {numero}, columna {m.start()+1}: cadena sin cerrar: falta la comilla "
                        f"de cierre {valor[0]} .")
                    clase, valor = "CADENA", valor + valor[0]
                elif clase == "NUM_MALO":
                    errores.append(
                        f"Linea {numero}, columna {m.start()+1}: identificador o numero mal formado '{valor}' "
                        f"(un identificador no puede iniciar con digito).")
                    clase = "IDENTIFICADOR"
                elif clase == "IDENTIFICADOR" and valor in palabras_reservadas_ruby:
                    # despues de un punto es el nombre de un metodo (x.class, r.end), no una palabra reservada
                    if previo is None or previo["valor"] not in (".", "&."):
                        clase = "RESERVADA"
                token = {"tipo": clase, "valor": valor, "linea": numero, "columna": m.start()+1}
                if clase == "RESERVADA" and valor in ROL_SWITCH:
                    token["rol"] = ROL_SWITCH[valor]
                tokens.append(token)
                previo = token
        tokens.append({"tipo": "NUEVA_LINEA", "valor": "\\n", "linea": numero, "columna": len(linea)+1})
    if en_comentario:
        errores.append(f"Linea {linea_comentario}, columna 1: comentario '=begin' sin cerrar: falta '=end'.")
    return tokens, errores

def inferir_tipo_ruby(tokens):
    if not tokens:
        return "desconocido"
    v = tokens[0]["valor"]
    if v in ("true", "false"):
        return "bool"
    if tokens[0]["tipo"] == "CADENA":
        return "str"
    if tokens[0]["tipo"] == "NUMERO":
        return "double" if "." in v else "int"
    if v in ("nil",):
        return "nil"
    if v in ("[",):
        return "array"
    if v in ("{",):
        return "hash"
    return "desconocido"

ATOMOS_RESERVADOS = ("true", "false", "nil", "self")
ASIGNACIONES = ("=", "+=", "-=", "*=", "/=", "%=", "**=", "||=", "&&=")
PREVIOS_VALIDOS_CASE = ASIGNACIONES + ("puts", "print", "p", "return", ";")

class ErrorHandler:
    """Acumula errores y advertencias. 'items' guarda cada mensaje con su linea para el reporte por linea."""

    def __init__(self):
        self.sintacticos = []
        self.semanticos = []
        self.advertencias = []
        self.resumen = []
        self.items = []

    def _agregar(self, lista, nivel, linea, estructura, mensaje, texto, clase):
        if texto not in lista:
            lista.append(texto)
            self.items.append({"linea": linea, "nivel": nivel, "estructura": estructura,
                               "mensaje": mensaje, "texto": texto, "clase": clase})

    def sintactico(self, linea, mensaje, estructura="switch", clase=None):
        self._agregar(self.sintacticos, "sintaxis", linea, estructura, mensaje,
                      f"Linea {linea}: [sintaxis {estructura}] {mensaje}", clase)

    def semantico(self, linea, mensaje, estructura="switch", clase=None):
        self._agregar(self.semanticos, "semantica", linea, estructura, mensaje,
                      f"Linea {linea}: [semantica {estructura}] {mensaje}", clase)

    def advertencia(self, linea, mensaje, clase=None):
        self._agregar(self.advertencias, "aviso", linea, "aviso", mensaje, f"Linea {linea}: {mensaje}", clase)

def es_reservada(t, *palabras):
    return t["tipo"] == "RESERVADA" and (not palabras or t["valor"] in palabras)

def es_atomo_when(t):
    if t["tipo"] in ("NUMERO", "CADENA", "SIMBOLO", "IDENTIFICADOR"):
        return True
    return es_reservada(t, *ATOMOS_RESERVADOS)

def tipo_de_literal(t):
    if t["tipo"] == "NUMERO":
        return "double" if "." in t["valor"] else "int"
    if t["tipo"] == "CADENA":
        return "str"
    if t["tipo"] == "SIMBOLO":
        return "symbol"
    if t["valor"] in ("true", "false"):
        return "bool"
    return "desconocido"

def tipos_compatibles(a, b):
    if "desconocido" in (a, b) or "nil" in (a, b):
        return True
    numericos = ("int", "double")
    return a == b or (a in numericos and b in numericos)

class AnalizadorSwitchRuby:

    def __init__(self, tokens, handler):
        self.h = handler
        por_linea = {}
        for t in tokens:
            if t["tipo"] != "NUEVA_LINEA":
                por_linea.setdefault(t["linea"], []).append(t)
        self.lineas = sorted(por_linea.items())
        self.pila = []
        self.tipos = {}

    def _top_case(self):
        return self.pila[-1] if self.pila and self.pila[-1]["tipo"] == "case" else None

    def _case_cercano(self):
        for ctx in reversed(self.pila):
            if ctx["tipo"] == "case":
                return ctx
        return None

    def _en_ciclo(self):
        return any(ctx["tipo"] == "ciclo" for ctx in self.pila)

    @staticmethod
    def _abre_bloque(ts, i):
        if i == 0 or (ts[i]["valor"] in ("if", "unless", "while", "until") and es_condicion_invertida(ts[:i])):
            return True
        return ts[i]["valor"] in ("if", "unless", "begin") and ts[i-1]["valor"] in ASIGNACIONES

    def _cerrar_vacio(self, ctx):
        if ctx["vacio"]:
            linea, clase = ctx["vacio"]
            self.h.advertencia(linea, f"la clausula '{clase}' no tiene instrucciones.")
            ctx["vacio"] = None

    def analizar(self):
        for numero, ts in self.lineas:
            self._linea(numero, ts)
        for ctx in self.pila:
            if ctx["tipo"] == "case":
                self.h.sintactico(
                    ctx["linea"],
                    "falta 'end' para cerrar el 'case' (equivale al simbolo de cierre '}' del switch).")
        return self.h

    def _linea(self, numero, ts):
        primero = ts[0]
        top = self._top_case()

        if top and top["whens"] == 0 and not top["aviso"] and not es_reservada(primero, "when"):
            self.h.sintactico(
                numero,
                f"se esperaba 'when' despues de 'case' (linea {top['linea']}) y se encontro "
                f"'{primero['valor']}'. Todo 'case' necesita al menos un 'when' antes de 'else'/'end'.")
            top["aviso"] = True

        clausula = es_reservada(primero, "when", "end") or (es_reservada(primero, "else") and top is not None)
        if not clausula:
            ctx = self._case_cercano()
            if ctx:
                ctx["vacio"] = None

        if (self._case_cercano() is None and len(ts) >= 3 and ts[0]["tipo"] == "IDENTIFICADOR"
                and ts[1]["valor"] == "="):
            tipo = inferir_tipo_ruby(ts[2:])
            if tipo != "desconocido":
                self.tipos[ts[0]["valor"]] = tipo

        i, n = 0, len(ts)
        while i < n:
            t = ts[i]
            v = t["valor"]
            if es_reservada(t):
                if v == "case":
                    i = self._case(ts, i, numero)
                    continue
                if v == "when":
                    i = self._when(ts, i, numero)
                    continue
                if v == "else":
                    if i == 0 or ts[i-1]["valor"] in (";", "then"):
                        self._else(ts, i, numero)
                elif v == "end":
                    self._end(numero)
                elif v == "break":
                    self._break(ts, i, numero)
                elif v in ("if", "unless", "begin", "class", "module", "def"):
                    if self._abre_bloque(ts, i):
                        self.pila.append({"tipo": "bloque", "linea": numero})
                elif v in ("while", "until", "for"):
                    if self._abre_bloque(ts, i):
                        self.pila.append({"tipo": "ciclo", "linea": numero})
                elif v == "do":
                    if not any(x["valor"] in ("while", "until", "for") for x in ts[:i]):
                        self.pila.append({"tipo": "ciclo", "linea": numero})
            i += 1

    def _case(self, ts, i, numero):
        previos = ts[:i]
        ordenado = not previos or previos[-1]["valor"] in PREVIOS_VALIDOS_CASE
        sugerida = ""
        if not ordenado:
            escrito = " ".join(x["valor"] for x in previos)
            sugerida = "".join(x["valor"] for x in previos).strip("()")
            self.h.semantico(
                numero,
                f"orden incorrecto: 'case' debe ir ANTES de la variable; se escribio '{escrito} case'. "
                f"Forma correcta: case {sugerida}")

        j, expr = i + 1, []
        while j < len(ts) and not (es_reservada(ts[j], "when") or ts[j]["valor"] == ";"):
            expr.append(ts[j])
            j += 1

        if ordenado:
            if not expr:
                self.h.sintactico(
                    numero,
                    "falta la variable a evaluar despues de 'case' (equivale al '( variable )' del switch). "
                    "Forma correcta: case <variable>")
            elif es_reservada(expr[0]) and expr[0]["valor"] not in ATOMOS_RESERVADOS:
                self.h.sintactico(
                    numero,
                    f"despues de 'case' se esperaba una variable y se encontro la palabra reservada '{expr[0]['valor']}'.")

        texto = sugerida if not ordenado else " ".join(x["valor"] for x in expr)
        self.pila.append({
            "tipo": "case", "linea": numero, "var": texto or "?",
            "tipo_var": self.tipos.get(texto), "whens": 0, "else": False,
            "valores": {}, "vacio": None, "aviso": False,
        })
        return j

    def _when(self, ts, i, numero):
        ctx = self._top_case()
        previos = ts[:i]
        hay_case_en_linea = any(es_reservada(x, "case") for x in previos)
        if previos and not hay_case_en_linea and previos[-1]["valor"] != ";":
            escrito = " ".join(x["valor"] for x in previos)
            extra = " ('break' va dentro del cuerpo de la clausula, nunca antes de 'when')" \
                if any(es_reservada(x, "break") for x in previos) else ""
            self.h.semantico(
                numero,
                f"orden incorrecto: 'when' debe iniciar la clausula; se encontro '{escrito}' antes de 'when'.{extra}")

        if ctx is None:
            self.h.semantico(numero, "'when' fuera de un 'case': no hay una estructura switch abierta.")
        else:
            if ctx["else"]:
                self.h.semantico(
                    numero,
                    "'when' despues de 'else': el 'else' (default) debe ser la ultima clausula del case.")
            self._cerrar_vacio(ctx)

        n = len(ts)
        j = i + 1
        valores = []
        ok = True
        while True:
            signo = ""
            if j < n and ts[j]["valor"] == "-":
                signo = "-"
                j += 1
            if j >= n or ts[j]["valor"] == ";":
                self.h.sintactico(numero, "falta el valor despues de 'when' (o hay una coma sin valor a continuacion).")
                ok = False
                break
            t = ts[j]
            if es_reservada(t, "then"):
                if not valores:
                    self.h.semantico(
                        numero,
                        "orden incorrecto: 'then' aparece antes del valor del 'when'. "
                        "Forma correcta: when <valor> then <instruccion>")
                else:
                    self.h.sintactico(numero, "falta un valor despues de la coma en el 'when'.")
                ok = False
                break
            if es_reservada(t) and t["valor"] not in ATOMOS_RESERVADOS:
                self.h.semantico(
                    numero,
                    f"orden incorrecto: despues de 'when' se esperaba un valor y se encontro la palabra reservada '{t['valor']}'.")
                ok = False
                break
            if not es_atomo_when(t):
                self.h.sintactico(numero, f"valor no valido '{t['valor']}' en 'when'.")
                ok = False
                break
            texto, tipo = signo + t["valor"], tipo_de_literal(t)
            j += 1
            if j < n and ts[j]["valor"] in ("..", "..."):
                texto += ts[j]["valor"]
                j += 1
                if j < n and ts[j]["valor"] == "-":
                    texto += "-"
                    j += 1
                if j < n and es_atomo_when(ts[j]):
                    texto += ts[j]["valor"]
                    j += 1
                else:
                    self.h.sintactico(numero, "rango incompleto en 'when': falta el valor final.")
                    ok = False
                    break
            valores.append((texto, tipo))
            if j >= n:
                break
            sig = ts[j]
            if sig["valor"] == ",":
                j += 1
                if j >= n:
                    self.h.sintactico(numero, "coma al final del 'when': falta el valor siguiente.")
                    ok = False
                    break
                continue
            if sig["valor"] == ";" or es_reservada(sig, "then"):
                break
            self.h.sintactico(
                numero,
                f"falta 'then' (o un salto de linea) despues del valor '{texto}' del 'when' "
                f"(equivale a los ':' del case). Forma correcta: when {texto} then <instruccion>")
            ok = False
            break

        if ctx is not None:
            ctx["whens"] += 1
            for texto, tipo in valores:
                if texto in ctx["valores"]:
                    self.h.advertencia(
                        numero,
                        f"valor duplicado '{texto}' en 'when' (ya aparece en la linea {ctx['valores'][texto]}).")
                else:
                    ctx["valores"][texto] = numero
                tv = ctx["tipo_var"]
                if tv and not tipos_compatibles(tv, tipo):
                    self.h.advertencia(
                        numero,
                        f"tipos incompatibles: '{ctx['var']}' es {tv} pero el 'when' compara con {tipo} ('{texto}').")
            if ok:
                cuerpo = [x for x in ts[j+1:] if x["valor"] != ";"] if j < n else []
                ctx["vacio"] = None if cuerpo else (numero, "when")
            else:
                ctx["vacio"] = None
        return j if (ok and j < n) else n

    def _else(self, ts, i, numero):
        ctx = self._top_case()
        if ctx is None:
            return
        self._cerrar_vacio(ctx)
        if ctx["else"]:
            self.h.semantico(numero, "hay mas de un 'else' en el mismo 'case': solo puede existir un default.")
        ctx["else"] = True
        cuerpo = [x for x in ts[i+1:] if x["valor"] != ";"]
        ctx["vacio"] = None if cuerpo else (numero, "else")

    def _end(self, numero):
        if not self.pila:
            return
        ctx = self.pila.pop()
        if ctx["tipo"] != "case":
            return
        if ctx["whens"] == 0 and not ctx["aviso"]:
            self.h.sintactico(numero, "el 'case' no tiene ninguna clausula 'when'.")
        self._cerrar_vacio(ctx)
        if ctx["whens"] and not ctx["else"]:
            self.h.advertencia(
                ctx["linea"],
                "el 'case' no tiene 'else' (equivale a 'default'): los valores no cubiertos no hacen nada.")
        valores = ", ".join(ctx["valores"]) or "-"
        self.h.resumen.append(
            f"case '{ctx['var']}' (linea {ctx['linea']}): {ctx['whens']} clausula(s) when, "
            f"else: {'si' if ctx['else'] else 'no'}, valores: {valores}")

    def _break(self, ts, i, numero):
        if any(es_reservada(x, "when") for x in ts[i+1:]):
            return
        if self._en_ciclo():
            return
        if self._case_cercano():
            self.h.semantico(
                numero,
                "'break' fuera de un ciclo dentro del case: en Ruby cada 'when' termina solo "
                "(no hay fall-through), por lo que 'break' no se usa en un switch.")

def analizar_switch_ruby(tokens):
    handler = ErrorHandler()
    AnalizadorSwitchRuby(tokens, handler).analizar()
    return handler


TIPOS_DECLARACION = set(tipos_validos) | {"float", "string", "char", "long", "short", "var", "let", "boolean"}
OPS_RANGO = ("..", "...")
METODOS_ENTEROS = ("length", "size", "count")
NOMBRES_TIPO = {"int": "Integer", "double": "Float", "str": "String",
                "bool": "booleano", "symbol": "Symbol", "nil": "nil"}

def _texto_tokens(tokens):
    txt, previo = "", None
    palabras = ("IDENTIFICADOR", "NUMERO", "RESERVADA", "CADENA", "SIMBOLO")
    for t in tokens:
        if previo is not None and t["tipo"] in palabras and previo["tipo"] in palabras:
            txt += " "
        txt += t["valor"]
        previo = t
    return txt

def _cierre_delimitador(tokens, inicio):
    cierre = {"(": ")", "[": "]", "{": "}"}
    abre = tokens[inicio]["valor"]
    cierra = cierre.get(abre)
    prof = 0
    for idx in range(inicio, len(tokens)):
        v = tokens[idx]["valor"]
        if v == abre:
            prof += 1
        elif v == cierra:
            prof -= 1
            if prof == 0:
                return idx
    return -1

class AnalizadorForRuby:

    def __init__(self, tokens, handler):
        self.h = handler
        por_linea = {}
        for t in tokens:
            if t["tipo"] != "NUEVA_LINEA":
                por_linea.setdefault(t["linea"], []).append(t)
        self.lineas = sorted(por_linea.items())
        self.pila = []
        self.tipos = {}

    def _sint(self, linea, mensaje):
        self.h.sintactico(linea, mensaje, "for")

    def _sem(self, linea, mensaje):
        self.h.semantico(linea, mensaje, "for")

    @staticmethod
    def _abre_bloque(ts, i):
        if i == 0 or (ts[i]["valor"] in ("if", "unless", "while", "until") and es_condicion_invertida(ts[:i])):
            return True
        return ts[i]["valor"] in ("if", "unless", "begin") and ts[i-1]["valor"] in ASIGNACIONES

    @staticmethod
    def _es_incremento(ts, i):
        if i + 2 >= len(ts) or ts[i]["tipo"] != "IDENTIFICADOR":
            return False
        a, b = ts[i+1], ts[i+2]
        if a["valor"] != b["valor"] or a["valor"] not in ("+", "-"):
            return False
        if b["columna"] != a["columna"] + 1 or a["linea"] != b["linea"]:
            return False
        return i + 3 >= len(ts) or ts[i+3]["valor"] in (")", ";", "}")

    def analizar(self):
        for numero, ts in self.lineas:
            self._linea(numero, ts)
        for ctx in self.pila:
            if ctx["tipo"] != "for":
                continue
            if ctx["llave"]:
                self._sint(ctx["linea"], "falta '}' para cerrar el 'for' (en Ruby se cierra con 'end').")
            else:
                self._sint(
                    ctx["linea"],
                    "falta 'end' para cerrar el 'for' (equivale al simbolo de cierre '}' del for de C).")
        return self.h

    def _linea(self, numero, ts):
        primero = ts[0]

        if primero["tipo"] == "IDENTIFICADOR" and len(ts) > 1 and ts[1]["valor"] in ASIGNACIONES:
            for ctx in self.pila:
                if ctx["tipo"] == "for" and primero["valor"] in ctx["vars"]:
                    self.h.advertencia(
                        numero,
                        f"se asigna a la variable del ciclo '{primero['valor']}' dentro del 'for' "
                        f"(linea {ctx['linea']}): en Ruby no altera las iteraciones.")
            if ts[1]["valor"] == "=" and len(ts) >= 3:
                tipo = inferir_tipo_ruby(ts[2:])
                if tipo != "desconocido":
                    self.tipos[primero["valor"]] = tipo

        if not es_reservada(primero, "end") and primero["valor"] != "}":
            for ctx in self.pila:
                if ctx["tipo"] == "for":
                    ctx["cuerpo"] = True

        i, n = 0, len(ts)
        while i < n:
            t = ts[i]
            v = t["valor"]
            if es_reservada(t):
                if v == "for":
                    i = self._for(ts, i, numero)
                    continue
                if v == "end":
                    self._end()
                elif v in ("if", "unless", "begin", "class", "module", "def", "while", "until"):
                    if self._abre_bloque(ts, i):
                        self.pila.append({"tipo": "bloque", "linea": numero})
                elif v == "case":
                    self.pila.append({"tipo": "bloque", "linea": numero})
                elif v == "do":
                    if not any(x["valor"] in ("while", "until", "for") for x in ts[:i]):
                        self.pila.append({"tipo": "bloque", "linea": numero})
            elif v == "}" and self.pila and self.pila[-1].get("llave"):
                self._cerrar(self.pila.pop())
            elif self._es_incremento(ts, i) and not any(es_reservada(x, "for") for x in ts[i:]):
                op = ts[i+1]["valor"] * 2
                var = ts[i]["valor"]
                self._sint(
                    numero,
                    f"Ruby no tiene el operador '{op}' (condicion3 del for de C: '{var}{op}'). "
                    f"Use '{var} {op[0]}= 1'.")
                i += 3
                continue
            i += 1

    def _end(self):
        if self.pila:
            self._cerrar(self.pila.pop())

    def _cerrar(self, ctx):
        if ctx["tipo"] != "for":
            return
        if not ctx["cuerpo"]:
            self.h.advertencia(ctx["linea"], "el 'for' no tiene instrucciones en su cuerpo.")
        variables = ", ".join(ctx["vars"]) or "?"
        self.h.resumen.append(
            f"for '{variables}' (linea {ctx['linea']}): {ctx['desc'] or 'cabecera no reconocida'}")

    def _for(self, ts, i, numero):
        n = len(ts)
        previos = ts[:i]
        ctx = {"tipo": "for", "linea": numero, "vars": [], "cuerpo": False,
               "desc": "", "llave": False}

        ordenado = not previos or previos[-1]["valor"] in ASIGNACIONES + ("return", ";", "do", "then", "else")
        if not ordenado:
            self._for_desordenado(previos, ts[i+1:], numero, ctx)
            self.pila.append(ctx)
            return n

        j, prof = i + 1, 0
        while j < n:
            tv = ts[j]["valor"]
            if tv in ("(", "["):
                prof += 1
            elif tv in (")", "]"):
                prof -= 1
            elif prof <= 0 and (tv == ";" or es_reservada(ts[j], "do")):
                break
            j += 1
        h = ts[i+1:j]
        con_do = j < n and es_reservada(ts[j], "do")
        resto = ts[j+1:] if j < n else []
        ctx["cuerpo"] = any(x["valor"] not in ("end", ";") for x in resto)

        sobrante, cabecera = self._cabecera(h, resto, numero, ctx)
        if sobrante:
            if sobrante[0]["valor"] == "{":
                ctx["llave"] = True
                self._sint(
                    numero,
                    "en Ruby el 'for' no abre el bloque con '{' (simbolo de apertura del for de C): "
                    "se usa 'do' (o un salto de linea) y se cierra con 'end'.")
                if any(x["valor"] != "{" for x in sobrante):
                    ctx["cuerpo"] = True
            else:
                ctx["cuerpo"] = True
                self._sint(
                    numero,
                    f"falta 'do' (o un salto de linea) despues del rango: se encontro '{sobrante[0]['valor']}' "
                    f"en la misma linea (equivale al simbolo de apertura '{{' del for). "
                    f"Forma correcta: for {cabecera} do {_texto_tokens(sobrante)}")

        for externo in self.pila:
            if externo["tipo"] == "for" and set(externo["vars"]) & set(ctx["vars"]):
                comunes = ", ".join(sorted(set(externo["vars"]) & set(ctx["vars"])))
                self.h.advertencia(
                    numero,
                    f"la variable '{comunes}' ya es variable del 'for' de la linea {externo['linea']}: "
                    f"el ciclo interno la sobrescribe.")
        self.pila.append(ctx)
        return j + 1 if con_do else j

    def _for_desordenado(self, previos, despues, numero, ctx):
        interior = previos
        if interior and interior[0]["valor"] == "(":
            m = _cierre_delimitador(interior, 0)
            if m == len(interior) - 1:
                interior = interior[1:m]
        escrito = _texto_tokens(previos)
        if any(x["valor"] == ";" for x in interior):
            info = self._analizar_c(interior)
            sugerida = info["sugerida"] if info else "for <variable> in <inicio>...<fin> do"
            variable = info["var"] if info else None
        else:
            sugerida = f"for {_texto_tokens(interior)} do"
            variable = next((x["valor"] for x in interior
                             if x["tipo"] == "IDENTIFICADOR" and x["valor"] not in TIPOS_DECLARACION), None)
        ctx["vars"] = [variable] if variable else []
        ctx["desc"] = "cabecera escrita antes de 'for'"
        if despues and despues[0]["valor"] == "{":
            ctx["llave"] = True
        self._sem(
            numero,
            f"orden incorrecto: 'for' debe ir ANTES de la variable y el rango; se escribio "
            f"'{escrito} for'. Forma correcta: {sugerida}")

    def _cabecera(self, h, resto, numero, ctx):
        n = len(h)
        if n == 0:
            self._sint(
                numero,
                "falta la cabecera del 'for' (variable, 'in' y rango). "
                "Forma correcta: for x in 0...5 do")
            return [], ""

        if h[0]["valor"] == "(":
            m = _cierre_delimitador(h, 0)
            interior = h[1:m] if m != -1 else h[1:]
            cola = h[m+1:] if m != -1 else []
            if any(x["valor"] == ";" for x in interior):
                self._for_estilo_c(interior, cola, numero, ctx)
                return [], ""
            if m == n - 1 and any(es_reservada(x, "in") for x in interior):
                self._sint(
                    numero,
                    "en Ruby la cabecera del 'for' no se encierra entre parentesis: for x in 0...5 do "
                    "(los parentesis solo sirven para agrupar el rango).")
                h = interior
                n = len(h)

        p = next((idx for idx, x in enumerate(h) if es_reservada(x, "in")), -1)
        if 0 < p < n - 1:
            antes, despues = h[:p], h[p+1:]
            antes_es_rango = any(x["valor"] in OPS_RANGO or x["tipo"] in ("NUMERO", "CADENA") for x in antes)
            if antes_es_rango and len(despues) == 1 and despues[0]["tipo"] == "IDENTIFICADOR":
                ctx["vars"] = [despues[0]["valor"]]
                ctx["desc"] = f"rango {_texto_tokens(antes)} (variable e iterable intercambiados)"
                self._sem(
                    numero,
                    f"orden incorrecto: variable y rango estan intercambiados ('for {_texto_tokens(antes)} in "
                    f"{despues[0]['valor']}'). Forma correcta: for {despues[0]['valor']} in "
                    f"{_texto_tokens(antes)} do")
                return [], ""

        k, variables = 0, []
        if es_reservada(h[0], "in"):
            self._sint(
                numero,
                "falta la variable del ciclo antes de 'in' (equivale a la condicion1: <tipo dato><variable>=<valor>). "
                "Forma correcta: for x in <rango> do")
        else:
            while k < n and h[k]["tipo"] == "IDENTIFICADOR":
                nombre = h[k]["valor"]
                k += 1
                if k < n and h[k]["tipo"] == "IDENTIFICADOR":
                    if nombre in TIPOS_DECLARACION:
                        self._sem(
                            numero,
                            f"tipo de dato no permitido: '{nombre} {h[k]['valor']}'. Ruby no declara tipos en el 'for' "
                            f"(condicion1 del for de C); el tipo se infiere del rango. "
                            f"Forma correcta: for {h[k]['valor']} in <rango> do")
                        nombre = h[k]["valor"]
                        k += 1
                    else:
                        variables.append(nombre)
                        ctx["vars"] = variables
                        self._sint(
                            numero,
                            f"se esperaba 'in' (o ',') despues de la variable '{nombre}' y se encontro '{h[k]['valor']}'.")
                        return [], ""
                variables.append(nombre)
                if k < n and h[k]["valor"] == ",":
                    k += 1
                    continue
                break
            if not variables:
                t0 = h[0]
                clase = "palabra reservada" if t0["tipo"] == "RESERVADA" else "valor"
                self._sint(
                    numero,
                    f"se esperaba una variable del ciclo despues de 'for' y se encontro el {clase} '{t0['valor']}' "
                    f"(la variable debe ser un identificador: no puede iniciar con numero ni ser palabra reservada).")
                return [], ""
        ctx["vars"] = variables
        ultima = variables[-1] if variables else "x"

        if k >= n:
            if resto and es_reservada(resto[0], "in"):
                self._sem(
                    numero,
                    f"orden incorrecto: 'do' aparece antes de 'in' y del rango. El 'do' (simbolo de apertura) va al "
                    f"final de la cabecera. Forma correcta: for {ultima} {_texto_tokens(resto)} do")
            else:
                self._sint(
                    numero,
                    f"falta 'in' y el rango despues de la variable '{ultima}' (equivalen a las condiciones 2 y 3 "
                    f"del for de C). Forma correcta: for {ultima} in 0...5 do")
            return [], ""
        if h[k]["valor"] == "=":
            self._sint(
                numero,
                f"falta 'in': en Ruby la variable se enlaza al rango con 'in', no con '=' (esa es la condicion1 "
                f"del for de C). Forma correcta: for {ultima} in {_texto_tokens(h[k+1:])}...<fin> do")
            return [], ""
        if not es_reservada(h[k], "in"):
            self._sint(
                numero,
                f"se esperaba 'in' despues de la variable '{ultima}' y se encontro '{h[k]['valor']}'. "
                f"Forma correcta: for {ultima} in {_texto_tokens(h[k:])} do")
            return [], ""
        k += 1

        iterable = h[k:]
        consumido = self._iterable(iterable, numero, ctx)
        sobrante = iterable[consumido:]
        cabecera = _texto_tokens(h[:k + consumido])
        return sobrante, cabecera

    @staticmethod
    def _es_avance_c(p):
        if len(p) == 3 and p[0]["tipo"] == "IDENTIFICADOR" and p[1]["valor"] == p[2]["valor"] \
                and p[1]["valor"] in ("+", "-"):
            return True
        return len(p) >= 3 and p[0]["tipo"] == "IDENTIFICADOR" and p[1]["valor"] in ("+=", "-=")

    @staticmethod
    def _es_init_c(p):
        return any(x["valor"] == "=" for x in p)

    def _analizar_c(self, interior):
        partes = [[]]
        for x in interior:
            if x["valor"] == ";":
                partes.append([])
            else:
                partes[-1].append(x)
        if len(partes) != 3:
            return None
        invertido = self._es_avance_c(partes[0]) and self._es_init_c(partes[2])
        if invertido:
            partes = partes[::-1]
        init, cond, avance = partes

        tipo = None
        if init and init[0]["valor"] in TIPOS_DECLARACION:
            tipo, init = init[0]["valor"], init[1:]
        var = init[0]["valor"] if init and init[0]["tipo"] == "IDENTIFICADOR" else None
        inicio = init[2:] if len(init) >= 3 and init[1]["valor"] == "=" else []
        op = cond[1]["valor"] if len(cond) >= 3 and var and cond[0]["valor"] == var else None
        fin = cond[2:] if op else []

        signo, paso = None, ""
        if len(avance) == 3 and avance[1]["valor"] == avance[2]["valor"] and avance[1]["valor"] in ("+", "-"):
            signo = avance[1]["valor"]
        elif len(avance) >= 3 and avance[1]["valor"] in ("+=", "-="):
            signo = avance[1]["valor"][0]
            paso = _texto_tokens(avance[2:])

        ini_t, fin_t = _texto_tokens(inicio), _texto_tokens(fin)
        sugerida = None
        if var and ini_t and fin_t and signo == "+" and op in ("<", "<="):
            rango = f"{ini_t}{'...' if op == '<' else '..'}{fin_t}"
            if paso and paso != "1":
                rango = f"({rango}).step({paso})"
            sugerida = f"for {var} in {rango} do"
        elif var and ini_t and fin_t and signo == "-" and op in (">", ">="):
            cota = fin_t if op == ">=" else (str(int(fin_t) + 1) if fin_t.lstrip("-").isdigit() else None)
            if cota is not None:
                if paso and paso != "1":
                    sugerida = f"for {var} in {ini_t}.step({cota}, -{paso}) do"
                else:
                    sugerida = f"for {var} in {ini_t}.downto({cota}) do"
        if sugerida is None:
            sugerida = "for <variable> in <inicio>...<fin> do"
        return {"var": var, "tipo": tipo, "sugerida": sugerida, "invertido": invertido,
                "inicio": ini_t, "fin": fin_t}

    def _for_estilo_c(self, interior, cola, numero, ctx):
        texto = _texto_tokens(interior)
        if cola and cola[0]["valor"] == "{":
            ctx["llave"] = True
        info = self._analizar_c(interior)
        if info is None:
            self._sint(
                numero,
                f"el 'for' de C necesita 3 condiciones separadas por ';' ('{texto}') y no existe en Ruby. "
                f"Forma correcta: for <variable> in <inicio>...<fin> do")
            return
        ctx["vars"] = [info["var"]] if info["var"] else []
        ctx["desc"] = f"for estilo C traducido a: {info['sugerida']}"
        if info["invertido"]:
            self._sem(
                numero,
                f"orden incorrecto: las condiciones estan invertidas ('{texto}'). El orden es condicion1 "
                f"(variable e inicio); condicion2 (limite); condicion3 (avance). En Ruby: {info['sugerida']}")
            return
        mensaje = (
            f"sintaxis de C no valida en Ruby: 'for ({texto})'. Ruby usa una sola clausula 'for <variable> in "
            f"<rango>': condicion1 = variable, condicion2 = limite del rango, condicion3 = avance implicito "
            f"(no existe '++'). Forma correcta: {info['sugerida']}")
        if info["tipo"]:
            mensaje += f" ('{info['tipo']}' no se declara en Ruby)"
        if ctx["llave"]:
            mensaje += ". Ademas '{' se reemplaza por 'do' y '}' por 'end'"
        self._sint(numero, mensaje + ".")

    def _iterable(self, it, numero, ctx):
        n = len(it)
        if n == 0:
            self._sint(
                numero,
                "falta el rango o la coleccion despues de 'in' (equivale a la condicion2: "
                "<variable><operador><constante>). Forma correcta: for x in 0...5 do")
            return 0

        if it[0]["valor"] == "[":
            m = _cierre_delimitador(it, 0)
            if m == -1:
                self._sint(numero, "falta ']' para cerrar la lista del 'for'.")
                return n
            interior, prof, elementos = it[1:m], 0, 0
            if interior:
                elementos = 1
                for x in interior:
                    if x["valor"] in ("(", "[", "{"):
                        prof += 1
                    elif x["valor"] in (")", "]", "}"):
                        prof -= 1
                    elif x["valor"] == "," and prof == 0:
                        elementos += 1
            ctx["desc"] = f"lista de {elementos} elemento(s), {elementos} iteracion(es)"
            if elementos == 0:
                self.h.advertencia(numero, "la lista del 'for' esta vacia: el cuerpo nunca se ejecuta.")
            return m + 1

        paren = it[0]["valor"] == "("
        k = 1 if paren else 0
        ini = self._valor(it, k)
        if ini is None:
            encontrado = it[k]["valor"] if k < n else ""
            self._sint(
                numero,
                f"se esperaba un rango o una coleccion despues de 'in' y se encontro '{encontrado}' "
                f"(condicion2: <variable><operador><constante>). Forma correcta: for x in 0...5 do")
            return n
        k = ini["k"]

        if k >= n or it[k]["valor"] not in OPS_RANGO:
            if paren:
                self._sint(numero, "falta el operador de rango '..' o '...' dentro del parentesis.")
                return n
            self._coleccion(ini, numero, ctx)
            return k

        op = it[k]["valor"]
        k += 1
        fin = self._valor(it, k)
        if fin is None:
            self._sint(
                numero,
                f"rango incompleto: falta el limite final despues de '{op}' (condicion2: "
                f"<variable><operador><constante>). Forma correcta: for x in {ini['texto']}{op}5 do")
            return n
        k = fin["k"]

        metodos = []
        if paren:
            if k < n and it[k]["valor"] == ")":
                k += 1
            else:
                self._sint(numero, "falta ')' para cerrar el rango.")
                return n
            metodos, k = self._metodos(it, k)
        elif any(nombre == "step" for nombre, _ in fin["metodos"]):
            self._sem(
                numero,
                f"'.step' se aplica solo al limite final ('{fin['texto']}') y no al rango completo. Encierre el rango "
                f"entre parentesis: for x in ({ini['texto']}{op}{fin['texto'].split('.step')[0]}).step(n) do")
            return n

        paso = None
        for nombre, args in metodos:
            if nombre == "step":
                if not args:
                    self._sint(numero, "falta el argumento de '.step' (condicion3): .step(n)")
                else:
                    paso = self._valor(args, 0)
                    if paso is None:
                        self._sint(numero, f"argumento no valido en '.step({_texto_tokens(args)})': se esperaba un numero.")
        self._semantica_rango(ini, op, fin, paso, numero, ctx)
        return k

    def _valor(self, it, k):
        n = len(it)
        inicio = k
        negativo = False
        if k < n and it[k]["valor"] == "-":
            negativo = True
            k += 1
        if k >= n:
            return None
        t = it[k]
        if t["valor"] == "(":
            m = _cierre_delimitador(it, k)
            if m == -1 or m == k + 1:
                return None
            k = m + 1
            metodos, k = self._metodos(it, k)
            return {"texto": _texto_tokens(it[inicio:k]), "tipo": "desconocido", "num": None, "k": k,
                    "metodos": metodos}
        if not (t["tipo"] in ("NUMERO", "CADENA", "SIMBOLO", "IDENTIFICADOR") or es_reservada(t, *ATOMOS_RESERVADOS)):
            return None
        tipo = tipo_de_literal(t)
        if t["tipo"] == "IDENTIFICADOR":
            tipo = self.tipos.get(t["valor"], "desconocido")
        elif t["valor"] == "nil":
            tipo = "nil"
        num = None
        if t["tipo"] == "NUMERO":
            num = float(t["valor"])
            if negativo:
                num = -num
        k += 1
        metodos, k = self._metodos(it, k)
        if metodos:
            num = None
            tipo = "int" if metodos[-1][0] in METODOS_ENTEROS else "desconocido"
        return {"texto": _texto_tokens(it[inicio:k]), "tipo": tipo, "num": num, "k": k, "metodos": metodos}

    @staticmethod
    def _metodos(it, k):
        n, metodos = len(it), []
        while k + 1 < n and it[k]["valor"] == "." and it[k+1]["tipo"] == "IDENTIFICADOR":
            nombre = it[k+1]["valor"]
            k += 2
            args = []
            if k < n and it[k]["valor"] == "(":
                m = _cierre_delimitador(it, k)
                if m == -1:
                    args, k = it[k+1:], n
                else:
                    args, k = it[k+1:m], m + 1
            metodos.append((nombre, args))
        return metodos, k

    def _coleccion(self, ini, numero, ctx):
        texto, tipo = ini["texto"], ini["tipo"]
        if ini["metodos"]:
            ctx["desc"] = f"coleccion '{texto}'"
            return
        if tipo in NOMBRES_TIPO:
            sugerencia = ""
            if tipo == "int":
                sugerencia = f" Para repetir {texto} veces use un rango: for x in 0...{texto} do"
            self._sem(
                numero,
                f"'{texto}' ({tipo}) no es iterable: {NOMBRES_TIPO[tipo]} no tiene 'each'.{sugerencia}")
            return
        ctx["desc"] = f"coleccion '{texto}'"

    def _semantica_rango(self, ini, op, fin, paso, numero, ctx):
        texto = f"{ini['texto']}{op}{fin['texto']}"
        ctx["desc"] = f"rango {texto}"
        ti, tf = ini["tipo"], fin["tipo"]
        error = False

        for v in (ini, fin):
            if v["tipo"] in ("bool", "nil"):
                self._sem(numero, f"'{v['texto']}' ({v['tipo']}) no puede formar parte de un rango.")
                error = True
        if not error:
            if ti == "double":
                self._sem(
                    numero,
                    f"no se puede iterar desde un Float ('{ini['texto']}'): Ruby lanza TypeError "
                    f"(can't iterate from Float). Use un entero como inicio.")
                error = True
            elif not tipos_compatibles(ti, tf):
                self._sem(
                    numero,
                    f"rango invalido: el inicio '{ini['texto']}' es {ti} y el limite final '{fin['texto']}' "
                    f"es {tf} (Ruby: ArgumentError, bad value for range).")
                error = True

        paso_n = 1
        if paso is not None:
            ctx["desc"] += f" con step {paso['texto']}"
            if paso["tipo"] in ("str", "bool", "nil", "symbol"):
                self._sem(numero, f"'.step({paso['texto']})' requiere un numero ({paso['tipo']} no es valido).")
                paso_n = None
            elif paso["num"] is None:
                paso_n = None
            elif paso["num"] == 0:
                self._sem(numero, "'.step(0)' no es valido: el paso no puede ser 0 (Ruby: ArgumentError, step can't be 0).")
                paso_n = None
            else:
                paso_n = paso["num"]

        a, b = ini["num"], fin["num"]
        if error or a is None or b is None or paso_n is None:
            return
        if paso_n < 0:
            self.h.advertencia(
                numero,
                f"step negativo ({paso['texto']}) en un rango ascendente: no se genera ninguna iteracion.")
            cantidad = 0
        else:
            ultimo = math.floor(b) if (op == ".." or b != math.floor(b)) else b - 1
            cantidad = math.floor((ultimo - a) / paso_n) + 1 if ultimo >= a else 0
            if cantidad == 0:
                self.h.advertencia(
                    numero,
                    f"el rango {texto} no genera ningun valor (el inicio es mayor que el limite final): "
                    f"el cuerpo del 'for' nunca se ejecuta.")
        ctx["desc"] += f", {cantidad} iteracion(es)"

def analizar_for_ruby(tokens):
    handler = ErrorHandler()
    AnalizadorForRuby(tokens, handler).analizar()
    return handler

COMPARADORES = ("==", "!=", "<", ">", "<=", ">=", "===", "<=>")
LOGICOS = ("&&", "||", "and", "or")
OPS_ARITMETICOS = ("+", "-", "*", "/", "%", "**")
COMANDOS_SALIDA = ("puts", "print", "p")
COMANDOS_C = {"cout": "puts", "cin": "gets", "scanf": "gets"}
PALABRAS_MAL_ESCRITAS = ("while", "if", "elsif", "else", "end", "do", "then", "unless", "until")
METODOS_MUTADORES = ("pop", "shift", "push", "unshift", "delete", "delete_at", "clear",
                     "concat", "insert", "slice!", "replace")
INVERTIR_OP = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "==": "==", "!=": "!="}
NOMBRES_TIPO_WHILE = dict(NOMBRES_TIPO, array="Array", hash="Hash")
OPERACIONES = {
    "<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
}

def palabra_clave(t):
    if t is None:
        return None
    if t["tipo"] == "RESERVADA":
        return t["valor"]
    if t["tipo"] == "IDENTIFICADOR" and t["valor"].lower() in PALABRAS_MAL_ESCRITAS:
        return t["valor"].lower()
    return None

def segmento_actual(previos):
    corte = -1
    for idx, x in enumerate(previos):
        if x["valor"] == ";" or palabra_clave(x) in ("then", "do", "else"):
            corte = idx
    return previos[corte + 1:]

def es_condicion_invertida(previos):
    seg = segmento_actual(previos)
    if not seg:
        return False
    if seg[0]["valor"] == "(" and _cierre_delimitador(seg, 0) == len(seg) - 1:
        return not any(x["valor"] in ASIGNACIONES or x["valor"] in COMANDOS_SALIDA for x in seg[1:-1])
    if any(x["valor"] in ASIGNACIONES or (x["tipo"] == "RESERVADA" and x["valor"] not in ATOMOS_RESERVADOS)
           for x in seg):
        return False
    if seg[0]["tipo"] == "IDENTIFICADOR" and seg[0]["valor"] in COMANDOS_SALIDA:
        return False
    return any(x["valor"] in COMPARADORES for x in seg)

def _numero_literal(ts):
    if len(ts) == 1 and ts[0]["tipo"] == "NUMERO":
        return float(ts[0]["valor"])
    if len(ts) == 2 and ts[0]["valor"] == "-" and ts[1]["tipo"] == "NUMERO":
        return -float(ts[1]["valor"])
    return None

def _texto_expr(tokens):
    txt, previo = "", None
    for t in tokens:
        v = t["valor"]
        if previo is not None:
            pegado = (previo["valor"] in ("(", "[", ".", "!") or v in (")", "]", ",", ".", ";")
                      or (t["tipo"] == previo["tipo"] == "OPERADOR" and t["linea"] == previo["linea"]
                          and t["columna"] == previo["columna"] + len(previo["valor"]))
                      or (v in ("(", "[") and previo["tipo"] == "IDENTIFICADOR"
                          and t["columna"] == previo["columna"] + len(previo["valor"]))
                      or (previo["valor"] == "-" and t["tipo"] == "NUMERO" and t["columna"] == previo["columna"] + 1
                          and (len(txt) < 2 or txt[-2] in "(=<>, ")))
            if not pegado:
                txt += " "
        txt += v
        previo = t
    return txt

def _num(v):
    return str(int(v)) if v == int(v) else str(v)

def _interseccion(a, b):
    lo, lo_i = a[0], a[1]
    if b[0] is not None and (lo is None or b[0] > lo or (b[0] == lo and not b[1])):
        lo, lo_i = b[0], b[1]
    hi, hi_i = a[2], a[3]
    if b[2] is not None and (hi is None or b[2] < hi or (b[2] == hi and not b[3])):
        hi, hi_i = b[2], b[3]
    return (lo, lo_i, hi, hi_i)

def _vacio(iv):
    lo, lo_i, hi, hi_i = iv
    return lo is not None and hi is not None and (lo > hi or (lo == hi and not (lo_i and hi_i)))

def _contenido(w, i):
    if i[0] is not None:
        if w[0] is None or w[0] < i[0] or (w[0] == i[0] and w[1] and not i[1]):
            return False
    if i[2] is not None:
        if w[2] is None or w[2] > i[2] or (w[2] == i[2] and w[3] and not i[3]):
            return False
    return True

def _intervalos(comparaciones):
    resultado, excluidas = {}, set()
    for var, op, num in comparaciones:
        if op == "<":
            iv = (None, False, num, False)
        elif op == "<=":
            iv = (None, False, num, True)
        elif op == ">":
            iv = (num, False, None, False)
        elif op == ">=":
            iv = (num, True, None, False)
        elif op == "==":
            iv = (num, True, num, True)
        else:
            excluidas.add(var)
            continue
        resultado[var] = _interseccion(resultado[var], iv) if var in resultado else iv
    return {v: iv for v, iv in resultado.items() if v not in excluidas}

class AnalizadorWhileIfRuby:

    def __init__(self, tokens, handler):
        self.h = handler
        por_linea = {}
        for t in tokens:
            if t["tipo"] != "NUEVA_LINEA":
                por_linea.setdefault(t["linea"], []).append(t)
        self.lineas = sorted(por_linea.items())
        self.pila = []
        self.tipos = {}
        self.valores = {}

    @staticmethod
    def _estructura(palabra):
        return "while" if palabra == "while" else "if"

    def _sint(self, linea, mensaje, palabra="while"):
        self.h.sintactico(linea, mensaje, self._estructura(palabra))

    def _sem(self, linea, mensaje, palabra="while"):
        self.h.semantico(linea, mensaje, self._estructura(palabra))

    def _whiles(self):
        return [c for c in self.pila if c["tipo"] == "while"]

    def _while_cercano(self):
        return next((c for c in reversed(self.pila) if c["tipo"] == "while"), None)

    @staticmethod
    def _ctx(tipo, numero, ts):
        return {"tipo": tipo, "linea": numero, "col": ts[0]["columna"], "llave": False}

    @staticmethod
    def _abre(ts, i):
        seg = segmento_actual(ts[:i])
        return not seg or seg[-1]["valor"] in ASIGNACIONES or es_condicion_invertida(ts[:i])

    @staticmethod
    def _fin_condicion(ts, k):
        prof, n = 0, len(ts)
        while k < n:
            v = ts[k]["valor"]
            if v in ("(", "["):
                prof += 1
            elif v in (")", "]"):
                prof -= 1
            elif prof <= 0 and (v in (";", "{") or palabra_clave(ts[k]) in ("do", "then")):
                break
            k += 1
        return k

    def analizar(self):
        for numero, ts in self.lineas:
            self._linea(numero, ts)
        while self.pila:
            ctx = self.pila.pop()
            if ctx["tipo"] in ("while", "if"):
                self._falta_end(ctx)
                self._cerrar(ctx)
        return self.h

    def _linea(self, numero, ts):
        primero = ts[0]
        clave0 = palabra_clave(primero)
        dentro = any(c["tipo"] in ("while", "if") for c in self.pila)
        if clave0 not in ("end", "else", "elsif") and primero["valor"] != "}":
            for ctx in self.pila:
                if ctx["tipo"] in ("while", "if"):
                    ctx["cuerpo"] = True
        if dentro and clave0 is None and primero["valor"] != "}":
            self._instrucciones(numero, ts)

        i, n = 0, len(ts)
        while i < n:
            t = ts[i]
            clave = palabra_clave(t)
            if clave and t["tipo"] == "IDENTIFICADOR":
                self.h.sintactico(
                    numero,
                    f"palabra reservada mal escrita '{t['valor']}': Ruby distingue mayusculas y minusculas. "
                    f"Use '{clave}'.", "while-if")
            if clave == "while":
                i = self._while(ts, i, numero)
                continue
            if clave == "if":
                i = self._if(ts, i, numero)
                continue
            if clave == "elsif":
                i = self._elsif(ts, i, numero)
                continue
            if clave == "else":
                if i == 0 or ts[i-1]["valor"] in (";", "then"):
                    self._else(numero)
            elif clave == "end":
                self._end(ts, i)
            elif clave in ("until", "for"):
                if clave == "for" or self._abre(ts, i):
                    self.pila.append(self._ctx("ciclo", numero, ts))
            elif clave in ("unless", "begin", "class", "module", "def"):
                if self._abre(ts, i):
                    self.pila.append(dict(self._ctx("bloque", numero, ts), begin=clave == "begin"))
            elif clave == "case":
                self.pila.append(self._ctx("case", numero, ts))
            elif clave == "do":
                if not any(palabra_clave(x) in ("while", "until", "for") for x in ts[:i]):
                    self.pila.append(self._ctx("ciclo", numero, ts))
            elif clave in ("break", "next", "return", "redo"):
                if not any(x["valor"] == "{" for x in ts[:i]):
                    self._salida(numero, clave)
            elif t["valor"] == "}" and i == 0 and self.pila and self.pila[-1]["llave"]:
                self._cerrar(self.pila.pop())
            elif t["tipo"] == "IDENTIFICADOR":
                self._modificacion(ts, i, numero)
            i += 1

    def _while(self, ts, i, numero):
        seg = segmento_actual(ts[:i])
        if seg and palabra_clave(seg[-1]) == "def":
            return len(ts)
        if seg and (palabra_clave(seg[-1]) == "end" or seg[-1]["valor"] == "}"):
            # 'end while <condicion>': es el cierre de un do-while (begin ... end while)
            fin = i + 1
            while fin < len(ts) and ts[fin]["valor"] != ";":
                fin += 1
            if ts[i+1:fin]:
                self._condicion(ts[i+1:fin], numero, "while")
            return fin
        if seg and es_condicion_invertida(ts[:i]):
            return self._invertido(ts, i, numero, "while")
        if seg and seg[-1]["valor"] not in ASIGNACIONES:
            return self._modificador(ts, i, numero, "while")
        j = self._fin_condicion(ts, i + 1)
        info = self._condicion(ts[i+1:j], numero, "while")
        ctx = self._abrir("while", numero, ts, info)
        return self._apertura(ts, i, j, numero, "while", info, ctx)

    def _if(self, ts, i, numero):
        seg = segmento_actual(ts[:i])
        if seg and es_condicion_invertida(ts[:i]):
            return self._invertido(ts, i, numero, "if")
        if seg and seg[-1]["valor"] not in ASIGNACIONES:
            return self._modificador(ts, i, numero, "if")
        j = self._fin_condicion(ts, i + 1)
        info = self._condicion(ts[i+1:j], numero, "if")
        ctx = self._abrir("if", numero, ts, info)
        return self._apertura(ts, i, j, numero, "if", info, ctx)

    def _elsif(self, ts, i, numero):
        top = self.pila[-1] if self.pila else None
        if top is None or top["tipo"] != "if":
            self._sint(numero, "'elsif' sin un 'if' abierto: solo puede usarse dentro de un 'if'.", "if")
        elif top["else"]:
            self._sem(numero, "'elsif' despues de 'else': el 'else' debe ser la ultima rama del 'if'.", "if")
        j = self._fin_condicion(ts, i + 1)
        info = self._condicion(ts[i+1:j], numero, "elsif")
        self._flujo(info, numero, False)
        return self._apertura(ts, i, j, numero, "elsif", info, None)

    def _else(self, numero):
        top = self.pila[-1] if self.pila else None
        if top is None:
            return
        if top["tipo"] == "while":
            self._sint(
                numero,
                "'else' no es valido directamente dentro de un 'while': Ruby no tiene while/else. "
                "Coloque el 'else' dentro de un 'if'.")
        elif top["tipo"] == "if":
            if top["else"]:
                self._sem(numero, "hay mas de un 'else' en el mismo 'if'.", "if")
            top["else"] = True

    def _invertido(self, ts, i, numero, palabra):
        n = len(ts)
        seg = segmento_actual(ts[:i])
        interior = seg
        if seg[0]["valor"] == "(" and _cierre_delimitador(seg, 0) == len(seg) - 1:
            interior = seg[1:-1]
        info = self._condicion(interior, numero, palabra)
        apertura = " do" if palabra == "while" else ""
        self._sem(
            numero,
            f"orden incorrecto: '{palabra}' debe ir ANTES de la condicion; se escribio "
            f"'{_texto_expr(seg)} {ts[i]['valor']}'. "
            f"Forma correcta: {palabra} {info['texto'] or _texto_expr(interior)}{apertura}", palabra)
        info["sobrante"] = []
        ctx = self._abrir(palabra, numero, ts, info)
        j = i + 1
        if j < n and (ts[j]["valor"] == "{" or palabra_clave(ts[j]) in ("do", "then")):
            return self._apertura(ts, i, j, numero, palabra, info, ctx)
        if j < n:
            ctx["cuerpo"] = True
        return j

    def _modificador(self, ts, i, numero, palabra):
        n = len(ts)
        fin = i + 1
        while fin < n and ts[fin]["valor"] != ";":
            fin += 1
        info = self._condicion(ts[i+1:fin], numero, palabra)
        if info["sobrante"]:
            self._sint(
                numero,
                f"expresion no valida despues de la condicion '{info['texto']}' del '{palabra}' modificador: "
                f"se encontro '{info['sobrante'][0]['valor']}'.", palabra)
        seg = segmento_actual(ts[:i])
        if palabra == "if":
            self._flujo(info, numero, True)
            self._literal_if(info, numero)
            return fin
        modifica = any(x["tipo"] == "IDENTIFICADOR" and x["valor"] in info["vars"] and idx + 1 < len(seg)
                       and seg[idx+1]["valor"] in ASIGNACIONES for idx, x in enumerate(seg))
        sale = any(palabra_clave(x) in ("break", "return") for x in seg)
        if info["literal"] == "true" and not sale:
            self.h.advertencia(numero, f"ciclo infinito: la condicion '{info['texto']}' del 'while' siempre es verdadera.")
        elif info["vars"] and not modifica and not sale:
            nombres = ", ".join(sorted(info["vars"]))
            self.h.advertencia(
                numero,
                f"ciclo infinito: la instruccion antes de 'while' no modifica la variable de control '{nombres}'.")
        return fin

    def _abrir(self, palabra, numero, ts, info):
        ctx = self._ctx(palabra, numero, ts)
        ctx.update({
            "cuerpo": False, "cond": info["texto"], "vars": set(info["vars"]),
            "comparaciones": list(info["comparaciones"]), "conjuncion": info["conjuncion"],
            "literal": info["literal"], "mods": {}, "salida": False, "ifs": [], "else": False,
            "inicial": {}, "iteraciones": None,
        })
        for v in info["asignadas"]:
            ctx["mods"][v] = [{"dir": "?", "paso": None, "directo": True, "linea": numero}]
        if palabra == "while":
            self._valor_inicial(ctx, numero)
        else:
            self._flujo(info, numero, True)
            self._literal_if(info, numero)
        self.pila.append(ctx)
        return ctx

    def _literal_if(self, info, numero):
        if info["literal"] == "true":
            self.h.advertencia(numero, f"la condicion '{info['texto']}' del 'if' siempre es verdadera.")
        elif info["literal"] == "false":
            self.h.advertencia(numero, f"la condicion '{info['texto']}' del 'if' siempre es falsa: su cuerpo nunca se ejecuta.")

    def _apertura(self, ts, i, j, numero, palabra, info, ctx):
        n = len(ts)
        correcta = "do" if palabra == "while" else "then"
        if info["sobrante"]:
            sob = info["sobrante"]
            if ctx is not None:
                ctx["cuerpo"] = True
            self._sint(
                numero,
                f"falta '{correcta}' (o un salto de linea) despues de la condicion '{info['texto']}': se encontro "
                f"'{sob[0]['valor']}' en la misma linea (equivale al simbolo de apertura '{{'). "
                f"Forma correcta: {palabra} {info['texto']} {correcta} {_texto_expr(sob)}", palabra)
            return i + 1 + info["consumido"]
        if j >= n:
            return n
        stop = ts[j]
        clave = palabra_clave(stop)
        if stop["valor"] == "{":
            if ctx is not None:
                ctx["llave"] = True
            self._sint(
                numero,
                f"en Ruby el '{palabra}' no abre el bloque con '{{' (simbolo de apertura de C): se usa "
                f"'{correcta}' (o un salto de linea) y se cierra con 'end'.", palabra)
        elif clave and clave != correcta:
            self._sint(
                numero,
                f"el '{palabra}' no usa '{stop['valor']}': despues de la condicion va '{correcta}' "
                f"(o un salto de linea). Forma correcta: {palabra} {info['texto']} {correcta}", palabra)
        if ctx is not None and any(palabra_clave(x) != "end" and x["valor"] not in (";", "}") for x in ts[j+1:]):
            ctx["cuerpo"] = True
        return j + 1

    def _condicion(self, cond, numero, palabra):
        info = {"texto": _texto_expr(cond), "vars": set(), "comparaciones": [], "conjuncion": True,
                "literal": None, "consumido": len(cond), "sobrante": [], "ok": True,
                "asignadas": set(), "partes": 0, "_lit": None}
        if not cond:
            forma = "while x < 5 do" if palabra == "while" else f"{palabra} x == 1"
            self._sint(
                numero,
                f"falta la condicion despues de '{palabra}' (equivale a '( <variable><operador><constante> )'). "
                f"Forma correcta: {forma}", palabra)
            info["ok"] = False
            return info
        k, ok = self._expresion(cond, 0, numero, palabra, info)
        if not ok:
            info["ok"] = False
            return info
        info["consumido"] = k
        info["sobrante"] = cond[k:]
        info["texto"] = _texto_expr(cond[:k])
        if info["partes"] == 1 and info["_lit"] is not None:
            info["literal"] = "false" if info["_lit"] in ("false", "nil") else "true"
        return info

    def _expresion(self, cond, k, numero, palabra, info):
        n = len(cond)
        partes = 0
        while True:
            k, ok = self._parte(cond, k, numero, palabra, info)
            partes += 1
            if not ok:
                return n, False
            if k < n and cond[k]["valor"] in LOGICOS:
                if cond[k]["valor"] in ("||", "or"):
                    info["conjuncion"] = False
                k += 1
                if k >= n:
                    self._sint(
                        numero,
                        f"condicion incompleta: falta una comparacion despues de '{cond[k-1]['valor']}'.", palabra)
                    return n, False
                continue
            info["partes"] += partes
            return k, True

    @staticmethod
    def _es_atomo_simple(t):
        if t["tipo"] in ("NUMERO", "CADENA", "SIMBOLO"):
            return True
        if t["tipo"] == "IDENTIFICADOR":
            return t["valor"] not in COMANDOS_SALIDA and t["valor"] not in COMANDOS_C and not palabra_clave(t)
        return es_reservada(t, "true", "false", "nil")

    def _parte(self, cond, k, numero, palabra, info):
        n = len(cond)
        negada = False
        while k < n and cond[k]["valor"] in ("!", "not"):
            negada = True
            k += 1
        if negada:
            info["conjuncion"] = False
        if k >= n:
            self._sint(numero, f"condicion incompleta: falta la expresion despues de '{cond[k-1]['valor']}'.", palabra)
            return n, False
        if cond[k]["valor"] == "(":
            m = _cierre_delimitador(cond, k)
            if m == -1:
                self._sint(numero, f"falta ')' para cerrar la condicion del '{palabra}'.", palabra)
                return n, False
            siguiente = cond[m+1]["valor"] if m + 1 < n else None
            if siguiente not in COMPARADORES + OPS_ARITMETICOS + (".", "="):
                interior = cond[k+1:m]
                if not interior:
                    self._sint(
                        numero,
                        f"falta la condicion dentro de los parentesis del '{palabra}' "
                        f"(regla: ( <variable><operador><constante> )).", palabra)
                    return n, False
                fin, ok = self._expresion(interior, 0, numero, palabra, info)
                if ok and fin < len(interior):
                    self._sint(
                        numero,
                        f"expresion no valida dentro de los parentesis: se encontro "
                        f"'{_texto_expr(interior[fin:])}' despues de '{_texto_expr(interior[:fin])}'.", palabra)
                    ok = False
                return (m + 1, True) if ok else (n, False)

        izq = self._operando(cond, k)
        if izq is None:
            t = cond[k]
            apertura = " do" if palabra == "while" else ""
            if t["valor"] in COMPARADORES or t["valor"] == "=":
                self._sint(
                    numero,
                    f"falta la variable antes del operador '{t['valor']}' (regla: <variable><operador><constante>). "
                    f"Forma correcta: {palabra} x {_texto_expr(cond[k:])}{apertura}", palabra)
            else:
                clase = "la palabra reservada" if palabra_clave(t) else (
                    "la instruccion" if t["tipo"] == "IDENTIFICADOR" else "el simbolo")
                self._sint(
                    numero,
                    f"se esperaba una variable o un valor en la condicion del '{palabra}' y se encontro "
                    f"{clase} '{t['valor']}'.", palabra)
            return n, False
        k = izq["k"]
        info["vars"] |= izq["vars"]
        sig = cond[k] if k < n else None
        if sig is not None and sig["valor"] == "=":
            return self._asignacion(cond, k, izq, numero, palabra, info)
        if sig is not None and sig["valor"] in COMPARADORES:
            return self._comparacion(cond, k, izq, numero, palabra, info)
        if sig is not None and self._es_atomo_simple(sig):
            apertura = " do" if palabra == "while" else ""
            self._sint(
                numero,
                f"falta el operador de comparacion entre '{izq['texto']}' y '{sig['valor']}' "
                f"(regla: <variable><operador><constante>). "
                f"Forma correcta: {palabra} {izq['texto']} == {sig['valor']}{apertura}", palabra)
            return n, False
        if not negada:
            if izq["literal"]:
                info["_lit"] = izq["texto"]
            elif izq["tipo"] in ("int", "double", "str", "array", "hash", "symbol"):
                self.h.advertencia(
                    numero,
                    f"la condicion '{izq['texto']}' es {NOMBRES_TIPO_WHILE[izq['tipo']]}: en Ruby solo false y nil "
                    f"son falsos, por lo que siempre es verdadera.")
        return k, True

    def _asignacion(self, cond, k, izq, numero, palabra, info):
        n = len(cond)
        der = self._operando(cond, k + 1)
        if der is None:
            self._sint(numero, f"falta el valor despues de '=' en la condicion del '{palabra}'.", palabra)
            return n, False
        texto = f"{izq['texto']} = {der['texto']}"
        if der["literal"]:
            apertura = " do" if palabra == "while" else ""
            self._sem(
                numero,
                f"se uso '=' (asignacion) en lugar de '==' (comparacion) en '{texto}': la condicion siempre vale "
                f"{der['texto']}. Forma correcta: {palabra} {izq['texto']} == {der['texto']}{apertura}", palabra)
            info["literal"] = "false" if der["texto"] in ("false", "nil") else "true"
        else:
            self.h.advertencia(
                numero,
                f"asignacion '=' dentro de la condicion del '{palabra}' ('{texto}'): verifique si quiso comparar con '=='.")
            if izq["var"]:
                info["asignadas"].add(izq["var"])
        info["conjuncion"] = False
        return der["k"], True

    def _comparacion(self, cond, k, izq, numero, palabra, info):
        n = len(cond)
        op = cond[k]["valor"]
        der = self._operando(cond, k + 1)
        if der is None:
            apertura = " do" if palabra == "while" else ""
            self._sint(
                numero,
                f"condicion incompleta: falta la constante despues del operador '{op}' "
                f"(regla: <variable><operador><constante>). Forma correcta: {palabra} {izq['texto']} {op} 5{apertura}",
                palabra)
            return n, False
        info["vars"] |= der["vars"]
        self._tipos_condicion(izq, op, der, numero, palabra)
        if izq["var"] and der["num"] is not None:
            info["comparaciones"].append((izq["var"], op, der["num"]))
        elif der["var"] and izq["num"] is not None:
            info["comparaciones"].append((der["var"], INVERTIR_OP.get(op, op), izq["num"]))
        if izq["literal"] and der["literal"]:
            self.h.advertencia(
                numero,
                f"la condicion '{izq['texto']} {op} {der['texto']}' compara dos constantes: su resultado siempre es el mismo.")
        return der["k"], True

    def _tipos_condicion(self, izq, op, der, numero, palabra):
        a, b = izq["tipo"], der["tipo"]
        texto = f"{izq['texto']} {op} {der['texto']}"
        if op in ("<", ">", "<=", ">="):
            for v in (izq, der):
                if v["tipo"] in ("bool", "nil", "hash", "array"):
                    self._sem(
                        numero,
                        f"'{v['texto']}' ({NOMBRES_TIPO_WHILE[v['tipo']]}) no se puede comparar con '{op}' "
                        f"(Ruby: NoMethodError, undefined method '{op}').", palabra)
                    return
            if not tipos_compatibles(a, b):
                self._sem(
                    numero,
                    f"comparacion invalida en '{texto}': {NOMBRES_TIPO_WHILE.get(a, a)} con "
                    f"{NOMBRES_TIPO_WHILE.get(b, b)} (Ruby: ArgumentError, comparison failed).", palabra)
        elif op in ("==", "!=", "===") and not tipos_compatibles(a, b):
            resultado = "falsa" if op != "!=" else "verdadera"
            self.h.advertencia(
                numero,
                f"'{texto}' compara {NOMBRES_TIPO_WHILE.get(a, a)} con {NOMBRES_TIPO_WHILE.get(b, b)}: "
                f"la condicion siempre es {resultado}.")

    def _valor_simple(self, cond, k):
        n = len(cond)
        inicio = k
        negativo = False
        if k < n and cond[k]["valor"] == "-":
            negativo = True
            k += 1
        if k >= n:
            return None
        t = cond[k]
        vars_, num, var, literal = set(), None, None, False
        if t["valor"] in ("(", "["):
            m = _cierre_delimitador(cond, k)
            if m == -1:
                return None
            vars_ = {x["valor"] for x in cond[k+1:m]
                     if x["tipo"] == "IDENTIFICADOR" and x["valor"][0].islower() and x["valor"] not in COMANDOS_SALIDA}
            tipo = "array" if t["valor"] == "[" else "desconocido"
            k = m + 1
        elif self._es_atomo_simple(t) or es_reservada(t, *ATOMOS_RESERVADOS):
            tipo = tipo_de_literal(t)
            literal = t["tipo"] in ("NUMERO", "CADENA", "SIMBOLO") or es_reservada(t, *ATOMOS_RESERVADOS)
            if t["valor"] == "nil":
                tipo = "nil"
            if t["tipo"] == "NUMERO":
                num = -float(t["valor"]) if negativo else float(t["valor"])
            k += 1
            if t["tipo"] == "IDENTIFICADOR":
                tipo = "desconocido" if t["valor"] == "gets" else self.tipos.get(t["valor"], "desconocido")
                local = t["valor"][0].islower() and t["valor"] != "gets"
                if local:
                    vars_.add(t["valor"])
                if k < n and cond[k]["valor"] == "(" and cond[k]["columna"] == t["columna"] + len(t["valor"]):
                    m = _cierre_delimitador(cond, k)
                    if m == -1:
                        return None
                    vars_ = {x["valor"] for x in cond[k+1:m] if x["tipo"] == "IDENTIFICADOR" and x["valor"][0].islower()}
                    tipo = "desconocido"
                    k = m + 1
                elif local and not negativo:
                    var = t["valor"]
        else:
            return None
        indexado = False
        while k < n and cond[k]["valor"] == "[" and cond[k]["linea"] == cond[k-1]["linea"]:
            m = _cierre_delimitador(cond, k)        # elemento de un arreglo: datos[i]
            if m == -1:
                return None
            vars_ |= {x["valor"] for x in cond[k+1:m] if x["tipo"] == "IDENTIFICADOR" and x["valor"][0].islower()}
            k, indexado = m + 1, True
        if indexado:
            tipo, num, var, literal = "desconocido", None, None, False
        metodos, k = AnalizadorForRuby._metodos(cond, k)
        if metodos:
            literal, num, var = False, None, None
            ultimo = metodos[-1][0]
            tipo = {"to_i": "int", "to_f": "double", "to_s": "str"}.get(ultimo) or (
                "int" if ultimo in METODOS_ENTEROS else "bool" if ultimo.endswith("?") else "desconocido")
        return {"texto": _texto_expr(cond[inicio:k]), "tipo": tipo, "num": num, "k": k,
                "vars": vars_, "literal": literal, "var": var}

    def _operando(self, cond, k):
        v = self._valor_simple(cond, k)
        if v is None:
            return None
        while v["k"] < len(cond) and cond[v["k"]]["valor"] in OPS_ARITMETICOS:
            sig = self._valor_simple(cond, v["k"] + 1)
            if sig is None:
                return None
            a, b = v["tipo"], sig["tipo"]
            if a in ("int", "double") and b in ("int", "double"):
                tipo = "double" if "double" in (a, b) else "int"
            elif a == b == "str":
                tipo = "str"
            else:
                tipo = "desconocido"
            v = {"texto": _texto_expr(cond[k:sig["k"]]), "tipo": tipo, "num": None, "k": sig["k"],
                 "vars": v["vars"] | sig["vars"], "literal": v["literal"] and sig["literal"], "var": None}
        return v

    def _valor_inicial(self, ctx, numero):
        for var, op, lim in ctx["comparaciones"]:
            a = self.valores.get(var)
            if a is None or op not in OPERACIONES:
                continue
            ctx["inicial"][var] = a
            if ctx["conjuncion"] and not OPERACIONES[op](a, lim):
                self.h.advertencia(
                    numero,
                    f"la condicion '{ctx['cond']}' es falsa desde el inicio ({var} = {_num(a)}): "
                    f"el cuerpo del while nunca se ejecuta.")

    def _flujo(self, info, numero, registrar):
        w = self._while_cercano()
        if w is None:
            return
        if registrar:
            w["ifs"].append(numero)
        if not (w["conjuncion"] and info["conjuncion"]):
            return
        iw, ii = _intervalos(w["comparaciones"]), _intervalos(info["comparaciones"])
        for var, a in iw.items():
            b = ii.get(var)
            if b is None or w["mods"].get(var):
                continue
            if _vacio(_interseccion(a, b)):
                self.h.advertencia(
                    numero,
                    f"el if '{info['texto']}' nunca se cumple dentro del while '{w['cond']}' (linea {w['linea']}): "
                    f"su cuerpo nunca se ejecuta.")
            elif _contenido(a, b):
                self.h.advertencia(
                    numero,
                    f"el if '{info['texto']}' siempre se cumple dentro del while '{w['cond']}' (linea {w['linea']}): "
                    f"la condicion es redundante.")

    def _salida(self, numero, clave):
        if clave == "return":
            for w in self._whiles():
                w["salida"] = True
            return
        ciclo = next((c for c in reversed(self.pila) if c["tipo"] in ("while", "ciclo")), None)
        if ciclo is None:
            if any(c["tipo"] == "case" or c.get("begin") for c in self.pila):
                return
            self._sem(
                numero,
                f"'{clave}' fuera de un ciclo: solo puede usarse dentro de un 'while' (u otro ciclo); "
                f"en Ruby produce 'Invalid {clave}'.")
            return
        if ciclo["tipo"] == "while" and clave == "break":
            ciclo["salida"] = True

    def _modificacion(self, ts, i, numero):
        t = ts[i]
        nombre = t["valor"]
        n = len(ts)
        if nombre in ("exit", "abort", "raise"):
            for w in self._whiles():
                w["salida"] = True
            return
        if i > 0 and ts[i-1]["valor"] == ".":
            return
        if i + 1 < n and ts[i+1]["valor"] in ASIGNACIONES:
            fin = i + 2
            while fin < n and ts[fin]["valor"] != ";" and palabra_clave(ts[fin]) not in (
                    "if", "unless", "while", "until", "then", "do", "end"):
                fin += 1
            self._registrar(nombre, ts[i+1]["valor"], ts[i+2:fin], numero)
        elif AnalizadorForRuby._es_incremento(ts, i):
            self._registrar_mod(nombre, ts[i+1]["valor"], 1.0, numero)
        elif i + 2 < n and ts[i+1]["valor"] == "." and ts[i+2]["valor"] in METODOS_MUTADORES:
            self._registrar_mod(nombre, "?", None, numero)
        elif i + 1 < n and ts[i+1]["valor"] == "<<":
            self._registrar_mod(nombre, "?", None, numero)

    def _registrar(self, nombre, op, resto, numero):
        direccion, paso = "?", None
        if op in ("+=", "-="):
            direccion = op[0]
            paso = _numero_literal(resto)
        elif op == "=":
            vs = [x["valor"] for x in resto]
            if len(resto) >= 3 and vs[0] == nombre and vs[1] in ("+", "-"):
                direccion, paso = vs[1], _numero_literal(resto[2:])
            elif len(resto) == 3 and vs[2] == nombre and vs[1] == "+":
                direccion, paso = "+", _numero_literal(resto[:1])
            elif _numero_literal(resto) is not None:
                direccion = "="
        if paso is not None and direccion in ("+", "-"):
            if paso < 0:
                direccion, paso = ("-" if direccion == "+" else "+"), -paso
            if paso == 0:
                direccion = "0"
        self._registrar_mod(nombre, direccion, paso, numero)
        if op == "=":
            self.valores[nombre] = _numero_literal(resto)
            tipo = inferir_tipo_ruby(resto)
            if tipo != "desconocido":
                self.tipos[nombre] = tipo
        else:
            self.valores[nombre] = None

    def _registrar_mod(self, nombre, direccion, paso, numero):
        if direccion != "0":
            self.valores[nombre] = None
        for w in self._whiles():
            if nombre in w["vars"]:
                w["mods"].setdefault(nombre, []).append(
                    {"dir": direccion, "paso": paso, "directo": w is self.pila[-1], "linea": numero})

    def _instrucciones(self, numero, ts):
        if any(palabra_clave(x) in ("while", "if", "unless", "until", "elsif", "case", "for", "do") for x in ts):
            return
        seg = []
        for x in ts + [None]:
            if x is None or x["valor"] == ";" or palabra_clave(x) in ("then", "else"):
                self._instruccion(numero, seg)
                seg = []
            else:
                seg.append(x)

    def _instruccion(self, numero, seg):
        if not seg:
            return
        for idx, x in enumerate(seg):
            if x["tipo"] == "IDENTIFICADOR" and x["valor"] in COMANDOS_C:
                ruby = COMANDOS_C[x["valor"]]
                arg = _texto_expr([y for y in seg if y is not x and y["tipo"] != "OPERADOR"]) or "x"
                if idx > 0:
                    self._sem(
                        numero,
                        f"orden incorrecto: se escribio '{_texto_expr(seg)}'; la instruccion de salida va primero "
                        f"y '{x['valor']}' es de C/C++. Forma correcta en Ruby: {ruby} {arg}")
                else:
                    self._sint(numero, f"'{x['valor']}' no existe en Ruby (es de C/C++). Forma correcta: {ruby} {arg}")
                return
        for idx, x in enumerate(seg):
            if idx > 0 and x["tipo"] == "IDENTIFICADOR" and x["valor"] in COMANDOS_SALIDA:
                antes = seg[:idx]
                if any(y["valor"] in ASIGNACIONES + ("(", ",", "{", "|", ".") or y["tipo"] == "RESERVADA"
                       for y in antes):
                    break
                arg = _texto_expr([y for y in antes if y["tipo"] != "OPERADOR"]) or _texto_expr(seg[idx+1:])
                self._sem(
                    numero,
                    f"orden incorrecto: se escribio '{_texto_expr(seg)}'; la instruccion '{x['valor']}' va antes "
                    f"de su argumento. Forma correcta: {x['valor']} {arg}")
                return
        self._juntas(numero, seg)

    def _juntas(self, numero, seg):
        def atomo(y):
            return y["tipo"] in ("NUMERO", "CADENA", "SIMBOLO", "IDENTIFICADOR") or es_reservada(y, *ATOMOS_RESERVADOS)
        for idx in range(1, len(seg)):
            y = seg[idx]
            if y["tipo"] == "RESERVADA" and not es_reservada(y, *ATOMOS_RESERVADOS):
                return
            previo = seg[idx-1]
            if not (atomo(y) and (atomo(previo) or previo["valor"] in (")", "]"))):
                continue
            if previo["tipo"] == "IDENTIFICADOR" and (idx - 1 == 0 or seg[idx-2]["valor"] in ASIGNACIONES + ("(", ",")):
                continue
            self._sint(
                numero,
                f"falta ';' (o un salto de linea) entre '{_texto_expr(seg[:idx])}' y "
                f"'{_texto_expr(seg[idx:])}': son dos instrucciones en la misma linea.")
            return

    def _end(self, ts, i):
        if not self.pila:
            return
        if i == 0:
            col = ts[i]["columna"]
            while (len(self.pila) > 1 and self.pila[-1]["tipo"] in ("while", "if") and self.pila[-1]["col"] > col
                   and any(c["col"] == col for c in self.pila[:-1])):
                ctx = self.pila.pop()
                self._falta_end(ctx)
                self._cerrar(ctx)
        self._cerrar(self.pila.pop())

    def _falta_end(self, ctx):
        palabra = ctx["tipo"]
        anidado = " anidado" if palabra == "if" and any(c["tipo"] == "while" for c in self.pila) else ""
        if ctx["llave"]:
            self._sint(ctx["linea"], f"falta '}}' para cerrar el '{palabra}'{anidado} (en Ruby se cierra con 'end').", palabra)
        else:
            self._sint(
                ctx["linea"],
                f"falta 'end' para cerrar el '{palabra}'{anidado} (equivale al simbolo de cierre '}}').", palabra)

    def _cerrar(self, ctx):
        if ctx["tipo"] == "if":
            if not ctx["cuerpo"]:
                self.h.advertencia(ctx["linea"], "el 'if' no tiene instrucciones en su cuerpo.")
            return
        if ctx["tipo"] != "while":
            return
        if not ctx["cuerpo"]:
            self.h.advertencia(ctx["linea"], "el 'while' no tiene instrucciones en su cuerpo.")
        self._ciclo_infinito(ctx)
        ifs = ctx["ifs"]
        anidados = (f"{len(ifs)} if anidado(s) (linea(s): {', '.join(map(str, ifs))})" if ifs else "sin if anidado")
        control = ", ".join(sorted(ctx["vars"])) or "-"
        extra = f", iteraciones: {ctx['iteraciones']}" if ctx["iteraciones"] is not None else ""
        self.h.resumen.append(
            f"while '{ctx['cond']}' (linea {ctx['linea']}): {anidados}, variable(s) de control: {control}{extra}")

    def _ciclo_infinito(self, ctx):
        linea, cond = ctx["linea"], ctx["cond"]
        if ctx["salida"]:
            return
        if ctx["literal"] == "true":
            self.h.advertencia(
                linea, f"ciclo infinito: la condicion '{cond}' siempre es verdadera y no hay 'break' dentro del while.")
            return
        if ctx["literal"] == "false":
            self.h.advertencia(linea, f"la condicion '{cond}' siempre es falsa: el cuerpo del while nunca se ejecuta.")
            ctx["iteraciones"] = 0
            return
        if not ctx["vars"]:
            return
        mods = {v: [m for m in ms if m["dir"] != "0"] for v, ms in ctx["mods"].items()}
        if not any(mods.get(v) for v in ctx["vars"]):
            nombres = ", ".join(sorted(ctx["vars"]))
            ejemplo = sorted(ctx["vars"])[0]
            self.h.advertencia(
                linea,
                f"ciclo infinito: la variable de control '{nombres}' no se modifica dentro del while "
                f"(equivale a omitir la condicion3 '{ejemplo}++' del for). Agregue por ejemplo '{ejemplo} += 1'.")
            return
        if len(ctx["comparaciones"]) != 1 or not ctx["conjuncion"]:
            return
        var, op, lim = ctx["comparaciones"][0]
        ms = mods.get(var, [])
        dirs = {m["dir"] for m in ms}
        if not ms or not dirs <= {"+", "-"}:
            return
        lineas_mod = ", ".join(str(m["linea"]) for m in ms)
        if op in ("<", "<=") and dirs == {"-"}:
            self.h.advertencia(
                linea,
                f"ciclo infinito: '{var}' disminuye (linea(s) {lineas_mod}) pero la condicion '{cond}' "
                f"necesita que aumente para terminar.")
            return
        if op in (">", ">=") and dirs == {"+"}:
            self.h.advertencia(
                linea,
                f"ciclo infinito: '{var}' aumenta (linea(s) {lineas_mod}) pero la condicion '{cond}' "
                f"necesita que disminuya para terminar.")
            return
        a = ctx["inicial"].get(var)
        if a is None or len(ms) != 1 or not ms[0]["directo"] or not ms[0]["paso"]:
            return
        p, d = ms[0]["paso"], ms[0]["dir"]
        cuenta = None
        if d == "+" and op == "<":
            cuenta = max(0, math.ceil((lim - a) / p))
        elif d == "+" and op == "<=":
            cuenta = max(0, math.floor((lim - a) / p) + 1)
        elif d == "-" and op == ">":
            cuenta = max(0, math.ceil((a - lim) / p))
        elif d == "-" and op == ">=":
            cuenta = max(0, math.floor((a - lim) / p) + 1)
        elif op == "!=":
            dif = (lim - a) if d == "+" else (a - lim)
            if dif < 0 or dif / p != int(dif / p):
                self.h.advertencia(
                    linea,
                    f"ciclo infinito: '{var}' empieza en {_num(a)} y avanza de {_num(p)} en {_num(p)}, "
                    f"por lo que nunca llega a ser igual a {_num(lim)}.")
                return
            cuenta = int(dif / p)
        ctx["iteraciones"] = cuenta

def analizar_while_if_ruby(tokens):
    handler = ErrorHandler()
    AnalizadorWhileIfRuby(tokens, handler).analizar()
    return handler

class Token(Enum):
    NUMERO = 'NUMERO'
    SUMA = 'SUMA'
    MENOS = 'MENOS'
    DIV = 'DIV'
    MUL = 'MUL'
    END = 'END'
    INVALIDO = 'INVALIDO'

class ErrorLexicoAutomata(Exception):
    pass

class ErrorSintaxisAutomata(Exception):
    pass

class ErrorSemanticoAutomata(Exception):
    pass

class Lexer:
    OPERADORES = {
        '+': Token.SUMA,
        '-': Token.MENOS,
        '*': Token.MUL,
        '/': Token.DIV,
    }
    DIGITOS = '0123456789'

    def __init__(self, text):
        self._text = text
        self._pos = 0
        self._current_char = self._text[self._pos] if self._text else '\0'
        self.lexema = ''
        self.posicion = 1

    def _siguiente(self):
        self._pos += 1
        if self._pos >= len(self._text):
            self._current_char = '\0'
        else:
            self._current_char = self._text[self._pos]

    def _peek(self):
        if self._pos + 1 >= len(self._text):
            return '\0'
        return self._text[self._pos + 1]

    def _saltar_espacios(self):
        while self._current_char != '\0' and self._current_char.isspace():
            self._siguiente()

    def _leer_digitos(self):
        digitos = ''
        while True:
            if self._current_char in self.DIGITOS:
                digitos += self._current_char
                self._siguiente()
            elif self._current_char == '_' and digitos and self._peek() in self.DIGITOS:
                self._siguiente()
            else:
                break
        return digitos

    def _leer_numero(self):
        lexema = self._leer_digitos()
        if self._current_char == '.' and self._peek() in self.DIGITOS:
            self._siguiente()
            lexema += '.' + self._leer_digitos()
        return lexema

    def get_next_token(self):
        self._saltar_espacios()
        self.posicion = self._pos + 1

        if self._current_char == '\0':
            self.lexema = ''
            return Token.END

        if self._current_char in self.DIGITOS:
            self.lexema = self._leer_numero()
            return Token.NUMERO

        if self._current_char in self.OPERADORES:
            token = self.OPERADORES[self._current_char]
            self.lexema = self._current_char
            self._siguiente()
            return token

        self.lexema = self._current_char
        self._siguiente()
        return Token.INVALIDO

class Analizador:
    MENSAJES = {
        Token.SUMA: 'Suma (+) encontrada',
        Token.MENOS: 'Resta (-) encontrada',
        Token.MUL: 'Multiplicacion (*) encontrada',
        Token.DIV: 'Division (/) encontrada',
    }

    def __init__(self, lexer):
        self._lexer = lexer
        self._token = None
        self._lexema = ''
        self._posicion = 1
        self.advertencias = []
        self.mensajes = []

    def _avanzar(self):
        self._token = self._lexer.get_next_token()
        self._lexema = self._lexer.lexema
        self._posicion = self._lexer.posicion
        if self._token == Token.INVALIDO:
            raise ErrorLexicoAutomata(
                f"Error lexico: caracter no reconocido '{self._lexema}' "
                f"en la posicion {self._posicion}")

    def _error_sintaxis(self, esperado):
        raise ErrorSintaxisAutomata(
            f"Error de sintaxis: se esperaba {esperado}, "
            f"pero se encontró {self._token.value}")

    @staticmethod
    def _tipo_resultado(a, b):
        return 'Float' if 'Float' in (a, b) else 'Integer'

    @staticmethod
    def _formato(valor):
        if isinstance(valor, float):
            if valor != valor:
                return 'NaN'
            if valor in (float('inf'), float('-inf')):
                return 'Infinity' if valor > 0 else '-Infinity'
        return str(valor)

    def _numero(self):
        if self._token != Token.NUMERO:
            self._error_sintaxis(Token.NUMERO.value)
        self.mensajes.append("Número encontrado")
        if '.' in self._lexema:
            valor, tipo = float(self._lexema), 'Float'
        else:
            valor, tipo = int(self._lexema), 'Integer'
        self._avanzar()
        return valor, tipo

    def _operador(self):
        op = self._token
        self.mensajes.append(self.MENSAJES[op])
        self._avanzar()
        return op

    def _dividir(self, izq, tipo_izq, der, tipo_der):
        tipo = self._tipo_resultado(tipo_izq, tipo_der)
        if der == 0:
            if tipo == 'Integer':
                raise ErrorSemanticoAutomata(
                    "Error semántico: ZeroDivisionError (divided by 0) "
                    "- en Ruby la division entera entre 0 no esta permitida")
            if izq == 0:
                resultado = float('nan')
            else:
                resultado = float('inf') if izq > 0 else float('-inf')
            self.advertencias.append(
                f"Division Float entre 0: el resultado es {self._formato(resultado)}")
            return resultado, tipo
        if tipo == 'Integer':
            if izq % der != 0:
                self.advertencias.append(
                    f"Division entera: en Ruby {izq} / {der} => {izq // der} "
                    "(se descarta la parte decimal)")
            return izq // der, tipo
        return izq / der, tipo

    def _termino(self):
        valor, tipo = self._numero()
        while self._token in (Token.MUL, Token.DIV):
            op = self._operador()
            der, tipo_der = self._numero()
            if op == Token.MUL:
                valor, tipo = valor * der, self._tipo_resultado(tipo, tipo_der)
            else:
                valor, tipo = self._dividir(valor, tipo, der, tipo_der)
        return valor, tipo

    def _expresion(self):
        valor, tipo = self._termino()
        while self._token in (Token.SUMA, Token.MENOS):
            op = self._operador()
            der, tipo_der = self._termino()
            valor = valor + der if op == Token.SUMA else valor - der
            tipo = self._tipo_resultado(tipo, tipo_der)
        return valor, tipo

    def gramatica(self):
        self.mensajes.append("Iniciando análisis gramatical...")
        try:
            self._avanzar()
            valor, tipo = self._expresion()
            if self._token != Token.END:
                self._error_sintaxis("SUMA, MENOS, MUL, DIV o END")
        except ErrorLexicoAutomata as e:
            self.mensajes.append(str(e))
            self.mensajes.append("ERROR: Error léxico")
            return None
        except ErrorSintaxisAutomata as e:
            self.mensajes.append(str(e))
            self.mensajes.append("ERROR: Error de sintaxis")
            return None
        except ErrorSemanticoAutomata as e:
            self.mensajes.append(str(e))
            self.mensajes.append("ERROR: Error semántico")
            return None

        self.mensajes.append("Análisis gramatical exitoso: la expresión es válida.")
        for aviso in self.advertencias:
            self.mensajes.append(f"Advertencia semántica: {aviso}")
        self.mensajes.append(f"Resultado semántico: {self._formato(valor)} (tipo {tipo})")
        return valor

# =====================================================================================
#  ANALIZADOR GENERAL DE RUBY
#  Parser descendente recursivo que construye un arbol sintactico (AST) de todo el
#  programa: tipos de datos, expresiones, if/unless, case, while/until, do-while,
#  for, arreglos y metodos (def). Sobre ese arbol trabajan el analisis semantico y
#  el generador de ensamblador.
# =====================================================================================

OPS_ASIGNACION = ("=", "+=", "-=", "*=", "/=", "%=", "**=", "||=", "&&=", "<<=", ">>=")
NIVELES_BINARIOS = (("||",), ("&&",), ("<=>", "==", "===", "!=", "=~", "!~"), ("<", "<=", ">", ">="),
                    ("|", "^"), ("&",), ("<<", ">>"), ("+", "-"), ("*", "/", "%"))
CLAVES_NORMALIZABLES = ("if", "elsif", "else", "end", "while", "do", "then", "unless", "until", "for",
                        "def", "case", "when", "begin", "return", "true", "false", "nil", "break", "next")
MODIFICADORES = ("if", "unless", "while", "until")
CIERRES_DE_SENTENCIA = ("end", "else", "elsif", "when", "rescue", "ensure")
ESTRUCTURA_DE = {"if": "if", "unless": "if", "elsif": "if", "while": "while", "until": "while",
                 "for": "for", "case": "switch", "when": "switch", "def": "metodo", "begin": "do-while"}


class ErrorSintaxisRuby(Exception):
    def __init__(self, linea, mensaje, estructura="general", clase=None):
        super().__init__(mensaje)
        self.linea, self.mensaje, self.estructura, self.clase = linea, mensaje, estructura, clase


class Nodo:
    """Nodo del arbol sintactico. Los campos que no existen valen None."""

    def __init__(self, tipo, linea, **campos):
        self.tipo = tipo
        self.linea = linea
        self.__dict__.update(campos)

    def __getattr__(self, nombre):
        if nombre.startswith("__"):
            raise AttributeError(nombre)
        return None

    def __repr__(self):
        return f"<{self.tipo} L{self.linea}>"


def iter_nodos(nodo, entrar_def=False):
    """Recorre un nodo y todos sus descendientes (sin entrar a 'def' anidados salvo que se pida)."""
    if isinstance(nodo, Nodo):
        yield nodo
        for clave, valor in list(nodo.__dict__.items()):
            if clave in ("tipo", "linea") or (nodo.tipo == "def" and not entrar_def):
                continue
            yield from iter_nodos(valor, entrar_def)
    elif isinstance(nodo, (list, tuple)):
        for x in nodo:
            yield from iter_nodos(x, entrar_def)


class ParserRuby:

    def __init__(self, tokens, handler, lineas_lexicas=(), usar_sangria=False, locales=None):
        self.h = handler
        self.toks = []
        for t in tokens:
            if (t["tipo"] == "IDENTIFICADOR" and t["valor"] != t["valor"].lower()
                    and t["valor"].lower() in CLAVES_NORMALIZABLES):
                self.h.sintactico(
                    t["linea"],
                    f"palabra reservada mal escrita '{t['valor']}': Ruby distingue mayusculas y minusculas. "
                    f"Use '{t['valor'].lower()}'.", "general")
                t = dict(t, tipo="RESERVADA", valor=t["valor"].lower())
            self.toks.append(t)
        ultima = tokens[-1]["linea"] if tokens else 1
        self.toks.append({"tipo": "EOF", "valor": "fin del archivo", "linea": ultima, "columna": 0})
        self.i = 0
        self.locales = [set(locales or ())]
        self.sin_do = 0
        self.usar_sangria = usar_sangria
        self.abiertos = []
        self.lineas_error = set(lineas_lexicas)
        self.col_linea = {}
        for t in tokens:
            if t["tipo"] != "NUEVA_LINEA":
                self.col_linea.setdefault(t["linea"], t["columna"])

    # ---------------------------------------------------------------- utilidades
    def ver(self, k=0):
        return self.toks[min(self.i + k, len(self.toks) - 1)]

    def avanzar(self):
        t = self.toks[self.i]
        if self.i < len(self.toks) - 1:
            self.i += 1
        return t

    def es_op(self, *valores):
        t = self.ver()
        return t["tipo"] in ("OPERADOR", "DELIMITADOR") and t["valor"] in valores

    def es_res(self, *valores):
        t = self.ver()
        return t["tipo"] == "RESERVADA" and t["valor"] in valores

    def fin_linea(self):
        return self.ver()["tipo"] in ("NUEVA_LINEA", "EOF")

    def fin_de_sentencia(self):
        """True si el token actual termina una instruccion (sin consumirlo)."""
        return (self.fin_linea() or self.es_op(";", "}", ")", "]")
                or self.es_res(*CIERRES_DE_SENTENCIA) or self.es_res(*MODIFICADORES)
                or self.es_res("then", "do"))

    def saltar_nl(self):
        while self.ver()["tipo"] == "NUEVA_LINEA":
            self.avanzar()

    def saltar_separadores(self):
        while self.ver()["tipo"] == "NUEVA_LINEA" or self.es_op(";"):
            self.avanzar()

    @staticmethod
    def desc(t):
        if t["tipo"] == "NUEVA_LINEA":
            return "el fin de la linea"
        if t["tipo"] == "EOF":
            return "el fin del archivo"
        return f"'{t['valor']}'"

    @staticmethod
    def pegados(a, b):
        return a["linea"] == b["linea"] and b["columna"] == a["columna"] + len(a["valor"])

    def error(self, mensaje, estructura="general", linea=None, clase=None):
        raise ErrorSintaxisRuby(linea or self.ver()["linea"], mensaje, estructura, clase)

    def registrar(self, e, forzar=False):
        if e.linea in self.lineas_error and not forzar:
            return
        self.lineas_error.add(e.linea)
        self.h.sintactico(e.linea, e.mensaje, e.estructura, e.clase)

    def aviso_error(self, linea, mensaje, estructura="general", forzar=False):
        self.registrar(ErrorSintaxisRuby(linea, mensaje, estructura), forzar)

    def es_local(self, nombre):
        return nombre in self.locales[-1]

    def declarar(self, nombre):
        self.locales[-1].add(nombre)

    def abrir(self, t):
        self.abiertos.append({"palabra": t["valor"], "linea": t["linea"],
                              "col": self.col_linea.get(t["linea"], t["columna"])})

    def requiere_valor(self, op):
        if self.fin_de_sentencia():
            v = op["valor"]
            previo = self.toks[self.i - 2] if self.i >= 2 else None
            if v in ("+", "-") and previo is not None and previo["valor"] == v and self.pegados(previo, op):
                self.error(f"Ruby no tiene el operador '{v}{v}': use '{v}= 1' (por ejemplo x {v}= 1).",
                           linea=op["linea"])
            self.error(f"expresion incompleta: falta un valor despues de '{v}'.", linea=op["linea"])

    # ---------------------------------------------------------------- programa y sentencias
    def programa(self):
        return Nodo("programa", 1, cuerpo=self.sentencias(()))

    def sentencias(self, fin, llave=False):
        lista = []
        while True:
            self.saltar_separadores()
            t = self.ver()
            if t["tipo"] == "EOF":
                break
            if llave and self.es_op("}"):
                break
            if t["tipo"] == "RESERVADA" and t["valor"] in fin:
                break
            if self._huerfano(t, llave):
                continue
            lista.append(self.sentencia_segura())
        return lista

    def _huerfano(self, t, llave):
        """Palabras o simbolos de cierre que aparecen sin la estructura que cierran."""
        v = t["valor"]
        if t["tipo"] == "RESERVADA" and v == "end":
            sig = self.ver(1)
            if sig["tipo"] == "RESERVADA" and sig["valor"] in ("while", "until") and sig["linea"] == t["linea"]:
                self.aviso_error(t["linea"], f"'end {sig['valor']}' sin 'begin': el do-while de Ruby se escribe "
                                 f"begin ... end {sig['valor']} <condicion>.", "do-while")
                self.saltar_linea()
                return True
            self.aviso_error(t["linea"], "'end' sin bloque abierto: sobra este 'end' o falta la instruccion "
                             "que abre el bloque (if, while, def, ...).")
            self.avanzar()
            return True
        if t["tipo"] == "RESERVADA" and v in ("else", "elsif", "when", "then", "in", "rescue", "ensure"):
            duenio = {"else": "if/case", "elsif": "if", "when": "case", "then": "if/when", "in": "for",
                      "rescue": "begin/def", "ensure": "begin/def"}[v]
            self.aviso_error(t["linea"], f"'{v}' fuera de lugar: no hay un '{duenio}' abierto al que pertenezca.",
                             ESTRUCTURA_DE.get(duenio.split("/")[0], "general"))
            self.avanzar()
            return True
        if t["tipo"] == "DELIMITADOR" and v in (")", "]", "}"):
            abre = {")": "(", "]": "[", "}": "{"}[v]
            self.aviso_error(t["linea"], f"'{v}' sin su '{abre}' de apertura.")
            self.avanzar()
            return True
        return False

    def saltar_linea(self):
        saltados = []
        while not self.fin_linea():
            saltados.append(self.avanzar())
        return saltados

    def saltar_cabecera(self):
        prof = 0
        while not self.fin_linea():
            if prof <= 0 and (self.es_op(";", "{") or self.es_res("then", "do")):
                break
            if self.es_op("(", "["):
                prof += 1
            elif self.es_op(")", "]"):
                prof -= 1
            self.avanzar()

    def sentencia_segura(self):
        try:
            nodo = self.sentencia()
            if not (self.fin_linea() or self.es_op(";", "}") or self.es_res(*CIERRES_DE_SENTENCIA)):
                t = self.ver()
                previo = self.toks[self.i - 1]
                if t["valor"] in (")", "]"):
                    abre = "(" if t["valor"] == ")" else "["
                    self.error(f"'{t['valor']}' sin su '{abre}' de apertura.")
                self.error(f"instruccion mal formada: se encontro {self.desc(t)} despues de '{previo['valor']}' "
                           f"(falta un operador, una coma, ';' o un salto de linea).")
            return nodo
        except ErrorSintaxisRuby as e:
            self.registrar(e)
            return self.recuperar(e.linea)

    def linea_actual(self):
        """Indices (inicio, fin) de los tokens de la linea donde esta el analizador."""
        ini = self.i
        while ini > 0 and self.toks[ini - 1]["tipo"] != "NUEVA_LINEA":
            ini -= 1
        fin = self.i
        while self.toks[fin]["tipo"] not in ("NUEVA_LINEA", "EOF"):
            fin += 1
        return ini, fin

    def nombres_recuperables(self, ts):
        """Variables que una linea con error pretendia crear; se declaran para no arrastrar el error
        a las lineas siguientes (un solo error no debe provocar una cascada de errores falsos)."""
        nombres = []
        for k, x in enumerate(ts):
            if x["tipo"] != "IDENTIFICADOR" or not (x["valor"][0].islower() or x["valor"][0] == "_"):
                continue
            previo = ts[k - 1] if k else None
            sig = ts[k + 1] if k + 1 < len(ts) else None
            if previo is not None and previo["valor"] in (".", "&."):
                continue
            crea = sig is not None and (sig["valor"] in OPS_ASIGNACION or (sig["tipo"] == "RESERVADA"
                                                                         and sig["valor"] == "in"))
            crea = crea or (previo is not None and previo["valor"] in ("for", "|") and previo["tipo"] != "CADENA")
            if crea and x["valor"] not in nombres:
                nombres.append(x["valor"])
        for nombre in nombres:
            self.declarar(nombre)
        return nombres

    def recuperar(self, linea_error):
        """Tras un error salta al final de la linea; si la linea abria un bloque, lo analiza igual."""
        ini, fin = self.linea_actual()
        ts = self.toks[ini:fin]
        self.i = fin
        abre = None
        if not any(x["tipo"] == "RESERVADA" and x["valor"] == "end" for x in ts):
            for k, x in enumerate(ts):
                if x["tipo"] != "RESERVADA":
                    continue
                if x["valor"] in ("for", "case", "def", "begin", "do"):
                    abre = x
                elif x["valor"] in MODIFICADORES and es_condicion_invertida(ts[:k]):
                    abre = x
        llave = bool(ts) and ts[-1]["valor"] == "{"
        nodo = Nodo("error", linea_error, nombres=self.nombres_recuperables(ts))
        if abre is not None and abre["valor"] == "case":
            self.abrir(abre)
            nodo.cuerpo = [self._cuerpo_case(abre, None)]
        elif abre is not None or llave:
            abre = abre or ts[0]
            self.abrir(abre)
            nodo.cuerpo = self.sentencias(("end",), llave)
            self.cerrar(abre, llave)
        return nodo

    def cabecera(self, funcion, estructura):
        """Analiza la cabecera de una estructura; si falla registra el error y sigue con el cuerpo."""
        try:
            return funcion()
        except ErrorSintaxisRuby as e:
            if e.estructura == "general":
                e.estructura = estructura
            self.registrar(e)
            ini, fin = self.linea_actual()
            nombres = self.nombres_recuperables(self.toks[ini:fin])
            self.saltar_cabecera()
            return Nodo("error", e.linea, nombres=nombres)

    def apertura(self, palabra, correcta):
        """Consume lo que abre el cuerpo (then / do / salto de linea). True si se uso '{' al estilo C."""
        t = self.ver()
        estructura = ESTRUCTURA_DE.get(palabra, "general")
        otra = {"then": "do", "do": "then"}.get(correcta)
        if self.es_op("{"):
            self.avanzar()
            como = f"'{correcta}' o un salto de linea" if correcta else "un salto de linea"
            self.aviso_error(t["linea"], f"en Ruby el '{palabra}' no abre su bloque con '{{' (estilo C): se usa "
                             f"{como} y se cierra con 'end'.", estructura)
            return True
        if correcta and self.es_res(correcta):
            self.avanzar()
        elif otra and self.es_res(otra):
            self.avanzar()
            self.aviso_error(t["linea"], f"el '{palabra}' no usa '{otra}': despues de la cabecera va '{correcta}' "
                             f"o un salto de linea.", estructura)
        elif self.es_op(":") and self.ver(1)["tipo"] in ("NUEVA_LINEA", "EOF"):
            self.avanzar()
            self.aviso_error(t["linea"], f"Ruby no usa ':' para abrir el bloque del '{palabra}' (estilo Python): "
                             f"basta el salto de linea y se cierra con 'end'.", estructura)
        elif not (self.fin_linea() or self.es_op(";")):
            como = f"'{correcta}' (o un salto de linea)" if correcta else "un salto de linea"
            self.aviso_error(t["linea"], f"falta {como} despues de la cabecera del '{palabra}': se encontro "
                             f"{self.desc(t)} en la misma linea.", estructura)
        return False

    def cerrar(self, t, llave=False):
        """Consume el 'end' (o la '}' si se abrio al estilo C) que cierra la estructura abierta por t."""
        self.saltar_separadores()
        palabra = t["valor"]
        estructura = ESTRUCTURA_DE.get(palabra, "general")
        actual = self.abiertos.pop() if self.abiertos else None
        if llave:
            if self.es_op("}") or self.es_res("end"):
                self.avanzar()
            else:
                self.registrar(ErrorSintaxisRuby(t["linea"], f"falta '}}' para cerrar el '{palabra}' (en Ruby "
                               f"se cierra con 'end').", estructura, "falta_end"), True)
            return self.toks[self.i - 1]["linea"]
        if self.es_res("end"):
            fin = self.ver()
            desalineado = (self.usar_sangria and actual is not None
                           and self.col_linea.get(fin["linea"]) == fin["columna"]
                           and actual["col"] > fin["columna"]
                           and any(a["col"] == fin["columna"] for a in self.abiertos))
            if not desalineado:
                self.avanzar()
                return fin["linea"]
        self.registrar(ErrorSintaxisRuby(t["linea"], f"falta 'end' para cerrar el '{palabra}' abierto en la "
                       f"linea {t['linea']}.", estructura, "falta_end"), True)
        return self.toks[self.i - 1]["linea"]

    def sentencia(self):
        t = self.ver()
        sig = self.ver(1)
        if (t["tipo"] == "IDENTIFICADOR" and t["valor"] in TIPOS_DECLARACION and sig["tipo"] == "IDENTIFICADOR"
                and sig["linea"] == t["linea"] and not self.es_local(t["valor"])):
            self.aviso_error(t["linea"], f"tipo de dato no permitido: '{t['valor']} {sig['valor']}'. Ruby no declara "
                             f"tipos (el tipo se infiere del valor): escriba '{sig['valor']} = <valor>'.", "tipos")
            self.avanzar()
            tras = self.ver(1)
            if tras["tipo"] in ("NUEVA_LINEA", "EOF") or tras["valor"] in (";", "["):
                self.avanzar()
                self.declarar(sig["valor"])
                self.saltar_linea()
                return Nodo("decl_c", t["linea"], nombre=sig["valor"])
        if t["tipo"] == "IDENTIFICADOR" and t["valor"] == "switch" and not self.es_local("switch"):
            self.aviso_error(t["linea"], "Ruby no tiene 'switch': la seleccion multiple se escribe "
                             "case <variable> / when <valor> / else / end.", "switch")
            return self._saltar_bloque_c(t)
        nodo = self.expr_sentencia()
        while self.es_res(*MODIFICADORES):
            m = self.avanzar()
            estructura = ESTRUCTURA_DE[m["valor"]]
            if self.fin_de_sentencia():
                self.error(f"falta la condicion despues de '{m['valor']}'.", estructura, m["linea"])
            i0 = self.i
            cond = self.expresion()
            cond.texto = _texto_expr(self.toks[i0:self.i])
            if m["valor"] in ("if", "unless"):
                nodo = Nodo("if", m["linea"], ramas=[(cond, [nodo])], sino=None,
                            negado=m["valor"] == "unless", modificador=True)
            else:
                nodo = Nodo("while", m["linea"], cond=cond, cuerpo=[nodo],
                            negado=m["valor"] == "until", modificador=True)
        return nodo

    def _saltar_bloque_c(self, t):
        """Descarta un bloque escrito con llaves al estilo C (por ejemplo switch (x) { ... })."""
        prof, visto = 0, False
        while self.ver()["tipo"] != "EOF":
            x = self.avanzar()
            if x["valor"] == "{" and x["tipo"] == "DELIMITADOR":
                prof, visto = prof + 1, True
            elif x["valor"] == "}" and x["tipo"] == "DELIMITADOR":
                prof -= 1
                if prof <= 0:
                    break
            elif x["tipo"] == "NUEVA_LINEA" and not visto:
                self.i -= 1
                break
        return Nodo("error", t["linea"])

    def expr_sentencia(self):
        t = self.ver()
        if self.es_res("return", "break", "next"):
            self.avanzar()
            valor = None
            if not self.fin_de_sentencia():
                valores = self.lista_valores()
                valor = valores[0] if len(valores) == 1 else Nodo("arreglo", t["linea"], elementos=valores)
            return Nodo(t["valor"], t["linea"], valor=valor)
        if self.es_res("redo", "retry"):
            self.avanzar()
            return Nodo(t["valor"], t["linea"])
        if self.es_res("alias", "undef", "BEGIN", "END"):
            self.saltar_linea()
            return Nodo("otro", t["linea"])
        nodo = self.expresion()
        if self.es_op(",") and nodo.tipo in ("ident", "indice", "llamada") and self._hay_igual():
            destinos = [nodo]
            while self.es_op(","):
                self.avanzar()
                destinos.append(self.ternario())
            op = self.avanzar()
            if self.fin_de_sentencia():
                self.error("falta el valor despues de '='.", linea=op["linea"])
            valores = self.lista_valores()
            for d in destinos:
                if d.tipo == "ident":
                    self.declarar(d.nombre)
            return Nodo("asignacion_multiple", t["linea"], destinos=destinos, valores=valores)
        return nodo

    def _hay_igual(self):
        k, prof = self.i, 0
        while self.toks[k]["tipo"] not in ("NUEVA_LINEA", "EOF"):
            v = self.toks[k]["valor"]
            if v in ("(", "[", "{"):
                prof += 1
            elif v in (")", "]", "}"):
                prof -= 1
            elif v == "=" and prof == 0 and self.toks[k]["tipo"] == "OPERADOR":
                return True
            k += 1
        return False

    def lista_valores(self):
        valores = [self.argumento()]
        while self.es_op(","):
            c = self.avanzar()
            self.saltar_nl()
            if self.fin_de_sentencia():
                self.error("falta un valor despues de ','.", linea=c["linea"])
            valores.append(self.argumento())
        return valores

    # ---------------------------------------------------------------- estructuras de control
    def condicion(self, palabra):
        if self.fin_linea() or self.es_op(";", "{") or self.es_res("then", "do"):
            forma = {"while": "while x < 5 do", "until": "until x >= 5 do"}.get(palabra, f"{palabra} x == 1")
            self.error(f"falta la condicion despues de '{palabra}'. Forma correcta: {forma}")
        i0 = self.i
        cond = self.expresion()
        cond.texto = _texto_expr(self.toks[i0:self.i])
        return cond

    def p_if(self):
        t = self.avanzar()
        palabra = t["valor"]
        self.abrir(t)
        cond = self.cabecera(lambda: self.condicion(palabra), "if")
        llave = self.apertura(palabra, "then")
        ramas = [(cond, self.sentencias(("elsif", "else", "end"), llave))]
        sino, cerrado_con_llave = None, False
        while True:
            cerrado_con_llave = False
            if llave:
                self.saltar_separadores()
                if self.es_op("}"):
                    self.avanzar()
                else:
                    self.registrar(ErrorSintaxisRuby(t["linea"], f"falta '}}' para cerrar el '{palabra}' (en Ruby "
                                   f"se cierra con 'end').", "if", "falta_end"), True)
                cerrado_con_llave = True
                pos = self.i
                self.saltar_separadores()
                if not self.es_res("elsif", "else"):
                    self.i = pos
                    break
            if self.es_res("elsif"):
                te = self.avanzar()
                if sino is not None:
                    self.aviso_error(te["linea"], "'elsif' despues de 'else': el 'else' debe ser la ultima rama.", "if")
                c = self.cabecera(lambda: self.condicion("elsif"), "if")
                llave = self.apertura("elsif", "then")
                ramas.append((c, self.sentencias(("elsif", "else", "end"), llave)))
            elif self.es_res("else"):
                te = self.avanzar()
                if self.es_res("if") and self.ver()["linea"] == te["linea"]:
                    self.avanzar()
                    self.aviso_error(te["linea"], "en Ruby se escribe 'elsif' (una sola palabra), no 'else if'.", "if")
                    c = self.cabecera(lambda: self.condicion("elsif"), "if")
                    llave = self.apertura("elsif", "then")
                    ramas.append((c, self.sentencias(("elsif", "else", "end"), llave)))
                    continue
                if sino is not None:
                    self.aviso_error(te["linea"], "hay mas de un 'else' en el mismo 'if'.", "if")
                llave = False
                if self.es_op("{"):
                    self.avanzar()
                    llave = True
                sino = self.sentencias(("elsif", "else", "end"), llave)
            else:
                break
        if cerrado_con_llave:
            self.abiertos.pop()
            fin = self.toks[self.i - 1]["linea"]
        else:
            fin = self.cerrar(t)
        return Nodo("if", t["linea"], ramas=ramas, sino=sino, negado=palabra == "unless", linea_fin=fin)

    def p_while(self):
        t = self.avanzar()
        palabra = t["valor"]
        self.abrir(t)
        self.sin_do += 1
        cond = self.cabecera(lambda: self.condicion(palabra), "while")
        self.sin_do -= 1
        llave = self.apertura(palabra, "do")
        cuerpo = self.sentencias(("end",), llave)
        fin = self.cerrar(t, llave)
        return Nodo("while", t["linea"], cond=cond, cuerpo=cuerpo, negado=palabra == "until", linea_fin=fin)

    def p_for(self):
        t = self.avanzar()
        self.abrir(t)

        def cabecera():
            variables = []
            while True:
                v = self.ver()
                if v["tipo"] != "IDENTIFICADOR":
                    self.error(f"se esperaba la variable del ciclo despues de 'for' y se encontro {self.desc(v)}. "
                               f"Forma correcta: for x in 0...5 do", "for")
                self.avanzar()
                variables.append(v["valor"])
                self.declarar(v["valor"])
                if self.es_op(","):
                    self.avanzar()
                    continue
                break
            if not self.es_res("in"):
                self.error(f"se esperaba 'in' despues de la variable '{variables[-1]}' del 'for' y se encontro "
                           f"{self.desc(self.ver())}. Forma correcta: for {variables[-1]} in 0...5 do", "for")
            self.avanzar()
            if self.fin_linea() or self.es_res("do") or self.es_op(";", "{"):
                self.error("falta el rango o la coleccion despues de 'in'. Forma correcta: for x in 0...5 do", "for")
            i0 = self.i
            iterable = self.expresion()
            iterable.texto = _texto_expr(self.toks[i0:self.i])
            return variables, iterable

        self.sin_do += 1
        r = self.cabecera(cabecera, "for")
        self.sin_do -= 1
        variables, iterable = (list(r.nombres or [])[:1], r) if isinstance(r, Nodo) else r
        llave = self.apertura("for", "do")
        cuerpo = self.sentencias(("end",), llave)
        fin = self.cerrar(t, llave)
        return Nodo("for", t["linea"], vars=variables, iterable=iterable, cuerpo=cuerpo, linea_fin=fin)

    def lista_when(self):
        if self.fin_linea() or self.es_res("then") or self.es_op(";"):
            self.error("falta el valor despues de 'when'. Forma correcta: when <valor>", "switch")
        valores = [self.argumento()]
        while self.es_op(","):
            c = self.avanzar()
            self.saltar_nl()
            if self.fin_linea() or self.es_res("then"):
                self.error("falta un valor despues de la coma en el 'when'.", "switch", c["linea"])
            valores.append(self.argumento())
        return valores

    def p_case(self):
        t = self.avanzar()
        self.abrir(t)
        sujeto = None
        if not (self.fin_linea() or self.es_res("when") or self.es_op(";")):
            def expr():
                i0 = self.i
                e = self.expresion()
                e.texto = _texto_expr(self.toks[i0:self.i])
                return e
            sujeto = self.cabecera(expr, "switch")
            if not (self.fin_linea() or self.es_res("when") or self.es_op(";")):
                self.aviso_error(self.ver()["linea"], f"se esperaba un salto de linea despues de la variable del "
                                 f"'case' y se encontro {self.desc(self.ver())}.", "switch")
                self.saltar_linea()
        return self._cuerpo_case(t, sujeto)

    def _cuerpo_case(self, t, sujeto):
        antes = self.sentencias(("when", "else", "end"))
        if antes:
            self.aviso_error(antes[0].linea, "se esperaba 'when' despues de 'case': las instrucciones deben ir "
                             "dentro de una clausula 'when' o 'else'.", "switch")
        whens, sino = [], None
        while True:
            if self.es_res("when"):
                tw = self.avanzar()
                if sino is not None:
                    self.aviso_error(tw["linea"], "'when' despues de 'else': el 'else' debe ser la ultima clausula.",
                                     "switch")
                valores = self.cabecera(self.lista_when, "switch")
                if isinstance(valores, Nodo):
                    valores = [valores]
                if self.es_res("then"):
                    self.avanzar()
                elif self.es_op(":") and self.ver(1)["tipo"] in ("NUEVA_LINEA", "EOF"):
                    self.avanzar()
                    self.aviso_error(tw["linea"], "el 'when' no lleva ':' (estilo C): se usa 'then' o un salto "
                                     "de linea.", "switch")
                elif not (self.fin_linea() or self.es_op(";")):
                    self.aviso_error(tw["linea"], f"falta 'then' (o un salto de linea) despues del valor del 'when': "
                                     f"se encontro {self.desc(self.ver())}.", "switch")
                cuerpo = self.sentencias(("when", "else", "end"))
                whens.append(Nodo("when", tw["linea"], valores=valores, cuerpo=cuerpo))
            elif self.es_res("else"):
                te = self.avanzar()
                if sino is not None:
                    self.aviso_error(te["linea"], "hay mas de un 'else' en el mismo 'case'.", "switch")
                sino = self.sentencias(("when", "else", "end"))
            else:
                break
        fin = self.cerrar(t)
        return Nodo("case", t["linea"], sujeto=sujeto, whens=whens, sino=sino, linea_fin=fin)

    def p_begin(self):
        t = self.avanzar()
        self.abrir(t)
        partes = ("rescue", "ensure", "else", "end")
        cuerpo = self.sentencias(partes)
        rescates, sino, asegurar = self._rescates(partes)
        fin = self.cerrar(t)
        ultimo = self.toks[self.i - 1]
        if self.es_res("while", "until") and self.ver()["linea"] == ultimo["linea"] and ultimo["valor"] == "end":
            tw = self.avanzar()
            if self.fin_de_sentencia():
                self.aviso_error(tw["linea"], f"falta la condicion despues de 'end {tw['valor']}' (do-while). "
                                 f"Forma correcta: end {tw['valor']} x < 5", "do-while")
                cond = Nodo("error", tw["linea"])
            else:
                def expr():
                    i0 = self.i
                    e = self.expresion()
                    e.texto = _texto_expr(self.toks[i0:self.i])
                    return e
                cond = self.cabecera(expr, "do-while")
                if isinstance(cond, Nodo) and cond.tipo == "error":
                    self.saltar_linea()
            return Nodo("do_while", t["linea"], cuerpo=cuerpo, cond=cond, negado=tw["valor"] == "until",
                        linea_fin=tw["linea"])
        return Nodo("begin", t["linea"], cuerpo=cuerpo, rescates=rescates, sino=sino, asegurar=asegurar,
                    linea_fin=fin)

    def _rescates(self, partes):
        rescates, sino, asegurar = [], None, None
        while True:
            if self.es_res("rescue"):
                tr = self.avanzar()
                variable = None
                while not (self.fin_linea() or self.es_res("then") or self.es_op(";")):
                    x = self.avanzar()
                    if x["valor"] == "=>" and self.ver()["tipo"] == "IDENTIFICADOR":
                        variable = self.ver()["valor"]
                        self.declarar(variable)
                if self.es_res("then"):
                    self.avanzar()
                rescates.append(Nodo("rescate", tr["linea"], variable=variable, cuerpo=self.sentencias(partes)))
            elif self.es_res("else"):
                self.avanzar()
                sino = self.sentencias(partes)
            elif self.es_res("ensure"):
                self.avanzar()
                asegurar = self.sentencias(partes)
            else:
                return rescates, sino, asegurar

    def p_do_c(self):
        t = self.avanzar()
        self.aviso_error(t["linea"], "Ruby no tiene el 'do { ... } while (condicion)' de C: el do-while se escribe "
                         "begin ... end while <condicion>.", "do-while")
        llave = False
        if self.es_op("{"):
            self.avanzar()
            llave = True
        self.abrir(t)
        cuerpo = self.sentencias(("end",), llave)
        self.saltar_separadores()
        if self.es_op("}") or self.es_res("end"):
            self.avanzar()
        self.abiertos.pop()
        cond, negado = Nodo("error", t["linea"]), False
        if self.es_res("while", "until"):
            tw = self.avanzar()
            negado = tw["valor"] == "until"
            if not self.fin_de_sentencia():
                def expr():
                    i0 = self.i
                    e = self.expresion()
                    e.texto = _texto_expr(self.toks[i0:self.i])
                    return e
                cond = self.cabecera(expr, "do-while")
        return Nodo("do_while", t["linea"], cuerpo=cuerpo, cond=cond, negado=negado,
                    linea_fin=self.toks[self.i - 1]["linea"])

    # ---------------------------------------------------------------- metodos y clases
    def parametros(self, cierre, nombre_metodo):
        params, vistos = [], set()
        while True:
            self.saltar_nl() if cierre else None
            if cierre and self.es_op(cierre):
                break
            clase = "normal"
            if self.es_op("*", "**", "&"):
                clase = {"*": "resto", "**": "claves", "&": "bloque"}[self.avanzar()["valor"]]
            p = self.ver()
            if p["tipo"] == "IDENTIFICADOR" and p["valor"] in TIPOS_DECLARACION and self.ver(1)["tipo"] == "IDENTIFICADOR":
                self.aviso_error(p["linea"], f"Ruby no declara tipos en los parametros ('{p['valor']} "
                                 f"{self.ver(1)['valor']}'): escriba solo '{self.ver(1)['valor']}'.", "metodo")
                self.avanzar()
                p = self.ver()
            if p["tipo"] != "IDENTIFICADOR" or p["valor"][0] in "@$" or p["valor"][0].isupper() or p["valor"][0].isdigit():
                que = "la palabra reservada" if p["tipo"] == "RESERVADA" else "el valor"
                if p["tipo"] in ("NUEVA_LINEA", "EOF") or p["valor"] in (")", ","):
                    self.error(f"falta el nombre de un parametro en la definicion de '{nombre_metodo}' "
                               f"(se encontro {self.desc(p)}).", "metodo")
                self.error(f"parametro no valido en '{nombre_metodo}': se esperaba un identificador en minusculas "
                           f"y se encontro {que} '{p['valor']}'.", "metodo")
            self.avanzar()
            if p["valor"] in vistos:
                self.aviso_error(p["linea"], f"parametro duplicado '{p['valor']}' en el metodo '{nombre_metodo}' "
                                 f"(Ruby: duplicated argument name).", "metodo")
            vistos.add(p["valor"])
            defecto = None
            if self.es_op("="):
                op = self.avanzar()
                if self.fin_de_sentencia() or self.es_op(","):
                    self.error(f"falta el valor por defecto del parametro '{p['valor']}' despues de '='.",
                               "metodo", op["linea"])
                defecto = self.ternario()
            elif self.es_op(":") and self.pegados(p, self.ver()):
                self.avanzar()
                clase = "clave"
                if not (self.es_op(",") or (cierre and self.es_op(cierre)) or self.fin_linea()):
                    defecto = self.ternario()
            params.append({"nombre": p["valor"], "clase": clase, "defecto": defecto})
            if self.es_op(","):
                c = self.avanzar()
                if cierre:
                    self.saltar_nl()
                if (cierre and self.es_op(cierre)) or self.fin_linea():
                    self.error(f"falta un parametro despues de ',' en la definicion de '{nombre_metodo}'.",
                               "metodo", c["linea"])
                continue
            if self.ver()["tipo"] == "IDENTIFICADOR" and self.ver()["linea"] == p["linea"]:
                self.error(f"falta ',' entre los parametros '{p['valor']}' y '{self.ver()['valor']}' "
                           f"del metodo '{nombre_metodo}'.", "metodo")
            break
        return params

    def _def_con_error(self, pos_def):
        """Rescata nombre y parametros de una cabecera 'def' mal escrita para seguir analizando."""
        nombre, params, k = None, [], pos_def + 1
        while self.toks[k]["tipo"] not in ("NUEVA_LINEA", "EOF"):
            x = self.toks[k]
            k += 1
            if x["tipo"] != "IDENTIFICADOR" or x["valor"] in TIPOS_DECLARACION or not x["valor"][0].isalpha():
                continue
            if nombre is None and not params and self.toks[k - 2]["valor"] in ("def",) + tuple(TIPOS_DECLARACION):
                nombre = x["valor"]
            elif x["valor"] not in [p["nombre"] for p in params]:
                params.append({"nombre": x["valor"], "clase": "normal", "defecto": None})
        return nombre, params

    def p_def(self):
        t = self.avanzar()
        pos_def = self.i - 1
        self.abrir(t)

        def cabecera():
            n = self.ver()
            if self.fin_linea() or self.es_op("(", ";"):
                self.error("falta el nombre del metodo despues de 'def'. Forma correcta: def nombre(parametros)",
                           "metodo")
            if n["tipo"] == "IDENTIFICADOR" and n["valor"] in TIPOS_DECLARACION and self.ver(1)["tipo"] == "IDENTIFICADOR":
                self.aviso_error(n["linea"], f"Ruby no declara el tipo de retorno del metodo ('def {n['valor']} "
                                 f"{self.ver(1)['valor']}'): escriba 'def {self.ver(1)['valor']}'.", "metodo")
                self.avanzar()
                n = self.ver()
            if n["tipo"] == "RESERVADA" and n["valor"] != "self":
                self.error(f"'{n['valor']}' es una palabra reservada y no puede ser el nombre de un metodo.", "metodo")
            if n["tipo"] != "IDENTIFICADOR" and not (n["tipo"] == "RESERVADA" and n["valor"] == "self"):
                self.error(f"nombre de metodo no valido: se esperaba un identificador despues de 'def' y se "
                           f"encontro {self.desc(n)}.", "metodo")
            if n["valor"][0].isdigit():
                self.error(f"nombre de metodo no valido '{n['valor']}': no puede iniciar con un digito.", "metodo")
            self.avanzar()
            nombre = n["valor"]
            if self.es_op(".") and self.ver(1)["tipo"] in ("IDENTIFICADOR", "RESERVADA"):
                self.avanzar()
                nombre = self.avanzar()["valor"]
            if self.es_op("=") and self.pegados(self.toks[self.i - 1], self.ver()) and self.ver(1)["valor"] == "(":
                self.avanzar()
                nombre += "="
            params, con_parentesis = [], False
            if self.es_op("("):
                abre = self.avanzar()
                con_parentesis = True
                params = self.parametros(")", nombre)
                if not self.es_op(")"):
                    self.error(f"falta ')' para cerrar los parametros del metodo '{nombre}'.", "metodo", abre["linea"])
                self.avanzar()
            elif not (self.fin_linea() or self.es_op(";", "{", ":", "=")):
                params = self.parametros(None, nombre)
            return nombre, params, con_parentesis

        self.locales.append(set())
        r = self.cabecera(cabecera, "metodo")
        con_error = isinstance(r, Nodo)
        nombre, params, con_par = (self._def_con_error(pos_def) + (True,)) if con_error else r
        for p in params:
            self.declarar(p["nombre"])
        sin_do, self.sin_do = self.sin_do, 0
        if self.es_op("=") and nombre:
            self.avanzar()
            cuerpo = [self.sentencia_segura()]
            self.abiertos.pop()
            fin = self.toks[self.i - 1]["linea"]
        else:
            llave = self.apertura("def", None)
            partes = ("rescue", "ensure", "end")
            cuerpo = self.sentencias(partes, llave)
            if not llave:
                rescates, _, asegurar = self._rescates(("rescue", "ensure", "else", "end"))
                for r2 in rescates:
                    cuerpo = cuerpo + [r2]
                if asegurar:
                    cuerpo = cuerpo + asegurar
            fin = self.cerrar(t, llave)
        self.sin_do = sin_do
        self.locales.pop()
        return Nodo("def", t["linea"], nombre=nombre, params=params, cuerpo=cuerpo, con_parentesis=con_par,
                    linea_fin=fin, con_error=con_error)

    def p_clase(self):
        t = self.avanzar()
        self.abrir(t)
        nombre = None
        que = "la clase" if t["valor"] == "class" else "el modulo"
        if self.es_op("<<"):
            self.saltar_linea()
        else:
            n = self.ver()
            if n["tipo"] == "IDENTIFICADOR":
                self.avanzar()
                nombre = n["valor"]
                if not nombre[0].isupper():
                    self.aviso_error(n["linea"], f"el nombre de {que} '{nombre}' debe iniciar con mayuscula "
                                     f"(es una constante).")
            else:
                self.aviso_error(t["linea"], f"falta el nombre de {que} despues de '{t['valor']}'.")
            self.saltar_linea()
        self.locales.append(set())
        cuerpo = self.sentencias(("end",))
        self.locales.pop()
        fin = self.cerrar(t)
        return Nodo("clase", t["linea"], nombre=nombre, cuerpo=cuerpo, modulo=t["valor"] == "module", linea_fin=fin)

    # ---------------------------------------------------------------- expresiones
    def expresion(self):
        izq = self.expr_not()
        while self.es_res("and", "or"):
            op = self.avanzar()
            self.requiere_valor(op)
            der = self.expr_not()
            izq = Nodo("logico", op["linea"], op="&&" if op["valor"] == "and" else "||", izq=izq, der=der)
        return izq

    def expr_not(self):
        if self.es_res("not"):
            t = self.avanzar()
            self.requiere_valor(t)
            return Nodo("unario", t["linea"], op="!", valor=self.expr_not())
        return self.asignacion()

    def asignacion(self):
        izq = self.ternario()
        if self.es_op(*OPS_ASIGNACION):
            op = self.avanzar()
            atributo = izq.tipo == "llamada" and izq.receptor is not None and not izq.args and not izq.bloque
            if izq.tipo not in ("ident", "indice") and not atributo:
                self.error(f"asignacion no valida: a la izquierda de '{op['valor']}' debe ir una variable "
                           f"(no un valor ni una operacion).", linea=op["linea"])
            if self.fin_linea() or self.es_op(";", ")", "]", "}") or self.es_res(*CIERRES_DE_SENTENCIA, "then", "do"):
                self.error(f"asignacion incompleta: falta el valor despues de '{op['valor']}'.", linea=op["linea"])
            der = self.asignacion()
            if izq.tipo == "ident":
                self.declarar(izq.nombre)
            return Nodo("asignacion", op["linea"], destino=izq, op=op["valor"], valor=der)
        return izq

    def ternario(self):
        cond = self.rango()
        if self.es_op("?"):
            t = self.avanzar()
            self.requiere_valor(t)
            si = self.ternario()
            self.saltar_nl() if self.ver(1)["valor"] == ":" and self.fin_linea() else None
            if not self.es_op(":"):
                self.error("operador ternario incompleto: falta ':' (forma: condicion ? valor_si : valor_no).",
                           linea=t["linea"])
            dp = self.avanzar()
            self.requiere_valor(dp)
            no = self.ternario()
            return Nodo("ternario", t["linea"], cond=cond, si=si, no=no)
        return cond

    def rango(self):
        izq = self.binario(0)
        if self.es_op("..", "..."):
            op = self.avanzar()
            if self.fin_de_sentencia():
                self.error(f"rango incompleto: falta el limite final despues de '{op['valor']}'.", linea=op["linea"])
            der = self.binario(0)
            return Nodo("rango", op["linea"], ini=izq, fin=der, excl=op["valor"] == "...")
        return izq

    def binario(self, nivel):
        if nivel == len(NIVELES_BINARIOS):
            return self.unario()
        izq = self.binario(nivel + 1)
        while self.es_op(*NIVELES_BINARIOS[nivel]):
            op = self.avanzar()
            self.requiere_valor(op)
            der = self.binario(nivel + 1)
            tipo = "logico" if op["valor"] in ("&&", "||") else "binario"
            izq = Nodo(tipo, op["linea"], op=op["valor"], izq=izq, der=der)
        return izq

    def unario(self):
        if self.es_op("!", "-", "+", "~"):
            t = self.avanzar()
            self.requiere_valor(t)
            return Nodo("unario", t["linea"], op=t["valor"], valor=self.unario())
        if self.es_op("&", "*", "**") and self.ver(1)["tipo"] in ("IDENTIFICADOR", "SIMBOLO", "DELIMITADOR"):
            t = self.avanzar()
            return Nodo("splat", t["linea"], valor=self.unario())
        base = self.postfijo()
        if self.es_op("**"):
            op = self.avanzar()
            self.requiere_valor(op)
            return Nodo("binario", op["linea"], op="**", izq=base, der=self.unario())
        return base

    def puede_iniciar_argumento(self, previo):
        """Decide si lo que sigue a un nombre de metodo es su primer argumento (llamada sin parentesis)."""
        t = self.ver()
        if t["linea"] != previo["linea"] or self.pegados(previo, t):
            return False
        if t["tipo"] in ("NUMERO", "CADENA", "SIMBOLO", "IDENTIFICADOR", "LISTA_W"):
            return True
        if t["tipo"] == "RESERVADA":
            return t["valor"] in ("true", "false", "nil", "self", "not", "defined?", "__FILE__", "__LINE__")
        if t["valor"] in ("[", "(", "->"):
            return True
        if t["valor"] in ("-", "+", "*", "&", "!", "::", "~", "**"):
            sig = self.ver(1)
            return self.pegados(t, sig) and sig["tipo"] not in ("NUEVA_LINEA", "EOF")
        return False

    def argumentos_comando(self, nombre_tok):
        t = self.ver()
        if t["valor"] in ("-", "+", "*", "&") and t["tipo"] == "OPERADOR" and self.ver(1)["tipo"] != "NUMERO":
            self.h.advertencia(
                t["linea"],
                f"ambiguedad: '{nombre_tok['valor']} {t['valor']}{self.ver(1)['valor']}' se interpreta como una "
                f"llamada con argumento ({nombre_tok['valor']}({t['valor']}{self.ver(1)['valor']})) y no como una "
                f"operacion; use parentesis o deje un espacio despues de '{t['valor']}'.")
        return self.lista_valores()

    def argumentos_parentesis(self, nombre):
        abre = self.avanzar()
        sin_do, self.sin_do = self.sin_do, 0
        try:
            args = []
            self.saltar_nl()
            while not self.es_op(")"):
                if self.es_op(","):
                    self.error(f"falta un argumento antes de ',' en la llamada a '{nombre}'.", "metodo")
                if self.ver()["tipo"] == "EOF" or self.es_res(*CIERRES_DE_SENTENCIA):
                    self.error(f"falta ')' para cerrar los argumentos de '{nombre}'.", "metodo", abre["linea"])
                args.append(self.argumento())
                pos = self.i
                self.saltar_nl()
                if self.es_op(","):
                    self.avanzar()
                    self.saltar_nl()
                    continue
                if not self.es_op(")"):
                    sig = self.ver()
                    self.i = pos
                    if sig["linea"] == abre["linea"] and sig["tipo"] in ("NUMERO", "CADENA", "IDENTIFICADOR", "SIMBOLO"):
                        self.error(f"falta ',' entre los argumentos de '{nombre}' (antes de {self.desc(sig)}).",
                                   "metodo", abre["linea"])
                    self.error(f"falta ')' para cerrar los argumentos de '{nombre}'.", "metodo", abre["linea"])
            self.avanzar()
            return args
        finally:
            self.sin_do = sin_do

    def argumento(self):
        t = self.ver()
        sig = self.ver(1)
        if t["tipo"] in ("IDENTIFICADOR", "CADENA") and sig["valor"] == ":" and sig["tipo"] == "OPERADOR" \
                and self.pegados(t, sig) and self.ver(2)["linea"] == t["linea"] and self.ver(2)["tipo"] != "NUEVA_LINEA":
            self.avanzar()
            self.avanzar()
            return Nodo("par", t["linea"], clave=Nodo("simbolo", t["linea"], valor=":" + t["valor"].strip("\"'")),
                        valor=self.expr_not())
        valor = self.expr_not()
        if self.es_op("=>"):
            op = self.avanzar()
            self.requiere_valor(op)
            return Nodo("par", t["linea"], clave=valor, valor=self.expr_not())
        return valor

    def bloque_opcional(self):
        t = self.ver()
        if self.es_res("do") and not self.sin_do:
            self.avanzar()
            self.abrir(t)
            params = self.parametros_bloque()
            sin_do, self.sin_do = self.sin_do, 0
            cuerpo = self.sentencias(("end",))
            self.sin_do = sin_do
            fin = self.cerrar(t)
            return Nodo("bloque", t["linea"], params=params, cuerpo=cuerpo, linea_fin=fin)
        if self.es_op("{") and t["linea"] == self.toks[self.i - 1]["linea"]:
            self.avanzar()
            params = self.parametros_bloque()
            sin_do, self.sin_do = self.sin_do, 0
            cuerpo = self.sentencias((), True)
            self.sin_do = sin_do
            if not self.es_op("}"):
                self.error("falta '}' para cerrar el bloque abierto con '{'.", linea=t["linea"])
            fin = self.avanzar()["linea"]
            return Nodo("bloque", t["linea"], params=params, cuerpo=cuerpo, linea_fin=fin, llaves=True)
        return None

    def parametros_bloque(self):
        params = []
        if self.es_op("||"):
            self.avanzar()
            return params
        if not self.es_op("|"):
            return params
        abre = self.avanzar()
        while not self.es_op("|"):
            t = self.ver()
            if t["valor"] in ("(", ")", ",", "*", "&") and t["tipo"] != "CADENA":
                self.avanzar()
                continue
            if t["tipo"] != "IDENTIFICADOR":
                self.error("falta '|' para cerrar los parametros del bloque (forma: do |x| ... end).",
                           linea=abre["linea"])
            self.avanzar()
            params.append(t["valor"])
            self.declarar(t["valor"])
        self.avanzar()
        return params

    def postfijo(self):
        nodo = self.primario()
        while True:
            t = self.ver()
            previo = self.toks[self.i - 1]
            if self.es_op(".", "&."):
                self.avanzar()
                n = self.ver()
                if n["tipo"] not in ("IDENTIFICADOR", "RESERVADA"):
                    self.error(f"falta el nombre del metodo despues de '.': se encontro {self.desc(n)}.",
                               linea=t["linea"])
                self.avanzar()
                args, par = [], False
                if self.es_op("(") and self.pegados(n, self.ver()):
                    args, par = self.argumentos_parentesis(n["valor"]), True
                elif self.puede_iniciar_argumento(n):
                    args = self.argumentos_comando(n)
                bloque = self.bloque_opcional()
                nodo = Nodo("llamada", n["linea"], receptor=nodo, nombre=n["valor"], args=args, bloque=bloque, par=par)
            elif self.es_op("::") and self.ver(1)["tipo"] == "IDENTIFICADOR":
                self.avanzar()
                n = self.avanzar()
                if n["valor"][0].isupper() and not (self.es_op("(") and self.pegados(n, self.ver())):
                    nodo = Nodo("ident", n["linea"], nombre=n["valor"], calificado=True)
                else:
                    args = self.argumentos_parentesis(n["valor"]) if self.es_op("(") else []
                    nodo = Nodo("llamada", n["linea"], receptor=nodo, nombre=n["valor"], args=args, par=True)
            elif self.es_op("[") and t["linea"] == previo["linea"]:
                self.avanzar()
                sin_do, self.sin_do = self.sin_do, 0
                try:
                    self.saltar_nl()
                    if self.es_op("]"):
                        self.error("falta el indice dentro de los corchetes '[ ]'.", "arreglo")
                    indice = self.expresion()
                    largo = None
                    if self.es_op(","):
                        self.avanzar()
                        largo = self.expresion()
                    if not self.es_op("]"):
                        self.error(f"falta ']' para cerrar el indice del arreglo (se encontro "
                                   f"{self.desc(self.ver())}).", "arreglo", t["linea"])
                    self.avanzar()
                finally:
                    self.sin_do = sin_do
                nodo = Nodo("indice", t["linea"], base=nodo, indice=indice, largo=largo)
            else:
                return nodo

    def primario(self):
        t = self.ver()
        tipo, v = t["tipo"], t["valor"]
        if tipo == "NUMERO":
            self.avanzar()
            return Nodo("numero", t["linea"], valor=v)
        if tipo == "CADENA":
            self.avanzar()
            return Nodo("cadena", t["linea"], valor=v, interp=self._interpolaciones(t))
        if tipo == "SIMBOLO":
            self.avanzar()
            return Nodo("simbolo", t["linea"], valor=v)
        if tipo == "LISTA_W":
            self.avanzar()
            return Nodo("arreglo", t["linea"],
                        elementos=[Nodo("cadena", t["linea"], valor=f'"{x}"', interp=[]) for x in v[3:-1].split()])
        if tipo == "IDENTIFICADOR":
            return self.p_identificador()
        if tipo == "RESERVADA":
            return self.p_reservada()
        if v == "(":
            self.avanzar()
            sin_do, self.sin_do = self.sin_do, 0
            try:
                self.saltar_nl()
                if self.es_op(")"):
                    self.avanzar()
                    return Nodo("nil", t["linea"])
                e = self.expresion()
                pos = self.i
                self.saltar_nl()
                if not self.es_op(")"):
                    self.i = pos
                    self.error(f"falta ')' para cerrar el parentesis abierto (se encontro {self.desc(self.ver())}).",
                               linea=t["linea"])
                self.avanzar()
            finally:
                self.sin_do = sin_do
            return Nodo("paren", t["linea"], expr=e)
        if v == "[":
            return self.p_arreglo()
        if v == "{":
            return self.p_hash()
        if v == "->":
            self.avanzar()
            self.locales.append(set(self.locales[-1]))
            params = []
            if self.es_op("("):
                self.avanzar()
                params = [p["nombre"] for p in self.parametros(")", "lambda")]
                if not self.es_op(")"):
                    self.error("falta ')' en los parametros de la lambda.")
                self.avanzar()
                for p in params:
                    self.declarar(p)
            bloque = self.bloque_opcional()
            self.locales.pop()
            if bloque is None:
                self.error("lambda incompleta: falta el bloque { ... } despues de '->'.", linea=t["linea"])
            return Nodo("lambda", t["linea"], params=params + (bloque.params or []), cuerpo=bloque.cuerpo)
        if v == "::" and self.ver(1)["tipo"] == "IDENTIFICADOR":
            self.avanzar()
            return self.p_identificador()
        if v in (")", "]", "}"):
            abre = {")": "(", "]": "[", "}": "{"}[v]
            self.error(f"'{v}' sin su '{abre}' de apertura (o falta un valor antes de '{v}').")
        if tipo in ("NUEVA_LINEA", "EOF"):
            previo = self.toks[self.i - 1] if self.i else t
            self.error(f"expresion incompleta: falta un valor despues de '{previo['valor']}'.", linea=previo["linea"])
        self.error(f"se esperaba un valor (numero, cadena, variable o llamada) y se encontro {self.desc(t)}.")

    def _interpolaciones(self, t):
        v = t["valor"]
        if not v.startswith('"') or "#{" not in v:
            return []
        nodos, pos = [], 0
        while True:
            ini = v.find("#{", pos)
            if ini == -1:
                break
            fin = v.find("}", ini)
            if fin == -1:
                self.error("interpolacion sin cerrar: falta '}' despues de '#{' dentro de la cadena.", "tipos")
            interior = v[ini + 2:fin]
            pos = fin + 1
            toks, errores = tokenizar_ruby(interior)
            toks = [dict(x, linea=t["linea"]) for x in toks if x["tipo"] != "NUEVA_LINEA"]
            if errores or not toks:
                self.error(f"interpolacion no valida '#{{{interior}}}' dentro de la cadena.", "tipos")
            sub = ParserRuby(toks, ErrorHandler(), locales=self.locales[-1])
            try:
                e = sub.expresion()
                if sub.ver()["tipo"] != "EOF":
                    raise ErrorSintaxisRuby(t["linea"], "")
            except ErrorSintaxisRuby:
                self.error(f"interpolacion no valida '#{{{interior}}}' dentro de la cadena: no es una expresion "
                           f"correcta.", "tipos")
            e.texto = interior.strip()
            nodos.append(e)
        return nodos

    def p_identificador(self):
        t = self.avanzar()
        nombre = t["valor"]
        if nombre[0] in "@$":
            return Nodo("ident", t["linea"], nombre=nombre)
        if self.es_op("(") and self.pegados(t, self.ver()):
            args = self.argumentos_parentesis(nombre)
            return Nodo("llamada", t["linea"], receptor=None, nombre=nombre, args=args, par=True,
                        bloque=self.bloque_opcional())
        if nombre[0].isupper() and nombre.lower() in FUNCIONES_RUBY and nombre not in FUNCIONES_RUBY \
                and self.puede_iniciar_argumento(t):
            self.error(f"'{nombre}' no existe: Ruby distingue mayusculas y minusculas, ¿quiso escribir "
                       f"'{nombre.lower()}'?", linea=t["linea"])
        if self.es_local(nombre) or nombre[0].isupper():
            return Nodo("ident", t["linea"], nombre=nombre)
        if self.puede_iniciar_argumento(t):
            args = self.argumentos_comando(t)
            return Nodo("llamada", t["linea"], receptor=None, nombre=nombre, args=args, par=False,
                        bloque=self.bloque_opcional())
        bloque = self.bloque_opcional()
        if bloque is not None:
            return Nodo("llamada", t["linea"], receptor=None, nombre=nombre, args=[], par=False, bloque=bloque)
        return Nodo("ident", t["linea"], nombre=nombre)

    def p_reservada(self):
        t = self.ver()
        v = t["valor"]
        if v in ("true", "false"):
            self.avanzar()
            return Nodo("bool", t["linea"], valor=v == "true")
        if v == "nil":
            self.avanzar()
            return Nodo("nil", t["linea"])
        if v == "self":
            self.avanzar()
            return Nodo("self", t["linea"])
        if v in ("if", "unless"):
            return self.p_if()
        if v in ("while", "until"):
            return self.p_while()
        if v == "for":
            return self.p_for()
        if v == "case":
            return self.p_case()
        if v == "begin":
            return self.p_begin()
        if v == "def":
            return self.p_def()
        if v in ("class", "module"):
            return self.p_clase()
        if v == "do":
            return self.p_do_c()
        if v in ("yield", "super"):
            self.avanzar()
            args = []
            if self.es_op("(") and self.pegados(t, self.ver()):
                args = self.argumentos_parentesis(v)
            elif self.puede_iniciar_argumento(t):
                args = self.lista_valores()
            return Nodo("llamada", t["linea"], receptor=None, nombre=v, args=args, par=True,
                        bloque=self.bloque_opcional(), interna=True)
        if v == "defined?":
            self.avanzar()
            con_par = self.es_op("(")
            if con_par:
                self.avanzar()
            while not (self.fin_linea() or (con_par and self.es_op(")"))):
                self.avanzar()
            if con_par and self.es_op(")"):
                self.avanzar()
            return Nodo("defined", t["linea"])
        if v == "__LINE__":
            self.avanzar()
            return Nodo("numero", t["linea"], valor=str(t["linea"]))
        if v in ("__FILE__", "__ENCODING__"):
            self.avanzar()
            return Nodo("cadena", t["linea"], valor='"archivo.rb"', interp=[])
        if v in ("return", "break", "next"):
            return self.expr_sentencia()
        previo = self.toks[self.i - 1] if self.i else None
        if previo is not None and previo["tipo"] == "OPERADOR" and previo["linea"] == t["linea"]:
            self.error(f"se esperaba un valor despues de '{previo['valor']}' y se encontro la palabra reservada '{v}'.")
        self.error(f"palabra reservada '{v}' fuera de lugar: aqui se esperaba una instruccion o un valor.")

    def p_arreglo(self):
        t = self.avanzar()
        sin_do, self.sin_do = self.sin_do, 0
        try:
            elementos = []
            self.saltar_nl()
            while not self.es_op("]"):
                if self.es_op(","):
                    self.error("coma sobrante en el arreglo: falta un elemento antes de ','.", "arreglo")
                if self.ver()["tipo"] == "EOF" or self.es_res(*CIERRES_DE_SENTENCIA):
                    self.error(f"falta ']' para cerrar el arreglo abierto en la linea {t['linea']}.",
                               "arreglo", t["linea"])
                elementos.append(self.argumento())
                pos = self.i
                self.saltar_nl()
                if self.es_op(","):
                    self.avanzar()
                    self.saltar_nl()
                    continue
                if not self.es_op("]"):
                    sig = self.ver()
                    self.i = pos
                    if sig["linea"] == self.toks[pos - 1]["linea"] and (
                            sig["tipo"] in ("NUMERO", "CADENA", "IDENTIFICADOR", "SIMBOLO") or sig["valor"] == "["):
                        self.error(f"falta ',' entre los elementos del arreglo (antes de {self.desc(sig)}).",
                                   "arreglo", sig["linea"])
                    self.error(f"falta ']' para cerrar el arreglo abierto en la linea {t['linea']}.",
                               "arreglo", t["linea"])
            self.avanzar()
        finally:
            self.sin_do = sin_do
        return Nodo("arreglo", t["linea"], elementos=elementos)

    def p_hash(self):
        t = self.avanzar()
        sin_do, self.sin_do = self.sin_do, 0
        try:
            pares = []
            self.saltar_nl()
            while not self.es_op("}"):
                if self.ver()["tipo"] == "EOF":
                    self.error("falta '}' para cerrar el hash.", linea=t["linea"])
                e = self.argumento()
                if e.tipo != "par":
                    self.error("las llaves { } son para hashes (clave => valor): un arreglo se escribe con "
                               "corchetes, por ejemplo [1, 2, 3].", "arreglo", t["linea"])
                pares.append((e.clave, e.valor))
                pos = self.i
                self.saltar_nl()
                if self.es_op(","):
                    self.avanzar()
                    self.saltar_nl()
                    continue
                if not self.es_op("}"):
                    self.i = pos
                    self.error("falta '}' para cerrar el hash (o falta ',' entre sus elementos).", linea=t["linea"])
            self.avanzar()
        finally:
            self.sin_do = sin_do
        return Nodo("hash", t["linea"], pares=pares)


# =====================================================================================
#  ANALISIS SEMANTICO GENERAL (sobre el AST)
#  Tabla de simbolos, tipos de datos, ambiguedades, arreglos y metodos.
# =====================================================================================

NOMBRE_TIPO = {"int": "Integer", "double": "Float", "str": "String", "bool": "Boolean (true/false)",
               "nil": "NilClass", "array": "Array", "hash": "Hash", "symbol": "Symbol", "range": "Range",
               "proc": "Proc", "desconocido": "(dinamico)"}
NUMERICOS = ("int", "double")

FUNCIONES_RUBY = {
    "puts": "nil", "print": "nil", "p": "desconocido", "pp": "desconocido", "putc": "nil", "printf": "nil",
    "gets": "str", "readline": "str", "readlines": "array", "rand": "desconocido", "srand": "int",
    "sleep": "int", "require": "bool", "require_relative": "bool", "load": "bool", "loop": "desconocido",
    "lambda": "proc", "proc": "proc", "raise": "nil", "fail": "nil", "format": "str", "sprintf": "str",
    "Integer": "int", "Float": "double", "String": "str", "Array": "array", "Hash": "hash",
    "Rational": "desconocido", "Complex": "desconocido", "exit": "nil", "abort": "nil", "warn": "nil",
    "attr_accessor": "nil", "attr_reader": "nil", "attr_writer": "nil", "attr": "nil", "include": "nil",
    "extend": "nil", "private": "nil", "public": "nil", "protected": "nil", "module_function": "nil",
    "block_given?": "bool", "binding": "desconocido", "catch": "desconocido", "throw": "nil",
    "system": "bool", "at_exit": "proc", "freeze": "desconocido", "send": "desconocido",
    "respond_to?": "bool", "is_a?": "bool", "nil?": "bool", "to_s": "str", "inspect": "str",
    "class": "desconocido", "object_id": "int", "method": "desconocido", "define_method": "symbol",
    "alias_method": "nil", "instance_variable_get": "desconocido", "instance_variable_set": "desconocido",
    "open": "desconocido", "eval": "desconocido", "caller": "array", "trap": "desconocido",
    "local_variables": "array", "__method__": "symbol", "yield": "desconocido", "super": "desconocido",
    "new": "desconocido", "initialize": "nil", "tap": "desconocido", "then": "desconocido",
}
SIN_VALOR = ("puts", "print", "printf", "putc", "pp", "raise", "exit", "abort", "sleep", "require",
             "require_relative", "warn", "fail")
ITERADORES = ("each", "each_with_index", "each_index", "each_char", "each_line", "times", "upto", "downto",
              "step", "each_slice", "each_cons", "reverse_each", "each_pair", "each_key", "each_value")
COMANDOS_AJENOS = {"cout": "puts", "cin": "gets", "scanf": "gets", "println": "puts", "echo": "puts",
                   "console": "puts", "System": "puts", "input": "gets", "write": "print", "writeln": "puts",
                   "printLn": "puts", "Console": "puts", "std": "puts"}
CLASES_RUBY = {"Integer", "Float", "String", "Array", "Hash", "Symbol", "Range", "Math", "Kernel", "Object",
               "Time", "File", "IO", "Dir", "Struct", "Comparable", "Enumerable", "Random", "Numeric",
               "Rational", "Complex", "NilClass", "TrueClass", "FalseClass", "Proc", "Method", "Class",
               "Module", "Exception", "StandardError", "RuntimeError", "ArgumentError", "TypeError",
               "ZeroDivisionError", "NameError", "NoMethodError", "IndexError", "KeyError", "RangeError",
               "IOError", "StopIteration", "NotImplementedError", "FloatDomainError", "Set", "Date",
               "DateTime", "Regexp", "MatchData", "Process", "Signal", "GC", "ObjectSpace", "Thread",
               "Mutex", "Queue", "Fiber", "Encoding", "Marshal", "JSON", "YAML", "CSV", "BasicObject",
               "ARGV", "ENV", "STDIN", "STDOUT", "STDERR", "RUBY_VERSION", "Fixnum", "Bignum", "BigDecimal",
               "SecureRandom", "Benchmark", "Timeout", "OpenStruct", "Data", "Interrupt", "SystemExit",
               "EOFError", "ScriptError", "LoadError", "SyntaxError", "LocalJumpError", "FrozenError",
               "Errno", "DATA", "RUBY_PLATFORM", "ARGF", "TOPLEVEL_BINDING", "Enumerator", "Pathname"}

_M_OBJETO = {"to_s", "inspect", "nil?", "is_a?", "kind_of?", "instance_of?", "class", "equal?", "eql?",
             "respond_to?", "freeze", "frozen?", "dup", "clone", "hash", "object_id", "send", "public_send",
             "tap", "then", "itself", "display", "methods", "method", "instance_variable_get",
             "instance_variable_set", "instance_variables", "to_json", "between?", "clamp", "extend"}
_M_NUMERO = {"to_i", "to_f", "to_r", "to_c", "to_int", "abs", "zero?", "positive?", "negative?", "nonzero?",
             "floor", "ceil", "round", "truncate", "divmod", "div", "modulo", "remainder", "fdiv", "pow",
             "step", "coerce", "integer?", "finite?", "infinite?", "magnitude", "succ", "pred", "next"}
METODOS_TIPO = {
    "int": _M_NUMERO | {"times", "upto", "downto", "even?", "odd?", "chr", "ord", "gcd", "lcm", "digits",
                        "size", "bit_length"},
    "double": _M_NUMERO | {"nan?"},
    "str": {"length", "size", "upcase", "downcase", "capitalize", "swapcase", "reverse", "strip", "lstrip",
            "rstrip", "chomp", "chop", "chars", "bytes", "lines", "split", "to_i", "to_f", "to_r", "to_c",
            "to_sym", "to_str", "intern", "include?", "start_with?", "end_with?", "empty?", "index", "rindex",
            "sub", "gsub", "sub!", "gsub!", "upcase!", "downcase!", "capitalize!", "swapcase!", "reverse!",
            "strip!", "chomp!", "chop!", "concat", "center", "ljust", "rjust", "count", "delete", "each_char",
            "each_line", "each_byte", "match", "match?", "scan", "tr", "tr_s", "slice", "slice!", "ord", "chr",
            "hex", "oct", "succ", "next", "casecmp", "casecmp?", "replace", "insert", "prepend", "squeeze",
            "unpack", "encoding", "force_encoding", "partition", "rpartition", "clear", "dump", "upto",
            "delete_prefix", "delete_suffix", "codepoints", "sum", "bytesize", "ascii_only?", "squeeze!",
            "lstrip!", "rstrip!", "succ!", "next!", "unicode_normalize", "encode", "valid_encoding?", "crypt"},
    "array": {"length", "size", "count", "push", "pop", "shift", "unshift", "append", "prepend", "insert",
              "first", "last", "each", "each_with_index", "each_index", "map", "map!", "collect", "collect!",
              "select", "select!", "filter", "filter!", "reject", "reject!", "find", "detect", "find_index",
              "find_all", "index", "rindex", "include?", "empty?", "any?", "all?", "none?", "one?", "sort",
              "sort!", "sort_by", "sort_by!", "reverse", "reverse!", "reverse_each", "uniq", "uniq!", "flatten",
              "flatten!", "compact", "compact!", "join", "sum", "max", "min", "minmax", "max_by", "min_by",
              "take", "drop", "take_while", "drop_while", "slice", "slice!", "delete", "delete_at", "delete_if",
              "keep_if", "clear", "concat", "fill", "zip", "rotate", "rotate!", "sample", "shuffle", "shuffle!",
              "inject", "reduce", "each_slice", "each_cons", "group_by", "partition", "tally", "to_a", "to_h",
              "at", "fetch", "dig", "values_at", "assoc", "cycle", "combination", "permutation", "product",
              "transpose", "flat_map", "filter_map", "each_with_object", "pack", "bsearch", "replace", "lazy",
              "entries", "union", "difference", "intersection", "chunk_while", "slice_when", "each_entry",
              "step", "to_ary", "sum", "intersect?", "count", "first", "none?", "zip", "cycle", "each_cons"},
    "bool": set(),
    "nil": {"to_a", "to_s", "to_i", "to_f", "to_h"},
}
UNIVERSO_METODOS = set().union(*METODOS_TIPO.values())
METODOS_MUTAN_ARREGLO = ("push", "pop", "shift", "unshift", "append", "prepend", "insert", "delete", "delete_at",
                         "delete_if", "clear", "concat", "replace", "slice!", "compact!", "uniq!", "flatten!",
                         "select!", "reject!", "filter!", "keep_if", "fill", "map!", "collect!", "sort!",
                         "reverse!", "shuffle!", "rotate!")
TIPO_RETORNO_METODO = {
    "to_i": "int", "to_f": "double", "to_s": "str", "to_sym": "symbol", "to_a": "array", "inspect": "str",
    "length": "int", "size": "int", "count": "int", "ord": "int", "abs": None, "floor": "int", "ceil": "int",
    "round": "int", "truncate": "int", "upcase": "str", "downcase": "str", "capitalize": "str", "swapcase": "str",
    "strip": "str", "chomp": "str", "chop": "str", "center": "str", "ljust": "str", "rjust": "str",
    "join": "str", "chr": "str", "sub": "str", "gsub": "str", "tr": "str", "split": "array", "chars": "array",
    "bytes": "array", "lines": "array", "map": "array", "collect": "array", "select": "array", "filter": "array",
    "reject": "array", "sort": "array", "sort_by": "array", "uniq": "array", "flatten": "array",
    "compact": "array", "take": "array", "drop": "array", "zip": "array", "shuffle": "array", "rotate": "array",
    "push": "array", "unshift": "array", "append": "array", "concat": None, "each": None, "times": "int",
    "index": "int", "find_index": "int", "digits": "array", "divmod": "array", "keys": "array",
    "values": "array", "fdiv": "double", "sqrt": "double", "new": None, "reverse": None, "dup": None,
    "clone": None, "freeze": None, "succ": None, "next": None, "pred": None,
}


def clasificar_retorno(cuerpo):
    """'explicito' si hay return <valor>; 'implicito' si la ultima instruccion es un valor; None si no retorna."""
    for n in iter_nodos(cuerpo):
        if n.tipo == "return" and n.valor is not None:
            return "explicito"
    return "implicito" if cuerpo and _es_valor(cuerpo[-1]) else None


def _es_valor(n):
    t = n.tipo
    if t in ("numero", "cadena", "simbolo", "bool", "ident", "binario", "logico", "unario", "ternario", "indice",
             "arreglo", "hash", "rango", "paren", "self", "lambda"):
        return True
    if t == "llamada":
        if n.receptor is None and n.nombre in SIN_VALOR:
            return False
        return not (n.bloque is not None and n.nombre in ITERADORES + ("loop",))
    if t == "if" and not n.modificador:
        ramas = [c for _, c in n.ramas] + ([n.sino] if n.sino is not None else [])
        return n.sino is not None and all(r and _es_valor(r[-1]) for r in ramas)
    if t == "case":
        ramas = [w.cuerpo for w in n.whens] + ([n.sino] if n.sino is not None else [])
        return n.sino is not None and all(r and _es_valor(r[-1]) for r in ramas)
    if t == "begin":
        return bool(n.cuerpo) and _es_valor(n.cuerpo[-1])
    return False


def _entero_literal(n):
    if n is None:
        return None
    if n.tipo == "numero" and "." not in n.valor:
        return int(n.valor)
    if n.tipo == "unario" and n.op == "-" and n.valor.tipo == "numero" and "." not in n.valor.valor:
        return -int(n.valor.valor)
    if n.tipo == "paren":
        return _entero_literal(n.expr)
    return None


class AnalizadorSemanticoRuby:

    def __init__(self, ast, handler):
        self.ast = ast
        self.h = handler
        self.ambitos = [{}]
        self.base = 0
        self.nombres_ambito = ["principal"]
        self.metodos = {}
        self.clases = set()
        self.simbolos = []
        self.prof = 0
        self.pila_def = []
        self.en_clase = 0
        self.reportados = set()

    # ------------------------------------------------------------ utilidades
    def err(self, linea, mensaje, estructura="tipos", clase=None):
        self.h.semantico(linea, mensaje, estructura, clase)

    def aviso(self, linea, mensaje, clase=None):
        self.h.advertencia(linea, mensaje, clase)

    def buscar(self, nombre):
        for ambito in reversed(self.ambitos[self.base:]):
            if nombre in ambito:
                return ambito[nombre]
        if nombre[0].isupper() or nombre[0] == "$":      # constantes y globales se ven en todo el programa
            return self.ambitos[0].get(nombre)
        return None

    def declarar(self, nombre, tipo, linea, clase="variable", **extra):
        info = {"nombre": nombre, "tipo": tipo, "linea": linea, "clase": clase, "prof": self.prof,
                "usada": False, "tam": None, "elem": None, "ambito": self.nombres_ambito[-1]}
        info.update(extra)
        self.ambitos[-1][nombre] = info
        self.simbolos.append(info)
        return info

    @staticmethod
    def nt(tipo):
        return NOMBRE_TIPO.get(tipo, tipo)

    # ------------------------------------------------------------ recorrido
    def analizar(self):
        for n in iter_nodos(self.ast, True):
            if n.tipo == "clase":
                self.clases.add(n.nombre)
                for x in iter_nodos(n.cuerpo, True):
                    if x.tipo == "def":
                        x.en_clase = True
        for n in iter_nodos(self.ast, True):
            if n.tipo == "def" and n.nombre:
                normales = [p for p in n.params if p["clase"] == "normal"]
                obligatorios = len([p for p in normales if p["defecto"] is None])
                maximo = None if any(p["clase"] == "resto" for p in n.params) else len(normales)
                info = {"linea": n.linea, "min": obligatorios, "max": maximo, "nodo": n,
                        "retorno": clasificar_retorno(n.cuerpo), "tipo": None,
                        "claves": any(p["clase"] in ("clave", "claves") for p in n.params)}
                n.info_metodo = info
                if not n.en_clase and n.nombre not in self.metodos:      # solo los metodos del programa principal
                    self.metodos[n.nombre] = info
        self.bloque(self.ast.cuerpo)
        return self

    def bloque(self, sentencias):
        terminado = None
        for s in sentencias or []:
            if terminado is not None and s.tipo not in ("def", "error", "otro"):
                self.aviso(s.linea, f"codigo inalcanzable: esta instruccion esta despues de '{terminado.tipo}' "
                           f"(linea {terminado.linea}) y nunca se ejecuta.", "inalcanzable")
                terminado = None
            self.visitar(s)
            if s.tipo in ("return", "break", "next"):
                terminado = s

    def visitar(self, n):
        if n is None:
            return "nil"
        tipo = getattr(self, "v_" + n.tipo, self.v_generico)(n) or "desconocido"
        n.tipo_dato = tipo
        return tipo

    def v_generico(self, n):
        for clave, valor in list(n.__dict__.items()):
            if clave in ("tipo", "linea"):
                continue
            for x in (valor if isinstance(valor, (list, tuple)) else [valor]):
                if isinstance(x, Nodo):
                    self.visitar(x)
                elif isinstance(x, (list, tuple)):
                    for y in x:
                        if isinstance(y, Nodo):
                            self.visitar(y)
        return "desconocido"

    def v_error(self, n):
        for nombre in n.nombres or []:
            if self.buscar(nombre) is None:
                self.declarar(nombre, "desconocido", n.linea, usada=True)
        self.bloque(n.cuerpo)

    def v_decl_c(self, n):
        self.declarar(n.nombre, "desconocido", n.linea)

    def v_numero(self, n):
        return "double" if "." in n.valor else "int"

    def v_cadena(self, n):
        for e in n.interp or []:
            self.visitar(e)
        return "str"

    def v_simbolo(self, n):
        return "symbol"

    def v_bool(self, n):
        return "bool"

    def v_nil(self, n):
        return "nil"

    def v_paren(self, n):
        return self.visitar(n.expr)

    def v_splat(self, n):
        self.visitar(n.valor)

    def v_par(self, n):
        self.visitar(n.clave)
        self.visitar(n.valor)
        return "hash"

    def v_hash(self, n):
        for k, v in n.pares:
            self.visitar(k)
            self.visitar(v)
        return "hash"

    def v_arreglo(self, n):
        tipos = [self.visitar(e) for e in n.elementos]
        conocidos = {t for t in tipos if t != "desconocido"}
        n.elem = conocidos.pop() if len(conocidos) == 1 and "desconocido" not in tipos else (
            "mixto" if conocidos else None)
        n.tam = None if any(e.tipo == "splat" for e in n.elementos) else len(n.elementos)
        return "array"

    def v_rango(self, n):
        a, b = self.visitar(n.ini), self.visitar(n.fin)
        if "desconocido" not in (a, b) and not tipos_compatibles(a, b):
            self.err(n.linea, f"rango invalido: el inicio es {self.nt(a)} y el final es {self.nt(b)} "
                     f"(Ruby: ArgumentError, bad value for range).", "tipos", "rango")
        for t in (a, b):
            if t in ("bool", "nil", "array", "hash"):
                self.err(n.linea, f"un valor {self.nt(t)} no puede formar parte de un rango.", "tipos", "rango")
        n.elem = a
        return "range"

    def v_ident(self, n):
        nombre = n.nombre
        if nombre[0] in "@$":
            info = self.ambitos[0].get(nombre)
            if info is None:
                info = self.buscar(nombre)
            if info:
                info["usada"] = True
                return info["tipo"]
            return "desconocido"
        info = self.buscar(nombre)
        if info is not None:
            info["usada"] = True
            if nombre in self.metodos and (nombre, "amb") not in self.reportados:
                self.reportados.add((nombre, "amb"))
                self.aviso(n.linea, f"ambiguedad: '{nombre}' es una variable local y tambien un metodo (linea "
                           f"{self.metodos[nombre]['linea']}); sin parentesis Ruby usa la variable. "
                           f"Escriba '{nombre}()' para llamar al metodo.")
            n.info = info
            return info["tipo"]
        if nombre[0].isupper():
            if nombre in CLASES_RUBY or nombre in self.clases or n.calificado:
                return "desconocido"
            if nombre.lower() in FUNCIONES_RUBY or nombre.lower() in palabras_reservadas_ruby:
                self.err(n.linea, f"'{nombre}' no existe: Ruby distingue mayusculas y minusculas, "
                         f"¿quiso escribir '{nombre.lower()}'?", "tipos")
            elif (nombre, "const") not in self.reportados:
                self.reportados.add((nombre, "const"))
                self.err(n.linea, f"constante '{nombre}' no inicializada (Ruby: NameError, uninitialized constant).",
                         "tipos")
            return "desconocido"
        return self.llamada_sin_receptor(n, nombre, [], None, False)

    def llamada_sin_receptor(self, n, nombre, args, bloque, con_argumentos):
        if nombre in self.metodos:
            info = self.metodos[nombre]
            hay_especiales = any(a.tipo in ("splat", "par") for a in args)
            if not hay_especiales and not info["claves"]:
                dados = len(args)
                if dados < info["min"] or (info["max"] is not None and dados > info["max"]):
                    esperados = str(info["min"]) if info["max"] == info["min"] else (
                        f"{info['min']} o mas" if info["max"] is None else f"de {info['min']} a {info['max']}")
                    self.err(n.linea, f"numero incorrecto de argumentos al llamar a '{nombre}': se dieron {dados} y "
                             f"el metodo (linea {info['linea']}) espera {esperados} (Ruby: ArgumentError).", "metodo")
            if not self.pila_def and not self.en_clase and info["linea"] > n.linea:
                self.err(n.linea, f"el metodo '{nombre}' se llama antes de definirse (su 'def' esta en la linea "
                         f"{info['linea']}): Ruby lanza NameError/NoMethodError.", "metodo")
            n.metodo_usuario = True
            if info["retorno"] is None:
                n.sin_retorno = True
                return "nil" if self._termina_en_salida(info["nodo"]) else "desconocido"
            return info["tipo"] or "desconocido"
        if nombre in FUNCIONES_RUBY:
            return FUNCIONES_RUBY[nombre]
        if nombre in COMANDOS_AJENOS:
            self.err(n.linea, f"'{nombre}' no existe en Ruby (es de otro lenguaje): use "
                     f"'{COMANDOS_AJENOS[nombre]}'.", "tipos")
            return "desconocido"
        if self.en_clase or nombre[0].isdigit():
            return "desconocido"
        if (nombre, self.nombres_ambito[-1]) in self.reportados:
            return "desconocido"
        self.reportados.add((nombre, self.nombres_ambito[-1]))
        if nombre.lower() in FUNCIONES_RUBY and nombre != nombre.lower():
            self.err(n.linea, f"'{nombre}' no existe: Ruby distingue mayusculas y minusculas, ¿quiso escribir "
                     f"'{nombre.lower()}'?", "tipos")
        elif self.pila_def and nombre in self.ambitos[0] and not con_argumentos:
            self.err(n.linea, f"la variable '{nombre}' no es visible dentro del metodo '{self.pila_def[-1]['nombre']}': "
                     f"un 'def' no ve las variables locales de afuera (pasela como parametro).", "metodo")
        elif con_argumentos and not n.par:
            self.err(n.linea, f"'{nombre}' no es una variable ni un metodo definido: instruccion mal formada "
                     f"(¿falta '=', un operador o definir el metodo '{nombre}'?).", "tipos")
        elif con_argumentos:
            self.err(n.linea, f"metodo '{nombre}' no definido (Ruby: NoMethodError, undefined method '{nombre}').",
                     "metodo")
        else:
            self.err(n.linea, f"variable o metodo '{nombre}' no definido: se usa sin haberle asignado un valor "
                     f"(Ruby: NameError, undefined local variable or method '{nombre}').{self._sugerencia(nombre)}",
                     "tipos")
        return "desconocido"

    def _sugerencia(self, nombre):
        candidatos = set(self.metodos) | set(FUNCIONES_RUBY) | set(palabras_reservadas_ruby)
        for ambito in self.ambitos[self.base:]:
            candidatos |= set(ambito)
        parecidos = difflib.get_close_matches(nombre, sorted(candidatos - {nombre}), 1, 0.75)
        return f" ¿Quiso escribir '{parecidos[0]}'?" if parecidos else ""

    @staticmethod
    def _termina_en_salida(nodo_def):
        if not nodo_def.cuerpo:
            return True
        u = nodo_def.cuerpo[-1]
        return u.tipo == "llamada" and u.receptor is None and u.nombre in ("puts", "print")

    def _usa_sin_retorno(self, valor, linea, como):
        v = valor
        while v is not None and v.tipo == "paren":
            v = v.expr
        if v is not None and v.sin_retorno:
            nombre = v.nombre
            self.aviso(linea, f"el metodo '{nombre}' no retorna un valor (es un metodo sin retorno): {como} "
                       f"recibe nil. Agregue 'return <valor>' al metodo si necesita el resultado.")

    def v_llamada(self, n):
        if n.receptor is None:
            for a in n.args:
                self.visitar(a)
                if n.nombre in ("puts", "print", "p"):
                    self._usa_sin_retorno(a, n.linea, f"'{n.nombre}'")
            tipo = "desconocido" if n.interna else self.llamada_sin_receptor(n, n.nombre, n.args, n.bloque, True)
            if n.bloque is not None:
                es_loop = n.nombre == "loop"
                self.v_bloque_iter(n.bloque, [])
                if es_loop:
                    self._revisar_loop(n)
            return tipo
        tr = self.visitar(n.receptor)
        for a in n.args:
            self.visitar(a)
        nombre = n.nombre
        if tr in METODOS_TIPO and nombre not in METODOS_TIPO[tr] and nombre not in _M_OBJETO:
            de = {"nil": "nil", "bool": "true/false"}.get(tr, self.nt(tr))
            parecidos = difflib.get_close_matches(nombre, sorted(METODOS_TIPO[tr] | _M_OBJETO), 1, 0.8)
            if nombre in UNIVERSO_METODOS:
                self.err(n.linea, f"{de} no tiene el metodo '{nombre}' (Ruby: NoMethodError, undefined method "
                         f"'{nombre}' for {de}).", "tipos")
            elif parecidos:
                self.err(n.linea, f"{de} no tiene el metodo '{nombre}': ¿quiso escribir '{parecidos[0]}'? "
                         f"(Ruby: NoMethodError, undefined method '{nombre}').", "tipos")
        base = n.receptor
        while base.tipo == "paren":
            base = base.expr
        info = base.info if base.tipo == "ident" else None
        if info is not None and info["tipo"] == "array" and nombre in METODOS_MUTAN_ARREGLO:
            self._mutar(info, nombre)
        if n.bloque is not None:
            elem = "desconocido"
            if tr == "array":
                elem = (info or {}).get("elem") or base.elem or "desconocido"
                elem = "desconocido" if elem == "mixto" else elem
            elif tr in ("int", "range"):
                elem = "int"
            elif tr == "str":
                elem = "str"
            tipos = [elem, "int"] if nombre == "each_with_index" else [elem]
            if tr == "hash":
                tipos = ["desconocido", "desconocido"]
            if nombre in ("inject", "reduce", "each_with_object"):
                tipos = ["desconocido", "desconocido"]
            self.v_bloque_iter(n.bloque, tipos)
        if nombre.endswith("?"):
            return "bool"
        if nombre in ("first", "last", "pop", "shift", "max", "min", "sample", "find", "detect", "sum", "at",
                      "fetch") and tr == "array":
            elem = (info or {}).get("elem") or base.elem
            return elem if elem and elem != "mixto" else "desconocido"
        if nombre in ("reverse", "dup", "clone", "freeze", "succ", "next", "pred", "abs", "concat", "each"):
            return tr
        if nombre == "round" and n.args:
            return "double"
        if nombre in ("to_i", "to_f", "to_s", "length", "size", "upcase", "downcase", "chomp", "strip", "split",
                      "chars", "join", "count", "capitalize", "inspect", "to_sym", "to_a"):
            return TIPO_RETORNO_METODO[nombre]
        if tr in ("array", "str", "int", "double", "range") and TIPO_RETORNO_METODO.get(nombre):
            return TIPO_RETORNO_METODO[nombre]
        return "desconocido"

    def _mutar(self, info, nombre):
        if info["tam"] is None:
            return
        if self.prof != info["prof"]:
            info["tam"] = None
        elif nombre in ("push", "append", "unshift", "prepend", "<<"):
            info["tam"] += 1
        elif nombre in ("pop", "shift") and info["tam"] > 0:
            info["tam"] -= 1
        else:
            info["tam"] = None

    def v_bloque_iter(self, b, tipos):
        self.ambitos.append({})
        self.prof += 1
        for k, p in enumerate(b.params or []):
            self.declarar(p, tipos[k] if k < len(tipos) else "desconocido", b.linea, "parametro de bloque",
                          usada=True)
        self.bloque(b.cuerpo)
        self.prof -= 1
        self.ambitos.pop()

    def v_lambda(self, n):
        self.ambitos.append({})
        self.prof += 1
        for p in n.params or []:
            self.declarar(p, "desconocido", n.linea, "parametro de bloque", usada=True)
        self.bloque(n.cuerpo)
        self.prof -= 1
        self.ambitos.pop()
        return "proc"

    def _revisar_loop(self, n):
        sale = any(x.tipo in ("break", "return") or (x.tipo == "llamada" and x.receptor is None
                   and x.nombre in ("exit", "abort", "raise", "throw")) for x in iter_nodos(n.bloque.cuerpo))
        if sale:
            self.h.resumen.append(f"loop do (linea {n.linea}): ciclo que termina con 'break' "
                                  f"(equivale a un do-while cuando el break va al final)")
        else:
            self.aviso(n.linea, "ciclo infinito: el 'loop do' no tiene 'break' ni 'return' para terminar.")

    def v_indice(self, n):
        tb = self.visitar(n.base)
        ti = self.visitar(n.indice)
        if n.largo is not None:
            self.visitar(n.largo)
        base = n.base
        info = base.info if base.tipo == "ident" else None
        nombre = base.nombre if base.tipo == "ident" else "el arreglo"
        if tb == "array":
            if ti in ("str", "bool", "nil", "hash", "symbol"):
                self.err(n.linea, f"indice no valido para el arreglo '{nombre}': el indice debe ser Integer y se "
                         f"uso {self.nt(ti)} (Ruby: TypeError, no implicit conversion into Integer).", "arreglo")
            elif ti == "double":
                self.aviso(n.linea, f"el indice del arreglo '{nombre}' es Float: Ruby lo trunca a entero.")
            literal = _entero_literal(n.indice)
            if info is not None and info["tam"] is not None and literal is not None and n.largo is None:
                tam = info["tam"]
                if literal >= tam or literal < -tam:
                    validos = f"indices validos: 0 a {tam - 1}" if tam else "el arreglo esta vacio"
                    self.err(n.linea, f"indice {literal} fuera de rango: el arreglo '{nombre}' tiene {tam} "
                             f"elemento(s) ({validos}); Ruby devuelve nil.", "arreglo", "indice")
            elem = (info or {}).get("elem") or base.elem
            if n.largo is not None or ti == "range":
                return "array"
            return elem if elem and elem != "mixto" else "desconocido"
        if tb == "str":
            return "str"
        if tb in ("bool", "nil"):
            de = "nil" if tb == "nil" else "true/false"
            self.err(n.linea, f"'{nombre}' vale {de} y no se puede indexar con [ ] (Ruby: NoMethodError, "
                     f"undefined method '[]').", "arreglo")
        elif tb == "double":
            self.err(n.linea, f"'{nombre}' es Float, no un arreglo: no se puede indexar con [ ].", "arreglo")
        return "desconocido"

    # ------------------------------------------------------------ asignaciones
    def v_asignacion(self, n):
        d = n.destino
        tv = self.visitar(n.valor)
        self._usa_sin_retorno(n.valor, n.linea, "la variable")
        if d.tipo == "indice":
            tb, ti = self.visitar(d.base), self.visitar(d.indice)
            d.tipo_dato = tv
            base = d.base
            info = base.info if base.tipo == "ident" else None
            if tb == "array" and ti in ("str", "bool", "nil", "hash", "symbol"):
                self.err(n.linea, f"indice no valido para el arreglo '{base.nombre or 'arreglo'}': el indice debe ser "
                         f"Integer y se uso {self.nt(ti)} (Ruby: TypeError).", "arreglo")
            elif tb in ("bool", "nil", "int", "double"):
                self.err(n.linea, f"'{base.nombre or 'el valor'}' es {self.nt(tb)}, no un arreglo: no se le puede "
                         f"asignar un elemento con [ ] (Ruby: NoMethodError, undefined method '[]=').", "arreglo")
            if info is not None and info["tipo"] == "array":
                literal = _entero_literal(d.indice)
                if info["tam"] is not None and literal is not None and literal >= info["tam"]:
                    if literal > info["tam"]:
                        self.aviso(n.linea, f"se asigna el indice {literal} de '{base.nombre}', que solo tiene "
                                   f"{info['tam']} elemento(s): Ruby rellena los huecos con nil.")
                    info["tam"] = literal + 1 if self.prof == info["prof"] else None
                elif self.prof != info["prof"] and literal is None:
                    info["tam"] = None
                if info["elem"] and info["elem"] != "mixto" and tv not in ("desconocido", "nil", info["elem"]):
                    self.aviso(n.linea, f"ambiguedad de tipo en el arreglo '{base.nombre}': guardaba "
                               f"{self.nt(info['elem'])} y ahora recibe {self.nt(tv)}.")
                    info["elem"] = "mixto"
            return tv
        if d.tipo != "ident":
            self.visitar(d.receptor) if d.receptor is not None else None
            return tv
        nombre = d.nombre
        valor = n.valor
        while valor.tipo == "paren":
            valor = valor.expr
        info = self.buscar(nombre) if nombre[0] not in "@$" else self.ambitos[0].get(nombre)
        d.info = info
        if n.op != "=":
            op = n.op[:-1]
            if info is None:
                if n.op in ("||=", "&&="):
                    self._nueva(nombre, tv, n, valor)
                    return tv
                if nombre[0] in "@$":
                    return "desconocido"
                self.err(n.linea, f"'{nombre} {n.op} ...' usa la variable '{nombre}' antes de asignarle un valor "
                         f"(vale nil y nil no tiene el operador '{op}').", "tipos")
                self._nueva(nombre, "desconocido", n, valor)
                return "desconocido"
            info["usada"] = True
            if n.op in ("||=", "&&="):
                return info["tipo"]
            falso = Nodo("binario", n.linea, op=op, izq=Nodo("ident", n.linea, nombre=nombre, info=info), der=n.valor)
            falso.izq.tipo_dato = info["tipo"]
            tr = self._tipo_binario(falso, info["tipo"], tv)
            if op == "<<" and info["tipo"] == "array":
                self._mutar(info, "<<")
            if tr != "desconocido" and info["tipo"] != tr and info["tipo"] != "desconocido":
                self._cambio_tipo(info, tr, n.linea)
            return info["tipo"]
        if info is None:
            self._nueva(nombre, tv, n, valor)
            return tv
        if info["clase"] == "constante":
            self.aviso(n.linea, f"la constante '{nombre}' ya fue inicializada en la linea {info['linea']}: "
                       f"Ruby avisa 'already initialized constant'.")
        if tv not in ("desconocido",) and info["tipo"] != tv:
            self._cambio_tipo(info, tv, n.linea)
        if tv == "array":
            info["tam"] = valor.tam if valor.tipo == "arreglo" and self.prof == info["prof"] else None
            info["elem"] = valor.elem if valor.tipo == "arreglo" else None
        return tv

    def _nueva(self, nombre, tipo, n, valor):
        clase = "constante" if nombre[0].isupper() else ("variable de instancia" if nombre[0] == "@" else (
            "variable global" if nombre[0] == "$" else "variable"))
        if clase == "constante" and self.pila_def:
            self.err(n.linea, f"no se puede asignar la constante '{nombre}' dentro de un metodo "
                     f"(Ruby: dynamic constant assignment).", "metodo")
        if nombre in self.metodos and clase == "variable":
            self.aviso(n.linea, f"ambiguedad: la variable '{nombre}' tiene el mismo nombre que el metodo de la "
                       f"linea {self.metodos[nombre]['linea']}; desde aqui '{nombre}' sin parentesis es la variable.")
        destino = self.ambitos[0] if nombre[0] in "@$" else self.ambitos[-1]
        info = self.declarar(nombre, tipo, n.linea, clase)
        n.destino.info = info
        if destino is not self.ambitos[-1]:
            del self.ambitos[-1][nombre]
            destino[nombre] = info
        if tipo == "array":
            info["clase"] = "arreglo" if clase == "variable" else clase
            if valor.tipo == "arreglo":
                info["tam"], info["elem"] = valor.tam, valor.elem
                if valor.elem == "mixto":
                    self.aviso(n.linea, f"el arreglo '{nombre}' mezcla tipos de datos distintos: es valido en Ruby "
                               f"pero ambiguo al operar con sus elementos.")
                dimension = any(e.tipo == "arreglo" for e in valor.elementos)
                elem = "mixto" if valor.elem == "mixto" else self.nt(valor.elem or "desconocido")
                self.h.resumen.append(
                    f"arreglo '{nombre}' (linea {n.linea}): {valor.tam} elemento(s), tipo {elem}"
                    + (", indices 0 a %d" % (valor.tam - 1) if valor.tam else "")
                    + (" [contiene arreglos: mas de una dimension]" if dimension else ", unidimensional"))
            else:
                self.h.resumen.append(f"arreglo '{nombre}' (linea {n.linea}): creado en tiempo de ejecucion")
        return info

    def _cambio_tipo(self, info, nuevo, linea):
        viejo = info["tipo"]
        if viejo not in ("desconocido", "nil") and nuevo != "nil":
            self.aviso(linea, f"ambiguedad de tipo en '{info['nombre']}': antes era {self.nt(viejo)} (linea "
                       f"{info['linea']}) y ahora recibe {self.nt(nuevo)}.")
        # dentro de un if o un ciclo no se sabe cual asignacion queda: el tipo pasa a ser dinamico
        info["tipo"] = nuevo if self.prof <= info["prof"] else "desconocido"

    def v_asignacion_multiple(self, n):
        tipos = [self.visitar(v) for v in n.valores]
        for k, d in enumerate(n.destinos):
            if d.tipo == "ident":
                tipo = tipos[k] if len(tipos) == len(n.destinos) else "desconocido"
                info = self.buscar(d.nombre)
                if info is None:
                    self.declarar(d.nombre, tipo, n.linea)
                elif tipo != "desconocido" and info["tipo"] != tipo:
                    self._cambio_tipo(info, tipo, n.linea)
            else:
                self.visitar(d)
        return "array"

    # ------------------------------------------------------------ operadores
    def v_unario(self, n):
        t = self.visitar(n.valor)
        if n.op == "!":
            return "bool"
        if n.op == "-" and t in ("str", "bool", "nil", "array"):
            self.err(n.linea, f"no se puede aplicar el signo '-' a un valor {self.nt(t)}.", "tipos")
            return "desconocido"
        return t

    def v_logico(self, n):
        a, b = self.visitar(n.izq), self.visitar(n.der)
        return "bool" if a == b == "bool" else (a if a == b else "desconocido")

    def v_ternario(self, n):
        self.condicion(n.cond, "operador ternario")
        a, b = self.visitar(n.si), self.visitar(n.no)
        return a if a == b else "desconocido"

    def v_binario(self, n):
        a, b = self.visitar(n.izq), self.visitar(n.der)
        return self._tipo_binario(n, a, b)

    def _tipo_binario(self, n, a, b):
        op, linea = n.op, n.linea
        na, nb = self.nt(a), self.nt(b)
        if op in ("+", "-", "*", "/", "%", "**"):
            if a in NUMERICOS and b in NUMERICOS:
                if op in ("/", "%"):
                    cero = n.der
                    while cero.tipo == "paren":
                        cero = cero.expr
                    if cero.tipo == "numero" and float(cero.valor) == 0:
                        if a == b == "int":
                            self.err(linea, f"division entre cero ('{op} 0'): Ruby lanza ZeroDivisionError.", "tipos")
                        else:
                            self.aviso(linea, "division Float entre 0: el resultado es Infinity o NaN.")
                    elif op == "/" and a == b == "int" and _entero_literal(n.izq) is not None \
                            and _entero_literal(n.der) and _entero_literal(n.izq) % _entero_literal(n.der):
                        self.aviso(linea, f"division entera: {_entero_literal(n.izq)} / {_entero_literal(n.der)} da "
                                   f"{_entero_literal(n.izq) // _entero_literal(n.der)} (se descarta la parte "
                                   f"decimal); use un Float para conservarla.")
                return "double" if "double" in (a, b) else "int"
            if a == "str":
                if op == "+":
                    if b not in ("str", "desconocido"):
                        self.err(linea, f"tipos incompatibles: String + {nb} (Ruby: TypeError, no implicit conversion "
                                 f"of {nb} into String). Convierta con .to_s o use interpolacion \"#{{...}}\".",
                                 "tipos")
                    return "str"
                if op == "*":
                    if b not in ("int", "desconocido"):
                        self.err(linea, f"tipos incompatibles: String * {nb} (solo se puede repetir una cadena un "
                                 f"numero entero de veces).", "tipos")
                    return "str"
                if op == "%":
                    return "str"
                self.err(linea, f"String no tiene el operador '{op}' (Ruby: NoMethodError).", "tipos")
                return "desconocido"
            if a in NUMERICOS and b in ("str", "nil", "bool", "array", "hash", "symbol"):
                extra = " Convierta la cadena con .to_i o .to_f." if b == "str" else ""
                self.err(linea, f"tipos incompatibles: {na} {op} {nb} (Ruby: TypeError, {nb} can't be coerced "
                         f"into {na}).{extra}", "tipos")
                return "desconocido"
            if a == "array":
                if op in ("+", "-") and b not in ("array", "desconocido"):
                    self.err(linea, f"tipos incompatibles: Array {op} {nb} (Ruby: TypeError, no implicit conversion "
                             f"of {nb} into Array). Para agregar un elemento use << o push.", "arreglo")
                elif op == "*" and b not in ("int", "str", "desconocido"):
                    self.err(linea, f"tipos incompatibles: Array * {nb}.", "arreglo")
                elif op in ("/", "%", "**"):
                    self.err(linea, f"Array no tiene el operador '{op}' (Ruby: NoMethodError).", "arreglo")
                return "array" if op != "*" or b != "str" else "str"
            if a in ("nil", "bool", "symbol", "hash"):
                de = {"nil": "nil", "bool": "true/false"}.get(a, na)
                self.err(linea, f"{de} no tiene el operador '{op}' (Ruby: NoMethodError, undefined method '{op}' "
                         f"for {de}).", "tipos")
            return "desconocido"
        if op in ("<", ">", "<=", ">="):
            if n.izq.tipo == "binario" and n.izq.op in ("<", ">", "<=", ">="):
                self.err(linea, "comparacion encadenada no valida (a < b < c): el primer resultado es true/false y "
                         "no se puede comparar; use 'a < b && b < c'.", "tipos")
                return "bool"
            for t, nombre in ((a, na), (b, nb)):
                if t in ("bool", "nil", "hash"):
                    self.err(linea, f"un valor {nombre} no se puede comparar con '{op}' (Ruby: NoMethodError).",
                             "tipos", "comparacion")
                    return "bool"
            if "desconocido" not in (a, b) and not tipos_compatibles(a, b):
                self.err(linea, f"comparacion invalida: {na} {op} {nb} (Ruby: ArgumentError, comparison of {na} "
                         f"with {nb} failed).", "tipos", "comparacion")
            return "bool"
        if op in ("==", "!=", "==="):
            if "desconocido" not in (a, b) and not tipos_compatibles(a, b) and "range" not in (a, b) and op != "===":
                self.aviso(linea, f"se compara {na} con {nb} usando '{op}': el resultado siempre es "
                           f"{'false' if op == '==' else 'true'}.", "comparacion")
            return "bool"
        if op == "<=>":
            return "int"
        if op == "<<":
            base = n.izq
            if a == "array" and base.tipo == "ident" and base.info is not None:
                self._mutar(base.info, "<<")
                if base.info["elem"] and base.info["elem"] != "mixto" and b not in ("desconocido", base.info["elem"]):
                    base.info["elem"] = "mixto"
            if a in ("nil", "bool", "double"):
                self.err(linea, f"{na} no tiene el operador '<<' (Ruby: NoMethodError).", "tipos")
            return a if a in ("array", "str", "int") else "desconocido"
        return a if a == b else "desconocido"

    # ------------------------------------------------------------ estructuras
    def condicion(self, c, palabra):
        if c is None or c.tipo == "error":
            return
        t = self.visitar(c)
        base = c
        while base.tipo == "paren":
            base = base.expr
        if base.tipo == "asignacion" and base.op == "=" and base.valor.tipo in ("numero", "cadena", "bool", "nil"):
            self.err(c.linea, f"se uso '=' (asignacion) en lugar de '==' (comparacion) en la condicion del "
                     f"'{palabra}': la condicion siempre vale lo mismo.", "tipos", "comparacion")
        elif base.tipo in ("numero", "cadena", "simbolo", "arreglo", "hash"):
            self.aviso(c.linea, f"la condicion del '{palabra}' es un valor {self.nt(t)}: en Ruby solo false y nil "
                       f"son falsos, por lo que siempre es verdadera.", "comparacion")
        elif base.tipo == "binario" and base.op == "<=" and base.der.tipo == "llamada" \
                and base.der.nombre in ("length", "size") and base.der.receptor is not None \
                and base.der.receptor.tipo_dato == "array" and base.izq.tipo == "ident":
            self.aviso(c.linea, f"si '{base.izq.nombre}' se usa como indice, '<= {base.der.receptor.nombre or 'arreglo'}"
                       f".{base.der.nombre}' se sale del arreglo por una posicion: use '<'.", "indice")

    def v_if(self, n):
        palabra = "unless" if n.negado else "if"
        self.prof += 1
        for cond, cuerpo in n.ramas:
            self.condicion(cond, palabra)
            self.bloque(cuerpo)
        self.bloque(n.sino)
        self.prof -= 1
        if not n.modificador:
            cond = n.ramas[0][0]
            texto = (cond.texto if cond is not None and cond.texto else "condicion con error")
            partes = []
            if len(n.ramas) > 1:
                partes.append(f"{len(n.ramas) - 1} elsif")
            partes.append("con else" if n.sino is not None else "sin else")
            self.h.resumen.append(f"{palabra} '{texto}' (linea {n.linea}): {', '.join(partes)}")
        ultimos = [c[-1] for _, c in n.ramas if c] + ([n.sino[-1]] if n.sino else [])
        tipos = {u.tipo_dato for u in ultimos}
        return tipos.pop() if len(tipos) == 1 and n.sino is not None else "desconocido"

    def _control_ciclo(self, n, palabra, linea):
        c = n.cond
        if c is None or c.tipo == "error":
            return
        base = c
        while base.tipo == "paren":
            base = base.expr
        sale = any(x.tipo in ("break", "return") or (x.tipo == "llamada" and x.receptor is None
                   and x.nombre in ("exit", "abort", "raise", "throw")) for x in iter_nodos(n.cuerpo))
        if sale:
            return
        eterno = (base.tipo == "bool" and base.valor != bool(n.negado)) or (
            base.tipo in ("numero", "cadena") and not n.negado)
        if eterno:
            self.aviso(linea, f"ciclo infinito: la condicion '{c.texto}' del '{palabra}' nunca deja de cumplirse y no "
                       f"hay 'break' dentro del ciclo.")
            return
        if any(x.tipo == "llamada" for x in iter_nodos(c)):
            return
        variables = {x.nombre for x in iter_nodos(c) if x.tipo == "ident" and x.info is not None}
        modificadas = set()
        for x in iter_nodos(n.cuerpo):
            if x.tipo == "asignacion":
                d = x.destino
                modificadas.add(d.nombre if d.tipo == "ident" else (d.base.nombre if d.tipo == "indice" else None))
            elif x.tipo == "asignacion_multiple":
                modificadas |= {d.nombre for d in x.destinos if d.tipo == "ident"}
            elif x.tipo == "llamada" and x.receptor is not None and x.receptor.tipo == "ident":
                modificadas.add(x.receptor.nombre)
            elif x.tipo == "binario" and x.op == "<<" and x.izq.tipo == "ident":
                modificadas.add(x.izq.nombre)
            elif x.tipo == "for":
                modificadas |= set(x.vars or [])
        if variables and not (variables & modificadas):
            nombres = ", ".join(sorted(variables))
            self.aviso(linea, f"ciclo infinito: el cuerpo del '{palabra}' no modifica la variable de control "
                       f"'{nombres}' de la condicion '{c.texto}'.")

    def v_while(self, n):
        palabra = "until" if n.negado else "while"
        self.prof += 1
        if n.modificador:
            self.bloque(n.cuerpo)
            self.condicion(n.cond, palabra)
        else:
            self.condicion(n.cond, palabra)
            self.bloque(n.cuerpo)
        self.prof -= 1
        if n.negado:
            self._control_ciclo(n, "until", n.linea)
            if not n.modificador:
                self.h.resumen.append(f"until '{n.cond.texto or '?'}' (linea {n.linea}): se repite mientras la "
                                      f"condicion sea falsa")
        return "nil"

    def v_do_while(self, n):
        palabra = "until" if n.negado else "while"
        self.prof += 1
        self.bloque(n.cuerpo)
        self.condicion(n.cond, f"do-while (end {palabra})")
        self.prof -= 1
        self._control_ciclo(n, f"do-while (end {palabra})", n.linea_fin or n.linea)
        if not n.cuerpo:
            self.aviso(n.linea, "el do-while (begin ... end while) no tiene instrucciones en su cuerpo.")
        texto = n.cond.texto if n.cond is not None and n.cond.texto else "<condicion con error>"
        self.h.resumen.append(f"do-while 'begin ... end {palabra} {texto}' (lineas {n.linea}-{n.linea_fin}): "
                              f"{len(n.cuerpo)} instruccion(es); el cuerpo se ejecuta al menos una vez")
        return "nil"

    def v_for(self, n):
        ti = self.visitar(n.iterable) if n.iterable is not None else "desconocido"
        it = n.iterable
        while it is not None and it.tipo == "paren":
            it = it.expr
        elem = "desconocido"
        if it is not None:
            if it.tipo == "rango":
                elem = it.elem if it.elem in ("int", "str") else "desconocido"
                f = it.fin
                if not it.excl and f.tipo == "llamada" and f.nombre in ("length", "size") and f.receptor is not None \
                        and f.receptor.tipo_dato == "array":
                    nombre = f.receptor.nombre or "arreglo"
                    self.aviso(n.linea, f"el rango '..{nombre}.{f.nombre}' incluye un indice de mas (el ultimo indice "
                               f"valido es {nombre}.{f.nombre} - 1): use '...' (tres puntos) para recorrer el arreglo.",
                               "indice")
            elif ti == "array":
                info = it.info if it.tipo == "ident" else None
                elem = (info or {}).get("elem") or it.elem or "desconocido"
                elem = "desconocido" if elem == "mixto" else elem
            elif ti == "range" or (it.tipo == "llamada" and it.nombre == "step"):
                elem = "int"
        for v in n.vars or []:
            info = self.buscar(v)
            if info is None:
                self.declarar(v, elem, n.linea, "variable de ciclo", usada=True)
            else:
                info["tipo"] = elem if info["tipo"] == elem else "desconocido"
        self.prof += 1
        self.bloque(n.cuerpo)
        self.prof -= 1
        return "desconocido"

    def v_case(self, n):
        if n.sujeto is not None:
            self.visitar(n.sujeto)
        self.prof += 1
        for w in n.whens:
            for v in w.valores:
                self.visitar(v)
            self.bloque(w.cuerpo)
        self.bloque(n.sino)
        self.prof -= 1
        ultimos = [w.cuerpo[-1] for w in n.whens if w.cuerpo] + ([n.sino[-1]] if n.sino else [])
        tipos = {u.tipo_dato for u in ultimos}
        return tipos.pop() if len(tipos) == 1 and n.sino is not None else "desconocido"

    def v_begin(self, n):
        self.prof += 1
        self.bloque(n.cuerpo)
        for r in n.rescates or []:
            self.visitar(r)
        self.bloque(n.sino)
        self.bloque(n.asegurar)
        self.prof -= 1
        return "desconocido"

    def v_rescate(self, n):
        if n.variable and self.buscar(n.variable) is None:
            self.declarar(n.variable, "desconocido", n.linea, "variable", usada=True)
        self.bloque(n.cuerpo)

    def v_clase(self, n):
        self.en_clase += 1
        self.ambitos.append({})
        base, self.base = self.base, len(self.ambitos) - 1
        self.nombres_ambito.append(f"clase {n.nombre}")
        self.bloque(n.cuerpo)
        self.nombres_ambito.pop()
        self.base = base
        self.ambitos.pop()
        self.en_clase -= 1
        self.h.resumen.append(f"{'modulo' if n.modulo else 'clase'} '{n.nombre}' (lineas {n.linea}-{n.linea_fin})")

    def v_return(self, n):
        tipo = self.visitar(n.valor) if n.valor is not None else "nil"
        if self.pila_def:
            self.pila_def[-1]["retornos"].append((n, tipo))
        return tipo

    def v_break(self, n):
        if n.valor is not None:
            self.visitar(n.valor)

    v_next = v_break

    def v_def(self, n):
        if not n.nombre:
            self.bloque(n.cuerpo)
            return "symbol"
        info = n.info_metodo if n.en_clase else self.metodos[n.nombre]
        if info["nodo"] is not n:
            self.aviso(n.linea, f"el metodo '{n.nombre}' ya estaba definido en la linea {info['linea']}: esta "
                       f"definicion lo reemplaza.")
        elif n.nombre in FUNCIONES_RUBY and n.nombre not in ("initialize", "to_s", "inspect") and not self.en_clase:
            self.aviso(n.linea, f"el metodo '{n.nombre}' redefine un metodo propio de Ruby con el mismo nombre.")
        if n.nombre[0].isupper():
            self.aviso(n.linea, f"el nombre del metodo '{n.nombre}' inicia con mayuscula: por convencion los metodos "
                       f"van en minusculas (Ruby lo confunde con una constante al llamarlo sin parentesis).")
        if self.buscar(n.nombre) is not None and not self.en_clase:
            self.aviso(n.linea, f"ambiguedad: el metodo '{n.nombre}' tiene el mismo nombre que una variable local "
                       f"(linea {self.buscar(n.nombre)['linea']}); para llamarlo use '{n.nombre}()'.")
        self.ambitos.append({})
        base, self.base = self.base, len(self.ambitos) - 1
        prof, self.prof = self.prof, 0
        self.nombres_ambito.append(f"metodo {n.nombre}")
        self.pila_def.append({"nombre": n.nombre, "retornos": []})
        for p in n.params:
            if p["defecto"] is not None:
                self.visitar(p["defecto"])
            tipo = p["defecto"].tipo_dato if p["defecto"] is not None else "desconocido"
            self.declarar(p["nombre"], "array" if p["clase"] == "resto" else tipo, n.linea, "parametro")
        self.bloque(n.cuerpo)
        datos = self.pila_def.pop()
        con_error = n.con_error or any(x.tipo == "error" for x in iter_nodos(n.cuerpo))
        for p in ([] if con_error else n.params):
            pi = self.ambitos[-1].get(p["nombre"])
            if pi is not None and not pi["usada"] and n.cuerpo and p["clase"] == "normal" \
                    and not p["nombre"].startswith("_"):
                self.aviso(n.linea, f"el parametro '{p['nombre']}' del metodo '{n.nombre}' no se usa dentro del metodo.")
        self.nombres_ambito.pop()
        self.prof = prof
        self.base = base
        self.ambitos.pop()
        con_valor = [(r, t) for r, t in datos["retornos"] if r.valor is not None]
        sin_valor = [r for r, t in datos["retornos"] if r.valor is None]
        retorno = clasificar_retorno(n.cuerpo)
        tipos = {t for _, t in con_valor}
        if retorno == "implicito" or (retorno == "explicito" and n.cuerpo and _es_valor(n.cuerpo[-1])):
            tipos.add(n.cuerpo[-1].tipo_dato or "desconocido")
        tipo_ret = tipos.pop() if len(tipos) == 1 else "desconocido"
        if info["nodo"] is n:
            info["tipo"] = tipo_ret
        if con_valor and sin_valor:
            self.aviso(sin_valor[0].linea, f"el metodo '{n.nombre}' retorna un valor en unos caminos y en otros usa "
                       f"'return' sin valor (devuelve nil): retorno inconsistente.")
        if len(tipos) >= 1 and retorno and len({t for _, t in con_valor} - {"desconocido"}) > 1:
            self.aviso(n.linea, f"ambiguedad de tipo: el metodo '{n.nombre}' retorna valores de tipos distintos "
                       f"segun el camino.")
        nombres = ", ".join(("*" if p["clase"] == "resto" else "&" if p["clase"] == "bloque" else "") + p["nombre"]
                            for p in n.params)
        parte_p = f"con paso de parametros ({nombres})" if n.params else "sin paso de parametros"
        if retorno == "explicito":
            parte_r = f"con retorno (return, tipo {self.nt(tipo_ret)})"
        elif retorno == "implicito":
            parte_r = f"con retorno (implicito: devuelve su ultima expresion, tipo {self.nt(tipo_ret)})"
        else:
            parte_r = "sin retorno"
        self.h.resumen.append(f"metodo '{n.nombre}' (lineas {n.linea}-{n.linea_fin}): {parte_p}, {parte_r}")
        self.simbolos.append({"nombre": n.nombre, "tipo": tipo_ret if retorno else "nil", "linea": n.linea,
                              "clase": "metodo", "ambito": self.nombres_ambito[-1],
                              "detalle": f"{parte_p}, {parte_r}"})
        return "symbol"


# =====================================================================================
#  GENERADOR DE ENSAMBLADOR (x86 de 32 bits, sintaxis Intel / NASM)
#  Traduce el AST a ensamblador. Convenciones:
#    - el resultado de toda expresion queda en EAX
#    - las variables del programa principal viven en .data; las de un metodo en la pila
#    - los metodos reciben sus parametros en la pila ([ebp+8], [ebp+12], ...) y
#      devuelven su valor en EAX (convencion cdecl)
#    - true = 1, false = 0, nil = 0
# =====================================================================================

SALTO_FALSO = {"<": "jge", "<=": "jg", ">": "jle", ">=": "jl", "==": "jne", "!=": "je", "===": "jne"}
SALTO_CIERTO = {"<": "jl", "<=": "jle", ">": "jg", ">=": "jge", "==": "je", "!=": "jne", "===": "je"}
SALTO_FALSO_F = {"<": "jae", "<=": "ja", ">": "jbe", ">=": "jb", "==": "jne", "!=": "je"}
SALTO_CIERTO_F = {"<": "jb", "<=": "jbe", ">": "ja", ">=": "jae", "==": "je", "!=": "jne"}
SET_CC = {"<": "setl", "<=": "setle", ">": "setg", ">=": "setge", "==": "sete", "!=": "setne", "===": "sete"}
NOMBRES_ASM = {"eax", "ebx", "ecx", "edx", "esi", "edi", "esp", "ebp", "ax", "bx", "cx", "dx", "al", "bl", "cl",
               "dl", "mov", "add", "sub", "mul", "div", "inc", "dec", "push", "pop", "call", "ret", "jmp", "cmp",
               "and", "or", "not", "xor", "neg", "test", "loop", "int", "db", "dw", "dd", "dq", "times", "equ",
               "section", "global", "extern", "byte", "word", "dword", "qword", "main", "fin_programa", "st0"}


class GeneradorEnsamblador:

    def __init__(self, fuente, lineas_error=()):
        self.fuente = fuente.splitlines()
        self.lineas_error = set(lineas_error)
        self.datos = []
        self.etiquetas_var = {}
        self.cadenas = {}
        self.principal = []
        self.metodos = []
        self.out = self.principal
        self.contador = {}
        self.func = None
        self.ciclos = []
        self.linea_emitida = None
        self.usadas = set(NOMBRES_ASM)
        self.externos = []
        self.formatos = {}

    # ------------------------------------------------------------ emision
    def e(self, instruccion, comentario=None):
        texto = f"    {instruccion}"
        if comentario:
            texto = f"{texto:<34}; {comentario}"
        self.out.append(texto)

    def etq(self, nombre):
        self.out.append(f"{nombre}:")

    def nueva(self, base):
        self.contador[base] = self.contador.get(base, 0) + 1
        return f"{base}_{self.contador[base]}"

    def externo(self, nombre):
        if nombre not in self.externos:
            self.externos.append(nombre)
        return nombre

    def llamar(self, rutina, n_args, comentario=None):
        self.e(f"call {self.externo(rutina)}", comentario)
        if n_args:
            self.e(f"add esp, {4 * n_args}", "limpia los argumentos de la pila")

    def marca(self, n):
        linea = n.linea
        if linea and linea != self.linea_emitida and 0 < linea <= len(self.fuente):
            self.linea_emitida = linea
            self.out.append(f"    ; [linea {linea}] {self.fuente[linea - 1].strip()}")

    @staticmethod
    def limpio(nombre):
        nombre = nombre.replace("?", "_p").replace("!", "_b").replace("=", "_asig")
        return re.sub(r'\W', "_", nombre)

    def etiqueta_unica(self, base):
        nombre, k = base, 1
        while nombre in self.usadas:
            k += 1
            nombre = f"{base}_{k}"
        self.usadas.add(nombre)
        return nombre

    def dato(self, etiqueta, directiva, comentario=None):
        texto = f"    {etiqueta:<14} {directiva}"
        if comentario:
            texto = f"{texto:<44}; {comentario}"
        self.datos.append(texto)

    def variable(self, nombre):
        """Operando de memoria de una variable de Ruby (la crea si no existe)."""
        if self.func is not None:
            if nombre in self.func["locales"]:
                return self.func["locales"][nombre]
            if nombre[0] not in "@$" and not nombre[0].isupper() and nombre not in self.etiquetas_var:
                self.func["n"] += 1
                self.func["locales"][nombre] = f"[ebp-{4 * self.func['n']}]"
                return self.func["locales"][nombre]
        if nombre not in self.etiquetas_var:
            base = self.limpio(nombre.replace("@@", "vc_").replace("@", "vi_").replace("$", "vg_"))
            etiqueta = self.etiqueta_unica(base if base not in self.usadas else base + "_var")
            self.etiquetas_var[nombre] = etiqueta
            self.dato(etiqueta, "dd 0", f"variable {nombre}")
        return f"[{self.etiquetas_var[nombre]}]"

    def temporal(self, base):
        etiqueta = self.etiqueta_unica(self.nueva(base))
        self.dato(etiqueta, "dd 0", "temporal del compilador")
        return f"[{etiqueta}]"

    @staticmethod
    def _db(texto):
        partes, actual = [], ""
        k = 0
        while k < len(texto):
            c = texto[k]
            if c == "\\" and k + 1 < len(texto):
                codigo = {"n": 10, "t": 9, "r": 13, "0": 0}.get(texto[k + 1])
                if codigo is not None:
                    if actual:
                        partes.append('"' + actual + '"')
                        actual = ""
                    partes.append(str(codigo))
                else:
                    actual += texto[k + 1]
                k += 2
                continue
            if c == '"':
                if actual:
                    partes.append('"' + actual + '"')
                    actual = ""
                partes.append("34")
            else:
                actual += c
            k += 1
        if actual:
            partes.append('"' + actual + '"')
        return "db " + ", ".join(partes + ["0"])

    def cadena(self, contenido):
        if contenido not in self.cadenas:
            etiqueta = self.etiqueta_unica(self.nueva("cad"))
            self.cadenas[contenido] = etiqueta
            self.dato(etiqueta, self._db(contenido))
        return self.cadenas[contenido]

    def formato(self, tipo, salto):
        clave = (tipo, salto)
        if clave not in self.formatos:
            etiqueta = self.etiqueta_unica(f"fmt_{tipo}" + ("_nl" if salto else ""))
            patron = {"int": "%d", "str": "%s", "double": "%f"}[tipo]
            self.dato(etiqueta, f'db "{patron}", ' + ("10, 0" if salto else "0"), "formato para printf")
            self.formatos[clave] = etiqueta
        return self.formatos[clave]

    # ------------------------------------------------------------ programa
    def generar(self, ast):
        for s in ast.cuerpo:
            self.sentencia(s)
        lineas = [
            "; ==============================================================================",
            ";  CODIGO ENSAMBLADOR GENERADO  (x86 de 32 bits, sintaxis Intel / NASM)",
            ";  - El resultado de cada expresion queda en EAX.",
            ";  - Variables del programa principal: seccion .data. Variables de un metodo: pila.",
            ";  - Parametros de un metodo: [ebp+8], [ebp+12], ...  Valor de retorno: EAX.",
            ";  - true = 1, false = 0, nil = 0. Las rutinas _rb_* son de la biblioteca de Ruby.",
            ";  - Cada bloque lleva como comentario la linea de Ruby de la que proviene.",
            "; ==============================================================================",
        ]
        if self.lineas_error:
            lineas.append(";  AVISO: el codigo fuente tiene errores (lineas "
                          + ", ".join(map(str, sorted(self.lineas_error))) + ");")
            lineas.append(";  las instrucciones con error no generan codigo.")
        lineas += ["", "section .data"] + (self.datos or ["    ; (sin datos)"])
        lineas += ["", "section .text", "    global _main"]
        if self.externos:
            for k in range(0, len(self.externos), 6):
                lineas.append("    extern " + ", ".join(self.externos[k:k + 6]))
        if self.metodos:
            lineas += ["", "; ------------------------------ metodos (def) ------------------------------"]
            lineas += self.metodos
        lineas += ["", "; ---------------------------- programa principal ---------------------------",
                   "_main:", "    push ebp", "    mov ebp, esp"]
        lineas += self.principal
        lineas += ["fin_programa:", "    mov eax, 0                    ; codigo de salida 0",
                   "    mov esp, ebp", "    pop ebp", "    ret"]
        return "\n".join(lineas)

    def cuerpo(self, sentencias):
        for s in sentencias or []:
            self.sentencia(s)

    def sentencia(self, n):
        if n is None:
            return
        self.marca(n)
        if n.tipo == "error":
            self.e("; (instruccion con error de sintaxis: no se genera codigo)")
            self.cuerpo(n.cuerpo)
            return
        metodo = getattr(self, "s_" + n.tipo, None)
        if metodo is not None:
            metodo(n)
        else:
            self.expr(n)

    # ------------------------------------------------------------ sentencias
    def s_otro(self, n):
        self.e("; (directiva sin codigo)")

    s_decl_c = s_otro

    def s_def(self, n):
        if not n.nombre:
            return
        anterior = (self.out, self.func, self.ciclos, self.linea_emitida)
        self.out, self.ciclos, self.linea_emitida = [], [], None
        etiqueta = self.etiqueta_metodo(n.nombre)
        self.func = {"nombre": n.nombre, "locales": {}, "n": 0, "fin": f"{etiqueta}_fin"}
        normales = [p for p in n.params]
        for k, p in enumerate(normales):
            self.func["locales"][p["nombre"]] = f"[ebp+{8 + 4 * k}]"
        self.out.append("")
        firma = ", ".join(p["nombre"] for p in n.params)
        self.out.append(f"; def {n.nombre}({firma})   [linea {n.linea}]")
        self.etq(etiqueta)
        self.e("push ebp", "guarda la base de la pila del llamador")
        self.e("mov ebp, esp")
        reserva = len(self.out)
        self.out.append(None)
        for k, p in enumerate(normales):
            if p["defecto"] is not None:
                self.e(f"; parametro {p['nombre']} = {self.func['locales'][p['nombre']]} (con valor por defecto)")
            else:
                self.e(f"; parametro {p['nombre']} = {self.func['locales'][p['nombre']]}")
        self.cuerpo(n.cuerpo)
        self.etq(self.func["fin"])
        self.e("mov esp, ebp", "libera las variables locales")
        self.e("pop ebp")
        self.e("ret", "el valor de retorno queda en EAX")
        if self.func["n"]:
            self.out[reserva] = f"    {'sub esp, ' + str(4 * self.func['n']):<30}; espacio para {self.func['n']} variable(s) local(es)"
        else:
            del self.out[reserva]
        self.metodos += self.out
        self.out, self.func, self.ciclos, self.linea_emitida = anterior
        self.e(f"; (el metodo '{n.nombre}' se genera aparte, en la etiqueta {etiqueta})")

    def etiqueta_metodo(self, nombre):
        clave = "def:" + nombre
        if clave not in self.etiquetas_var:
            base = self.limpio(nombre)
            self.etiquetas_var[clave] = self.etiqueta_unica(base if base not in self.usadas else "m_" + base)
        return self.etiquetas_var[clave]

    def s_clase(self, n):
        self.e(f"; clase {n.nombre}: sus metodos se generan como rutinas")
        self.cuerpo(n.cuerpo)

    def s_return(self, n):
        if n.valor is not None:
            self.expr(n.valor)
        else:
            self.e("mov eax, 0", "return sin valor (nil)")
        self.e(f"jmp {self.func['fin'] if self.func else 'fin_programa'}", "return")

    def s_break(self, n):
        if self.ciclos:
            self.e(f"jmp {self.ciclos[-1][1]}", "break: sale del ciclo")
        else:
            self.e("; break fuera de un ciclo (no genera salto)")

    def s_next(self, n):
        if self.ciclos:
            self.e(f"jmp {self.ciclos[-1][0]}", "next: siguiente iteracion")
        else:
            self.e("; next fuera de un ciclo (no genera salto)")

    def s_redo(self, n):
        self.e("; redo / retry: sin traduccion directa")

    s_retry = s_redo

    def s_if(self, n):
        base = self.nueva("unless" if n.negado else "if")
        fin = f"{base}_fin"
        total = len(n.ramas)
        for k, (cond, cuerpo) in enumerate(n.ramas):
            siguiente = f"{base}_rama{k + 2}" if k + 1 < total else (f"{base}_else" if n.sino is not None else fin)
            if k:
                self.etq(f"{base}_rama{k + 1}")
                self.marca(cond)
            if n.negado:
                self.salto_cierto(cond, siguiente)
            else:
                self.salto_falso(cond, siguiente)
            self.cuerpo(cuerpo)
            if k + 1 < total or n.sino is not None:
                self.e(f"jmp {fin}")
        if n.sino is not None:
            self.etq(f"{base}_else")
            self.cuerpo(n.sino)
        self.etq(fin)

    def s_while(self, n):
        base = self.nueva("until" if n.negado else "while")
        inicio, fin = f"{base}_inicio", f"{base}_fin"
        self.etq(inicio)
        if n.negado:
            self.salto_cierto(n.cond, fin)
        else:
            self.salto_falso(n.cond, fin)
        self.ciclos.append((inicio, fin))
        self.cuerpo(n.cuerpo)
        self.ciclos.pop()
        self.e(f"jmp {inicio}", "repite el ciclo")
        self.etq(fin)

    def s_do_while(self, n):
        base = self.nueva("dowhile")
        inicio, cond, fin = f"{base}_inicio", f"{base}_cond", f"{base}_fin"
        self.etq(inicio)
        self.ciclos.append((cond, fin))
        self.cuerpo(n.cuerpo)
        self.ciclos.pop()
        self.etq(cond)
        if n.cond is not None and n.cond.tipo != "error":
            self.out.append(f"    ; [linea {n.linea_fin}] condicion del do-while (se evalua DESPUES del cuerpo)")
            if n.negado:
                self.salto_falso(n.cond, inicio)
            else:
                self.salto_cierto(n.cond, inicio)
        self.etq(fin)

    def s_for(self, n):
        base = self.nueva("for")
        inicio, sig, fin = f"{base}_inicio", f"{base}_sig", f"{base}_fin"
        it = n.iterable
        while it is not None and it.tipo == "paren":
            it = it.expr
        if it is None or it.tipo == "error" or not n.vars:
            self.e("; (cabecera del for con error: no se genera codigo)")
            self.cuerpo(n.cuerpo)
            return
        var = self.variable(n.vars[0])
        paso = None
        rango = it if it.tipo == "rango" else None
        if it.tipo == "llamada" and it.nombre == "step" and it.receptor is not None and it.args:
            r = it.receptor
            while r.tipo == "paren":
                r = r.expr
            if r.tipo == "rango":
                rango, paso = r, it.args[0]
        if rango is not None:
            self.ciclo_rango(var, rango.ini, rango.fin, rango.excl, paso, n.cuerpo, inicio, sig, fin)
        else:
            self.ciclo_coleccion(var, None, it, n.cuerpo, inicio, sig, fin)

    def ciclo_rango(self, var, ini, lim, excl, paso, cuerpo, inicio, sig, fin, descendente=False):
        self.expr(ini)
        self.e(f"mov {var}, eax", "valor inicial de la variable del ciclo")
        self.etq(inicio)
        simple = self.operando(lim)
        if simple is not None:
            self.e(f"mov eax, {var}")
            self.e(f"cmp eax, {simple}", "compara con el limite")
        else:
            self.expr(lim)
            self.e("mov ebx, eax")
            self.e(f"mov eax, {var}")
            self.e("cmp eax, ebx", "compara con el limite")
        if descendente:
            self.e(f"jl {fin}", "termina cuando baja del limite")
        else:
            self.e(f"{'jge' if excl else 'jg'} {fin}", "termina cuando pasa del limite")
        self.ciclos.append((sig, fin))
        self.cuerpo(cuerpo)
        self.ciclos.pop()
        self.etq(sig)
        if paso is not None:
            self.expr(paso)
            self.e(f"add {var}, eax", "avance (step)")
        elif descendente:
            self.e(f"dec dword {var}", "avance: -1")
        else:
            self.e(f"inc dword {var}", "avance: +1")
        self.e(f"jmp {inicio}")
        self.etq(fin)

    def ciclo_coleccion(self, var, var_indice, coleccion, cuerpo, inicio, sig, fin):
        indice = self.variable(var_indice) if var_indice else self.temporal("indice")
        arreglo = self.temporal("arreglo")
        self.expr(coleccion)
        self.e(f"mov {arreglo}, eax", "direccion de la coleccion")
        self.e(f"mov dword {indice}, 0", "indice = 0")
        self.etq(inicio)
        self.e(f"push dword {arreglo}")
        self.llamar("_rb_length", 1, "eax = numero de elementos")
        self.e(f"mov ebx, {indice}")
        self.e("cmp ebx, eax")
        self.e(f"jge {fin}", "termina al recorrer todos los elementos")
        self.e(f"mov esi, {arreglo}")
        self.e("mov eax, [esi+ebx*4]", "elemento actual")
        self.e(f"mov {var}, eax")
        self.ciclos.append((sig, fin))
        self.cuerpo(cuerpo)
        self.ciclos.pop()
        self.etq(sig)
        self.e(f"inc dword {indice}")
        self.e(f"jmp {inicio}")
        self.etq(fin)

    def s_case(self, n):
        base = self.nueva("case")
        fin = f"{base}_fin"
        temp = None
        if n.sujeto is not None and n.sujeto.tipo != "error":
            temp = self.temporal("case_valor")
            self.expr(n.sujeto)
            self.e(f"mov {temp}, eax", "valor que se compara en cada when")
        es_cadena = n.sujeto is not None and n.sujeto.tipo_dato == "str"
        for k, w in enumerate(n.whens):
            destino = f"{base}_when{k + 1}"
            self.marca(w)
            for v in w.valores:
                r = v
                while r.tipo == "paren":
                    r = r.expr
                if temp is None:
                    self.salto_cierto(v, destino)
                elif r.tipo == "rango":
                    fuera = self.nueva("fuera_rango")
                    self.expr(r.ini)
                    self.e(f"cmp {temp}, eax")
                    self.e(f"jl {fuera}")
                    self.expr(r.fin)
                    self.e(f"cmp {temp}, eax")
                    self.e(f"{'jl' if r.excl else 'jle'} {destino}", "dentro del rango")
                    self.etq(fuera)
                elif es_cadena or v.tipo_dato == "str":
                    self.expr(v)
                    self.e("push eax")
                    self.e(f"push dword {temp}")
                    self.llamar("_strcmp", 2, "compara las cadenas")
                    self.e("cmp eax, 0")
                    self.e(f"je {destino}")
                else:
                    simple = self.operando(v)
                    if simple is None or simple.startswith("["):
                        self.expr(v)
                        simple = "eax"
                    self.e(f"cmp dword {temp}, {simple}")
                    self.e(f"je {destino}")
        self.e(f"jmp {base}_else" if n.sino is not None else f"jmp {fin}", "ningun when coincide")
        for k, w in enumerate(n.whens):
            self.etq(f"{base}_when{k + 1}")
            self.cuerpo(w.cuerpo)
            self.e(f"jmp {fin}", "en Ruby no hay fall-through")
        if n.sino is not None:
            self.etq(f"{base}_else")
            self.cuerpo(n.sino)
        self.etq(fin)

    def s_begin(self, n):
        self.cuerpo(n.cuerpo)
        for r in n.rescates or []:
            salto = self.nueva("fin_rescue")
            self.e(f"jmp {salto}", "sin excepcion: salta el rescue")
            self.out.append(f"    ; [linea {r.linea}] rescue: manejador de excepciones")
            self.cuerpo(r.cuerpo)
            self.etq(salto)
        self.cuerpo(n.sino)
        self.cuerpo(n.asegurar)

    def s_asignacion_multiple(self, n):
        for v in n.valores:
            self.expr(v)
            self.e("push eax")
        for d in reversed(n.destinos[:len(n.valores)]):
            self.e("pop eax")
            if d.tipo == "ident":
                self.e(f"mov {self.variable(d.nombre)}, eax")
            elif d.tipo == "indice":
                self.guardar_indice(d)

    # ------------------------------------------------------------ condiciones
    @staticmethod
    def _sin_parentesis(n):
        while n is not None and n.tipo == "paren":
            n = n.expr
        return n

    def comparar(self, n):
        """Emite la comparacion de n (binario relacional). Devuelve True si se compararon Float."""
        flotante = "double" in (n.izq.tipo_dato, n.der.tipo_dato)
        if flotante:
            self.expr_float(n.der)
            self.e("push eax")
            self.expr_float(n.izq)
            self.e("push eax")
            self.e("fld dword [esp+4]", "st0 = operando derecho")
            self.e("fld dword [esp]", "st0 = operando izquierdo")
            self.e("add esp, 8")
            self.e("fcomip st0, st1", "compara los Float")
            self.e("fstp st0")
            return True
        if "str" in (n.izq.tipo_dato, n.der.tipo_dato) and n.op in ("==", "!=", "<", ">", "<=", ">="):
            self.expr(n.der)
            self.e("push eax")
            self.expr(n.izq)
            self.e("push eax")
            self.llamar("_strcmp", 2, "compara las cadenas")
            self.e("cmp eax, 0")
            return False
        simple = self.operando(n.der)
        if simple is not None:
            self.expr(n.izq)
            self.e(f"cmp eax, {simple}")
        else:
            self.expr(n.izq)
            self.e("push eax")
            self.expr(n.der)
            self.e("mov ebx, eax")
            self.e("pop eax")
            self.e("cmp eax, ebx")
        return False

    def salto_falso(self, cond, etiqueta):
        c = self._sin_parentesis(cond)
        if c is None or c.tipo == "error":
            self.e("; (condicion con error: no se genera codigo)")
        elif c.tipo == "binario" and c.op in SALTO_FALSO:
            flotante = self.comparar(c)
            self.e(f"{(SALTO_FALSO_F if flotante else SALTO_FALSO)[c.op]} {etiqueta}", "salta si la condicion es falsa")
        elif c.tipo == "logico" and c.op == "&&":
            self.salto_falso(c.izq, etiqueta)
            self.salto_falso(c.der, etiqueta)
        elif c.tipo == "logico" and c.op == "||":
            cierto = self.nueva("cierto")
            self.salto_cierto(c.izq, cierto)
            self.salto_falso(c.der, etiqueta)
            self.etq(cierto)
        elif c.tipo == "unario" and c.op == "!":
            self.salto_cierto(c.valor, etiqueta)
        elif c.tipo == "bool":
            if not c.valor:
                self.e(f"jmp {etiqueta}", "condicion siempre falsa")
        else:
            self.expr(c)
            self.e("cmp eax, 0")
            self.e(f"je {etiqueta}", "salta si es false o nil")

    def salto_cierto(self, cond, etiqueta):
        c = self._sin_parentesis(cond)
        if c is None or c.tipo == "error":
            self.e("; (condicion con error: no se genera codigo)")
        elif c.tipo == "binario" and c.op in SALTO_CIERTO:
            flotante = self.comparar(c)
            self.e(f"{(SALTO_CIERTO_F if flotante else SALTO_CIERTO)[c.op]} {etiqueta}",
                   "salta si la condicion es verdadera")
        elif c.tipo == "logico" and c.op == "||":
            self.salto_cierto(c.izq, etiqueta)
            self.salto_cierto(c.der, etiqueta)
        elif c.tipo == "logico" and c.op == "&&":
            falso = self.nueva("falso")
            self.salto_falso(c.izq, falso)
            self.salto_cierto(c.der, etiqueta)
            self.etq(falso)
        elif c.tipo == "unario" and c.op == "!":
            self.salto_falso(c.valor, etiqueta)
        elif c.tipo == "bool":
            if c.valor:
                self.e(f"jmp {etiqueta}", "condicion siempre verdadera")
        else:
            self.expr(c)
            self.e("cmp eax, 0")
            self.e(f"jne {etiqueta}", "salta si es verdadero")

    # ------------------------------------------------------------ expresiones
    def operando(self, n):
        """Operando inmediato o de memoria si n es un entero o una variable simple; si no, None."""
        n = self._sin_parentesis(n)
        if n is None:
            return None
        if n.tipo == "numero" and "." not in n.valor:
            return str(int(n.valor))
        if n.tipo == "unario" and n.op == "-" and n.valor.tipo == "numero" and "." not in n.valor.valor:
            return str(-int(n.valor.valor))
        if n.tipo == "bool":
            return "1" if n.valor else "0"
        if n.tipo == "ident" and n.info is not None and n.tipo_dato != "double":
            return self.variable(n.nombre)
        return None

    def expr_float(self, n):
        self.expr(n)
        if n.tipo_dato != "double":
            self.e("push eax")
            self.e("fild dword [esp]", "convierte el entero a Float")
            self.e("fstp dword [esp]")
            self.e("pop eax")

    def expr(self, n):
        if n is None:
            self.e("mov eax, 0", "nil")
            return
        metodo = getattr(self, "x_" + n.tipo, None)
        if metodo is None:
            if getattr(self, "s_" + n.tipo, None) is not None:
                getattr(self, "s_" + n.tipo)(n)
            else:
                self.e(f"; ({n.tipo}: sin traduccion directa)")
            return
        metodo(n)

    def x_error(self, n):
        self.e("; (expresion con error de sintaxis: no se genera codigo)")

    def x_numero(self, n):
        if "." in n.valor:
            etiqueta = self.etiqueta_unica(self.nueva("flt"))
            self.dato(etiqueta, f"dd {n.valor.replace('_', '')}", "constante Float")
            self.e(f"mov eax, [{etiqueta}]", f"Float {n.valor}")
        else:
            self.e(f"mov eax, {int(n.valor)}")

    def x_cadena(self, n):
        contenido = n.valor[1:-1]
        if n.interp:
            formato, pos, k = "", 0, 0
            while True:
                ini = contenido.find("#{", pos)
                if ini == -1 or k >= len(n.interp):
                    formato += contenido[pos:]
                    break
                fin = contenido.find("}", ini)
                tipo = n.interp[k].tipo_dato
                formato += contenido[pos:ini] + {"int": "%d", "double": "%f"}.get(tipo, "%s")
                pos, k = fin + 1, k + 1
            for e in reversed(n.interp):
                self.expr(e)
                self.e("push eax", f"valor de #{{{e.texto}}}")
            self.e(f"push {self.cadena(formato)}", "formato de la cadena interpolada")
            self.llamar("_rb_interpolar", len(n.interp) + 1, "eax = direccion de la cadena resultante")
        else:
            self.e(f"mov eax, {self.cadena(contenido)}", "direccion de la cadena")

    def x_simbolo(self, n):
        self.e(f"mov eax, {self.cadena(n.valor)}", f"simbolo {n.valor}")

    def x_bool(self, n):
        self.e(f"mov eax, {1 if n.valor else 0}", "true" if n.valor else "false")

    def x_nil(self, n):
        self.e("mov eax, 0", "nil")

    def x_self(self, n):
        self.e("mov eax, [ebp+8]" if self.func else "mov eax, 0", "self")

    def x_defined(self, n):
        self.e("mov eax, 1", "defined?")

    def x_paren(self, n):
        self.expr(n.expr)

    def x_splat(self, n):
        self.expr(n.valor)

    def x_par(self, n):
        self.expr(n.valor)

    def x_ident(self, n):
        if n.info is None and n.nombre[0] not in "@$" and not n.nombre[0].isupper():
            self.x_llamada(Nodo("llamada", n.linea, receptor=None, nombre=n.nombre, args=[], tipo_dato=n.tipo_dato))
            return
        if n.info is None and n.nombre[0].isupper():
            self.e(f"mov eax, {self.cadena(n.nombre)}", f"referencia a la constante/clase {n.nombre}")
            return
        self.e(f"mov eax, {self.variable(n.nombre)}", f"valor de {n.nombre}")

    def x_arreglo(self, n):
        estaticos, valores = True, []
        for el in n.elementos:
            s = self._sin_parentesis(el)
            if s.tipo == "numero":
                valores.append(s.valor.replace("_", ""))
            elif s.tipo == "unario" and s.op == "-" and s.valor.tipo == "numero":
                valores.append("-" + s.valor.valor)
            elif s.tipo == "cadena" and not s.interp:
                valores.append(self.cadena(s.valor[1:-1]))
            elif s.tipo in ("bool", "nil"):
                valores.append("1" if s.valor else "0")
            else:
                estaticos = False
                valores.append("0")
        etiqueta = self.etiqueta_unica(self.nueva("arreglo"))
        total = len(n.elementos)
        if total:
            self.dato(etiqueta, "dd " + ", ".join(valores), f"arreglo de {total} elemento(s) de 4 bytes")
        else:
            self.dato(etiqueta, "dd 0", "arreglo vacio")
        self.dato(etiqueta + "_tam", f"dd {total}", "numero de elementos")
        if not estaticos:
            for k, el in enumerate(n.elementos):
                s = self._sin_parentesis(el)
                if s.tipo in ("numero", "bool", "nil") or (s.tipo == "cadena" and not s.interp):
                    continue
                self.expr(el)
                self.e(f"mov [{etiqueta}+{4 * k}], eax", f"elemento [{k}] calculado al ejecutar")
        self.e(f"mov eax, {etiqueta}", "direccion del primer elemento del arreglo")

    def x_hash(self, n):
        for k, v in reversed(n.pares):
            self.expr(v)
            self.e("push eax")
            self.expr(k)
            self.e("push eax")
        self.e(f"push {len(n.pares)}", "numero de pares clave => valor")
        self.llamar("_rb_hash_nuevo", 2 * len(n.pares) + 1, "eax = direccion del hash")

    def x_rango(self, n):
        self.expr(n.fin)
        self.e("push eax")
        self.expr(n.ini)
        self.e("push eax")
        self.llamar("_rb_rango_nuevo", 2, "eax = objeto Range")

    def x_indice(self, n):
        simple = self.operando(n.indice)
        self.expr(n.base)
        if n.base.tipo_dato == "hash":
            self.e("push eax")
            self.expr(n.indice)
            self.e("push eax")
            self.llamar("_rb_hash_leer", 2, "eax = valor de la clave")
            return
        if simple is not None and not simple.startswith("["):
            self.e("mov esi, eax", "esi = direccion del arreglo")
            self.e(f"mov eax, [esi+{4 * int(simple)}]" if int(simple) >= 0 else f"mov ebx, {simple}",
                   f"elemento [{simple}] (4 bytes por elemento)" if int(simple) >= 0 else "indice negativo")
            if int(simple) < 0:
                self.e("push ebx")
                self.e("push esi")
                self.llamar("_rb_elemento", 2, "indice negativo: cuenta desde el final")
            return
        self.e("push eax", "guarda la direccion del arreglo")
        self.expr(n.indice)
        self.e("mov ebx, eax", "ebx = indice")
        self.e("pop esi", "esi = direccion del arreglo")
        self.e("mov eax, [esi+ebx*4]", "elemento [indice]")

    def guardar_indice(self, d):
        """Guarda EAX en d.base[d.indice]."""
        self.e("push eax", "valor que se va a guardar")
        self.expr(d.indice)
        self.e("push eax", "indice")
        self.expr(d.base)
        self.e("mov esi, eax", "esi = direccion del arreglo")
        self.e("pop ebx", "ebx = indice")
        self.e("pop eax", "eax = valor")
        self.e("mov [esi+ebx*4], eax", "arreglo[indice] = valor")

    def x_asignacion(self, n):
        d = n.destino
        if n.op != "=":
            op = n.op[:-1]
            if op in ("||", "&&"):
                fin = self.nueva("asig")
                self.expr(d)
                self.e("cmp eax, 0")
                self.e(f"{'jne' if op == '||' else 'je'} {fin}", f"'{n.op}': conserva el valor actual")
                self.expr(n.valor)
                self.almacenar(d)
                self.etq(fin)
                return
            falso = Nodo("binario", n.linea, op=op, izq=d, der=n.valor, tipo_dato=n.tipo_dato)
            if d.tipo_dato is None and d.tipo == "ident":
                d.tipo_dato = n.tipo_dato
            self.x_binario(falso)
        else:
            self.expr(n.valor)
        self.almacenar(d)

    def almacenar(self, d):
        if d.tipo == "ident":
            self.e(f"mov {self.variable(d.nombre)}, eax", f"{d.nombre} = resultado")
        elif d.tipo == "indice":
            self.guardar_indice(d)
        elif d.tipo == "llamada":
            self.e("push eax")
            self.expr(d.receptor)
            self.e("push eax")
            self.llamar(f"_rb_{self.limpio(d.nombre)}_asig", 2, f"atributo .{d.nombre} = valor")

    def x_unario(self, n):
        self.expr(n.valor)
        if n.op == "-":
            if n.valor.tipo_dato == "double":
                self.e("xor eax, 0x80000000", "cambia el signo del Float")
            else:
                self.e("neg eax", "cambia el signo")
        elif n.op == "!":
            self.e("cmp eax, 0")
            self.e("sete al", "negacion logica")
            self.e("movzx eax, al")
        elif n.op == "~":
            self.e("not eax")

    def x_logico(self, n):
        fin = self.nueva("logico")
        self.expr(n.izq)
        self.e("cmp eax, 0")
        self.e(f"{'je' if n.op == '&&' else 'jne'} {fin}", f"'{n.op}' en cortocircuito")
        self.expr(n.der)
        self.etq(fin)

    def x_ternario(self, n):
        base = self.nueva("ternario")
        self.salto_falso(n.cond, f"{base}_no")
        self.expr(n.si)
        self.e(f"jmp {base}_fin")
        self.etq(f"{base}_no")
        self.expr(n.no)
        self.etq(f"{base}_fin")

    def x_binario(self, n):
        op = n.op
        ti, td = n.izq.tipo_dato, n.der.tipo_dato
        if op in SET_CC:
            flotante = self.comparar(n)
            cc = SET_CC[op]
            if flotante:
                cc = {"setl": "setb", "setle": "setbe", "setg": "seta", "setge": "setae"}.get(cc, cc)
            self.e(f"{cc} al", "1 si se cumple, 0 si no")
            self.e("movzx eax, al")
            return
        if op == "<<" and ti != "int":
            self.expr(n.der)
            self.e("push eax", "elemento que se agrega")
            self.expr(n.izq)
            self.e("push eax", "arreglo o cadena destino")
            self.llamar("_rb_agregar", 2, "operador << (agrega al final)")
            return
        if ti == "str" or td == "str" or ti == "array":
            rutina = {"+": "_rb_concatenar", "*": "_rb_repetir", "-": "_rb_diferencia", "%": "_rb_formato"}.get(op)
            if rutina:
                self.expr(n.der)
                self.e("push eax")
                self.expr(n.izq)
                self.e("push eax")
                self.llamar(rutina, 2, f"operador '{op}' entre {NOMBRE_TIPO.get(ti, 'objetos')}")
                return
        if "double" in (ti, td) and op in ("+", "-", "*", "/"):
            self.expr_float(n.izq)
            self.e("push eax")
            self.expr_float(n.der)
            self.e("push eax")
            self.e("fld dword [esp+4]", "st0 = operando izquierdo")
            self.e(f"{ {'+': 'fadd', '-': 'fsub', '*': 'fmul', '/': 'fdiv'}[op] } dword [esp]", f"operacion Float '{op}'")
            self.e("add esp, 4")
            self.e("fstp dword [esp]")
            self.e("pop eax", "eax = resultado Float (32 bits)")
            return
        if op == "**" or ("double" in (ti, td) and op == "%"):
            self.expr(n.der)
            self.e("push eax")
            self.expr(n.izq)
            self.e("push eax")
            self.llamar("_rb_potencia" if op == "**" else "_rb_modulo_float", 2, f"operador '{op}'")
            return
        simple = self.operando(n.der)
        self.expr(n.izq)
        if simple is None:
            self.e("push eax", "guarda el operando izquierdo")
            self.expr(n.der)
            self.e("mov ebx, eax", "ebx = operando derecho")
            self.e("pop eax", "eax = operando izquierdo")
            simple = "ebx"
        if op == "+":
            self.e(f"add eax, {simple}", "suma")
        elif op == "-":
            self.e(f"sub eax, {simple}", "resta")
        elif op == "*":
            self.e(f"imul eax, {simple}", "multiplicacion")
        elif op in ("/", "%"):
            if simple != "ebx":
                self.e(f"mov ebx, {simple}", "divisor")
            self.e("cdq", "extiende el signo de EAX en EDX")
            self.e("idiv ebx", "eax = cociente, edx = residuo")
            if op == "%":
                self.e("mov eax, edx", "el modulo es el residuo")
        elif op in ("&", "|", "^"):
            self.e(f"{ {'&': 'and', '|': 'or', '^': 'xor'}[op] } eax, {simple}")
        elif op in ("<<", ">>"):
            self.e(f"mov ecx, {simple}")
            self.e(f"{'shl' if op == '<<' else 'sar'} eax, cl", "desplazamiento de bits")
        elif op == "<=>":
            self.e(f"sub eax, {simple}", "comparacion <=> (negativo, cero o positivo)")
        else:
            self.e(f"; operador '{op}' sin traduccion directa")

    # ------------------------------------------------------------ llamadas
    def imprimir(self, arg, salto):
        tipo = arg.tipo_dato
        self.expr(arg)
        if tipo == "double":
            self.e("push eax")
            self.e("fld dword [esp]", "printf necesita el Float como double (8 bytes)")
            self.e("sub esp, 4")
            self.e("fstp qword [esp]")
            self.e(f"push {self.formato('double', salto)}")
            self.llamar("_printf", 3)
        elif tipo in ("int", "str"):
            self.e("push eax", "valor a imprimir")
            self.e(f"push {self.formato(tipo, salto)}")
            self.llamar("_printf", 2)
        else:
            self.e("push eax", "valor a imprimir")
            rutina = "_rb_puts" if salto else "_rb_print"
            nota = "arreglo" if tipo == "array" else "tipo conocido al ejecutar"
            self.llamar(rutina, 1, f"imprime ({nota})")

    def x_llamada(self, n):
        nombre = n.nombre
        if n.receptor is not None:
            self.llamada_con_receptor(n)
            return
        if nombre in ("puts", "print", "p"):
            if not n.args:
                self.e(f"push {self.cadena('')}")
                self.e(f"push {self.formato('str', True)}")
                self.llamar("_printf", 2, "imprime un salto de linea")
            for a in n.args:
                self.imprimir(a, nombre != "print")
            return
        if nombre == "gets":
            self.llamar("_rb_gets", 0, "lee una linea del teclado; eax = direccion de la cadena")
            return
        if nombre == "loop" and n.bloque is not None:
            base = self.nueva("loop")
            self.etq(f"{base}_inicio")
            self.ciclos.append((f"{base}_inicio", f"{base}_fin"))
            self.cuerpo(n.bloque.cuerpo)
            self.ciclos.pop()
            self.e(f"jmp {base}_inicio", "loop do: repite siempre (sale con break)")
            self.etq(f"{base}_fin")
            return
        if nombre == "exit":
            self.e("jmp fin_programa", "exit")
            return
        if nombre in ("yield",):
            for a in reversed(n.args):
                self.expr(a)
                self.e("push eax")
            self.llamar("_rb_yield", len(n.args), "ejecuta el bloque recibido")
            return
        for a in reversed(n.args):
            self.expr(a)
            self.e("push eax", "argumento")
        if n.metodo_usuario or ("def:" + nombre) in self.etiquetas_var:
            self.e(f"call {self.etiqueta_metodo(nombre)}", f"llama al metodo {nombre}")
            if n.args:
                self.e(f"add esp, {4 * len(n.args)}", "limpia los argumentos de la pila")
        else:
            self.llamar("_rb_" + self.limpio(nombre), len(n.args), f"rutina de Ruby '{nombre}'")
        if n.bloque is not None:
            self.bloque_generico(n.bloque, nombre)

    def bloque_generico(self, b, nombre):
        base = self.nueva("bloque")
        self.e(f"jmp {base}_fin", "salta el cuerpo del bloque")
        self.etq(base)
        self.e(f"; cuerpo del bloque |{', '.join(b.params or [])}| de '{nombre}' (se ejecuta por cada elemento)")
        for k, p in enumerate(b.params or []):
            self.e(f"mov eax, [esp+{4 * (k + 1)}]")
            self.e(f"mov {self.variable(p)}, eax", f"parametro del bloque {p}")
        self.cuerpo(b.cuerpo)
        self.e("ret")
        self.etq(f"{base}_fin")

    def llamada_con_receptor(self, n):
        nombre, r, b = n.nombre, n.receptor, n.bloque
        rs = self._sin_parentesis(r)
        if b is not None and nombre in ("times", "upto", "downto", "each", "each_with_index", "step", "each_char"):
            base = self.nueva(nombre)
            inicio, sig, fin = f"{base}_inicio", f"{base}_sig", f"{base}_fin"
            params = b.params or []
            if nombre == "times":
                var = self.variable(params[0]) if params else self.temporal("contador")
                limite = Nodo("paren", n.linea, expr=r, tipo_dato="int")
                cero = Nodo("numero", n.linea, valor="0", tipo_dato="int")
                self.ciclo_rango(var, cero, limite, True, None, b.cuerpo, inicio, sig, fin)
                return
            if nombre in ("upto", "downto") and n.args:
                var = self.variable(params[0]) if params else self.temporal("contador")
                self.ciclo_rango(var, r, n.args[0], False, None, b.cuerpo, inicio, sig, fin, nombre == "downto")
                return
            if nombre in ("each", "step") and rs.tipo == "rango":
                var = self.variable(params[0]) if params else self.temporal("contador")
                paso = n.args[0] if nombre == "step" and n.args else None
                self.ciclo_rango(var, rs.ini, rs.fin, rs.excl, paso, b.cuerpo, inicio, sig, fin)
                return
            if nombre in ("each", "each_with_index", "each_char"):
                var = self.variable(params[0]) if params else self.temporal("elemento")
                indice = params[1] if nombre == "each_with_index" and len(params) > 1 else None
                self.ciclo_coleccion(var, indice, r, b.cuerpo, inicio, sig, fin)
                return
        if nombre in ("length", "size") and not n.args and r.tipo_dato == "str":
            self.expr(r)
            self.e("push eax")
            self.llamar("_strlen", 1, "longitud de la cadena")
            return
        if nombre == "to_i" and r.tipo_dato in ("str", None, "desconocido"):
            self.expr(r)
            self.e("push eax")
            self.llamar("_atoi", 1, "convierte la cadena a entero")
            return
        if nombre in ("to_i", "to_f") and r.tipo_dato in ("int", "double"):
            self.expr(r)
            if nombre == "to_f" and r.tipo_dato == "int":
                self.e("push eax")
                self.e("fild dword [esp]", "entero -> Float")
                self.e("fstp dword [esp]")
                self.e("pop eax")
            elif nombre == "to_i" and r.tipo_dato == "double":
                self.e("push eax")
                self.e("fld dword [esp]", "Float -> entero (trunca)")
                self.e("fisttp dword [esp]")
                self.e("pop eax")
            return
        if b is not None:
            self.bloque_generico(b, nombre)
            self.e(f"push {self.contador_actual('bloque')}", "direccion del bloque")
        for a in reversed(n.args):
            self.expr(a)
            self.e("push eax", "argumento")
        self.expr(r)
        self.e("push eax", "receptor (objeto sobre el que se llama el metodo)")
        total = len(n.args) + 1 + (1 if b is not None else 0)
        self.llamar("_rb_" + self.limpio(nombre), total, f"metodo .{nombre} de la biblioteca de Ruby")

    def contador_actual(self, base):
        return f"{base}_{self.contador.get(base, 0)}"

    def x_lambda(self, n):
        base = self.nueva("lambda")
        self.e(f"jmp {base}_fin")
        self.etq(base)
        self.cuerpo(n.cuerpo)
        self.e("ret")
        self.etq(f"{base}_fin")
        self.e(f"mov eax, {base}", "direccion de la lambda")


def generar_ensamblador(ast, fuente, lineas_error=()):
    try:
        return GeneradorEnsamblador(fuente, lineas_error).generar(ast)
    except Exception as error:      # el generador nunca debe tumbar la interfaz
        return f"; No se pudo generar el ensamblador: {type(error).__name__}: {error}"


EJEMPLOS_SWITCH = [
    ("1. Correcto",
     'x = 2\ncase x\nwhen 1\n  puts "uno"\nwhen 2, 3\n  puts "dos o tres"\nelse\n  puts "otro"\nend\n'),
    ("2. Sintaxis: case sin variable",
     'case\nwhen 1\n  puts "uno"\nend\n'),
    ("3. Sintaxis: falta end (cierre)",
     'x = 1\ncase x\nwhen 1\n  puts "uno"\n'),
    ("4. Sintaxis: when sin then",
     'x = 1\ncase x\nwhen 1 puts "uno"\nend\n'),
    ("5. Semantica: (x) case",
     'x = 1\n(x) case\nwhen 1\n  puts "uno"\nend\n'),
    ("6. Semantica: break antes de when",
     'x = 1\ncase x\nwhen 1\n  puts "uno"\n  break when 2\n  puts "dos"\nend\n'),
    ("7. Semantica: then antes del valor",
     'x = 1\ncase x\nwhen then puts "uno"\nend\n'),
    ("8. Semantica: else / break mal ubicados",
     'x = 1\ncase x\nwhen 1\n  puts "uno"\n  break\nelse\n  puts "otro"\nwhen 2\n  puts "dos"\nend\n'),
]

EJEMPLOS_FOR = [
    ("1. Correcto: for x in rango do",
     'suma = 0\nfor x in 0...5 do\n  suma += x\nend\nputs suma\n'),
    ("2. Correcto: step y lista",
     'for i in (0..10).step(2) do\n  puts i\nend\nnombres = ["ana", "luis"]\nfor n in nombres\n  puts n\nend\n'),
    ("3. Sintaxis: falta end (cierre)",
     'for x in 0...5 do\n  puts x\n'),
    ("4. Sintaxis: falta 'in'",
     'for x 0...5 do\n  puts x\nend\n'),
    ("5. Sintaxis: rango incompleto",
     'for x in 0.. do\n  puts x\nend\n'),
    ("6. Sintaxis: falta 'do' en la misma linea",
     'for x in 0...5 puts x\nend\n'),
    ("7. Sintaxis: for estilo C (no valido en Ruby)",
     'for (int x = 0; x < 5; x++) {\n  puts x\n}\n'),
    ("8. Semantica: variable y rango intercambiados",
     'x = 0\nfor 0...5 in x do\n  puts x\nend\n'),
    ("9. Semantica: 'for' despues del rango",
     'x in 0...5 for\n  puts x\nend\n'),
    ("10. Semantica: 'do' antes de 'in'",
     'for x do in 0...5\n  puts x\nend\n'),
    ("11. Semantica: tipos (inicio Float, mezcla, no iterable)",
     'for z in 1.5..4 do\n  puts z\nend\nfor x in 1.."z" do\n  puts x\nend\nfor y in 5 do\n  puts y\nend\n'),
    ("12. Advertencias: rango vacio, step 0, variable modificada",
     'for i in 5..0 do\n  puts i\nend\nfor j in (0..10).step(0) do\n  puts j\nend\nfor k in 0...3 do\n  k = k + 1\nend\nfor m in 0...3 do\nend\n'),
]

EJEMPLOS_WHILE = [
    ("1. Correcto: while con if anidado",
     'x = 0\nwhile x < 5 do\n  if x == 1\n    puts x\n  end\n  x += 1\nend\n'),
    ("2. Correcto: if/elsif/else y break",
     'i = 10\nwhile i > 0\n  if i % 2 == 0 then\n    puts "par"\n  elsif i == 3\n    break\n  else\n    puts "impar"\n  end\n  i -= 1\nend\n'),
    ("3. Sintaxis: falta 'end' del if anidado",
     'x = 0\nwhile x < 5 do\n  if x == 1\n    puts x\n  x += 1\nend\n'),
    ("4. Sintaxis: falta 'end' del while",
     'x = 0\nwhile x < 5 do\n  if x == 1\n    puts x\n  end\n  x += 1\n'),
    ("5. Sintaxis: condicion incompleta",
     'x = 0\nwhile x < do\n  if x 1\n    puts x\n  end\n  x += 1\nend\n'),
    ("6. Sintaxis: falta 'then' y falta ';'",
     'x = 0\nwhile x < 5 do\n  if x == 1 puts x\n  end\n  puts x x += 1\nend\n'),
    ("7. Sintaxis: llaves y mayusculas de C",
     'x = 0\nWhile (x < 5) {\n  If (x == 1) {\n    puts x\n  }\n  x += 1\n}\n'),
    ("8. Semantica: orden invertido",
     'x = 0\n(x < 5) while do\n  (x == 1) if\n    x puts\n  end\n  x += 1\nend\n'),
    ("9. Semantica: '=' en lugar de '==' y tipos",
     'x = 0\nnombre = "ana"\nwhile x = 5 do\n  if nombre > 3\n    puts nombre\n  end\n  x += 1\nend\n'),
    ("10. Semantica: falta el avance (ciclo infinito)",
     'x = 0\nwhile x < 5 do\n  if x == 1\n    puts x\n  end\nend\n'),
    ("11. Semantica: flujo (if imposible, avance contrario, condicion falsa)",
     'x = 0\nwhile x < 5 do\n  if x == 10\n    puts x\n  end\n  x -= 1\nend\ny = 8\nwhile y < 3 do\n  if y > 0\n    puts y\n  end\n  y += 1\nend\n'),
    ("12. Semantica: break fuera de ciclo y else en while",
     'x = 0\nif x == 0\n  break\nend\nwhile x < 3 do\n  x += 1\nelse\n  puts x\nend\n'),
]

EJEMPLOS_DOWHILE = [
    ("1. Correcto: begin ... end while",
     'x = 0\nbegin\n  puts x\n  x += 1\nend while x < 5\n'),
    ("2. Correcto: begin ... end until",
     'intentos = 0\nbegin\n  intentos += 1\n  puts "Intento #{intentos}"\nend until intentos >= 3\n'),
    ("3. Correcto: loop do con break al final",
     'n = 10\nloop do\n  puts n\n  n -= 2\n  break if n <= 0\nend\n'),
    ("4. Sintaxis: falta la condicion despues de 'end while'",
     'x = 0\nbegin\n  puts x\n  x += 1\nend while\n'),
    ("5. Sintaxis: falta 'begin'",
     'x = 0\n  puts x\n  x += 1\nend while x < 5\n'),
    ("6. Sintaxis: do-while estilo C",
     'x = 0\ndo {\n  puts x\n  x += 1\n} while (x < 5);\n'),
    ("7. Sintaxis: falta 'end'",
     'x = 0\nbegin\n  puts x\n  x += 1\nputs "fin"\n'),
    ("8. Semantica: ciclo infinito (no cambia la variable)",
     'x = 0\nbegin\n  puts x\nend while x < 5\n'),
    ("9. Semantica: '=' en lugar de '==' y tipos",
     'x = 0\nnombre = "ana"\nbegin\n  x += 1\nend while x = 5\nbegin\n  x += 1\nend until nombre > 3\n'),
]

EJEMPLOS_METODOS = [
    ("1. Correcto: sin parametros, sin retorno",
     'def saludar\n  puts "Hola mundo"\nend\n\nsaludar\n'),
    ("2. Correcto: con parametros, sin retorno",
     'def saludar(nombre, edad)\n  puts "Hola #{nombre}, tienes #{edad}"\nend\n\nsaludar("Ana", 20)\n'),
    ("3. Correcto: sin parametros, con retorno",
     'def pi_aproximado\n  return 3.1416\nend\n\nvalor = pi_aproximado\nputs valor\n'),
    ("4. Correcto: con parametros, con retorno",
     'def sumar(a, b)\n  return a + b\nend\n\nresultado = sumar(4, 6)\nputs resultado\n'),
    ("5. Correcto: los cuatro tipos juntos",
     'def titulo\n  puts "== Calculadora =="\nend\n\ndef mostrar(texto, valor)\n  puts "#{texto}: #{valor}"\nend\n\n'
     'def limite\n  return 100\nend\n\ndef multiplicar(a, b)\n  a * b\nend\n\ntitulo\n'
     'producto = multiplicar(6, 7)\nmostrar("Producto", producto)\nmostrar("Limite", limite)\n'),
    ("6. Sintaxis: falta 'end' del metodo",
     'def sumar(a, b)\n  return a + b\n\nresultado = sumar(4, 6)\nputs resultado\n'),
    ("7. Sintaxis: falta ')' y falta ','",
     'def sumar(a, b\n  return a + b\nend\n\ndef restar(a b)\n  return a - b\nend\n'),
    ("8. Sintaxis: sin nombre, nombre invalido y tipos de C",
     'def (a, b)\n  return a + b\nend\n\ndef while(a)\n  puts a\nend\n\ndef int sumar(int a, int b)\n  return a + b\nend\n'),
    ("9. Semantica: numero de argumentos incorrecto",
     'def sumar(a, b)\n  return a + b\nend\n\nputs sumar(4)\nputs sumar(1, 2, 3)\n'),
    ("10. Semantica: metodo no definido / llamado antes del def",
     'puts doble(4)\n\ndef doble(n)\n  return n * 2\nend\n\nputs triple(3)\n'),
    ("11. Semantica: usar el valor de un metodo sin retorno",
     'def saludar(nombre)\n  puts "Hola #{nombre}"\nend\n\nmensaje = saludar("Ana")\nputs mensaje\n'),
    ("12. Semantica: variable externa, parametro duplicado, sin usar",
     'total = 10\n\ndef aumentar(cantidad)\n  return total + cantidad\nend\n\ndef repetir(a, a)\n  return a\nend\n\n'
     'def area(base, altura)\n  return base * 2\nend\n\nputs aumentar(5)\n'),
]

EJEMPLOS_ARREGLOS = [
    ("1. Correcto: declarar, leer y modificar",
     'numeros = [10, 20, 30, 40]\nputs numeros[0]\nnumeros[1] = 25\nnumeros << 50\nputs numeros.length\n'),
    ("2. Correcto: recorrer con for, each y while",
     'frutas = ["manzana", "pera", "uva"]\nfor fruta in frutas do\n  puts fruta\nend\n'
     'frutas.each do |f|\n  puts f.upcase\nend\ni = 0\nwhile i < frutas.length do\n  puts frutas[i]\n  i += 1\nend\n'),
    ("3. Sintaxis: falta ']'",
     'numeros = [10, 20, 30\nputs numeros[0]\n'),
    ("4. Sintaxis: falta ',' y coma sobrante",
     'numeros = [10 20, 30]\nletras = ["a", , "c"]\n'),
    ("5. Sintaxis: indice vacio o sin cerrar",
     'numeros = [10, 20, 30]\nputs numeros[]\nputs numeros[1\n'),
    ("6. Sintaxis: declaracion estilo C y llaves",
     'int numeros[3]\nvalores = {1, 2, 3}\n'),
    ("7. Semantica: indice fuera de rango",
     'numeros = [10, 20, 30]\nputs numeros[3]\nputs numeros[-4]\nputs numeros[2]\n'),
    ("8. Semantica: indice que no es entero",
     'numeros = [10, 20, 30]\nputs numeros["uno"]\nputs numeros[1.5]\n'),
    ("9. Semantica: operaciones no validas con arreglos",
     'numeros = [10, 20, 30]\ntotal = numeros + 5\nputs numeros.upcase\nx = 7\nputs x.length\n'),
    ("10. Semantica: recorrido que se sale por uno y tipos mezclados",
     'datos = [1, "dos", 3.0]\nnumeros = [10, 20, 30]\nfor i in 0..numeros.length do\n  puts numeros[i]\nend\n'),
]

PROGRAMA_CORRECTO = '''# Programa de prueba: tipos de datos, arreglos, metodos y estructuras de control
LIMITE = 5
nombre = "Ana"
edad = 20
promedio = 8.75
activo = true
calificaciones = [10, 8, 9, 7, 6]

# metodo sin paso de parametros y sin retorno
def mostrar_titulo
  puts "=== Reporte ==="
end

# metodo con paso de parametros y sin retorno
def saludar(persona, anios)
  puts "Hola #{persona}, tienes #{anios} anios"
end

# metodo sin paso de parametros y con retorno
def calificacion_minima
  return 6
end

# metodo con paso de parametros y con retorno
def sumar(lista)
  total = 0
  for valor in lista do
    total += valor
  end
  return total
end

mostrar_titulo
saludar(nombre, edad)
suma = sumar(calificaciones)
puts "Suma: #{suma}"

if promedio >= calificacion_minima && activo
  puts "Aprobado"
elsif promedio >= 5
  puts "Extraordinario"
else
  puts "Reprobado"
end

case edad
when 0..17
  puts "Menor de edad"
when 18, 19, 20
  puts "Joven"
else
  puts "Adulto"
end

contador = 0
while contador < LIMITE do
  puts calificaciones[contador]
  contador += 1
end

intento = 1
begin
  puts "Intento #{intento}"
  intento += 1
end while intento <= 3
'''

PROGRAMA_CON_ERRORES = '''# El mismo programa, pero con errores lexicos, de sintaxis y semanticos
LIMITE = 5
nombre = "Ana
int edad = 20
promedio = 8.75
activo = true
calificaciones = [10, 8 9, 7, 6]

def mostrar_titulo
  puts "=== Reporte ==="
end

def saludar(persona anios)
  puts "Hola #{persona}, tienes #{anios} anios"
end

def calificacion_minima
  return 6
end

def sumar(lista)
  total = 0
  for valor lista do
    total += valor
  end
  return total
end

mostrar_titulo
saludar(nombre)
suma = sumar(calificaciones)
puts "Suma: " + suma
puts resultado

if promedio >=
  puts "Aprobado"
elsif promedio >= 5
  puts "Extraordinario"
else
  puts "Reprobado"
end

case edad
when 0..17
  puts "Menor de edad"
when 18, 19, 20 puts "Joven"
else
  puts "Adulto"
end

contador = 0
while contador < LIMITE do
  puts calificaciones[9]
  contador = contador +
end

intento = 1
begin
  puts "Intento #{intento}"
end while
'''

EJEMPLOS_GENERALES = [
    ("Programa completo CORRECTO (60 lineas)", PROGRAMA_CORRECTO),
    ("Programa completo CON ERRORES", PROGRAMA_CON_ERRORES),
    ("Tipos de datos: correcto",
     'entero = 42\ndecimal = 3.14\ntexto = "hola"\nlogico = true\nnada = nil\nsimbolo = :activo\n'
     'lista = [1, 2, 3]\nsuma = entero + decimal\nmensaje = texto + " mundo"\nputs suma\nputs mensaje\n'),
    ("Tipos de datos: errores y ambiguedades",
     'int edad = 20\nedad = 20\nnombre = "Ana"\ntotal = edad + nombre\nfrase = nombre + edad\nedad = "veinte"\n'
     'x = 10 / 0\ny = nil + 1\nputs z\n3abc = 5\ncadena = "sin cerrar\n'),
    ("If: correcto (if / elsif / else / unless)",
     'nota = 85\nif nota >= 90\n  puts "Excelente"\nelsif nota >= 70\n  puts "Aprobado"\nelse\n  puts "Reprobado"\nend\n'
     'unless nota < 60\n  puts "Pasa"\nend\nputs "Alto" if nota > 80\n'),
    ("If: errores",
     'nota = 85\nif nota >= \n  puts "Excelente"\nelse if nota >= 70\n  puts "Aprobado"\nend\n'
     'if (nota > 50) {\n  puts "ok"\n}\nif nota = 100\n  puts "perfecto"\n'),
]

TITULO_RESUMEN_SWITCH = "ESTRUCTURAS SWITCH (case/when) RECONOCIDAS"
TITULO_RESUMEN_FOR = "ESTRUCTURAS FOR (for/in) RECONOCIDAS"
TITULO_RESUMEN_WHILE = "ESTRUCTURAS WHILE CON IF ANIDADO RECONOCIDAS"
TITULO_RESUMEN_CONTROL = "ESTRUCTURAS RECONOCIDAS (metodos, arreglos, if, switch, for, while, do-while)"

ORDEN_NIVEL = {"lexico": 0, "sintaxis": 1, "semantica": 2, "aviso": 3}
ETIQUETA_NIVEL = {"lexico": "ERROR LEXICO", "sintaxis": "ERROR DE SINTAXIS", "semantica": "ERROR SEMANTICO",
                  "aviso": "ADVERTENCIA"}
MODOS_ANALISIS = {
    "completo": ("ANALISIS COMPLETO DE RUBY", None, None),
    "lexico": ("ANALISIS LEXICO DE RUBY", ("lexico",), None),
    "sintactico": ("ANALISIS SINTACTICO DE RUBY", ("lexico", "sintaxis"), None),
    "semantico": ("ANALISIS SEMANTICO DE RUBY", None, None),
    "switch": ("ANALISIS SWITCH (case/when) DE RUBY", None, "switch"),
    "for": ("ANALISIS FOR (for/in) DE RUBY", None, "for"),
    "while": ("ANALISIS WHILE CON IF ANIDADO DE RUBY", None, "while"),
}


def _linea_de(texto):
    m = re.match(r"Linea (\d+)", texto)
    return int(m.group(1)) if m else 0


def combinar_resultados(lexicos, sw, fr, wi, general):
    """Une los resultados de todos los analizadores sin repetir el mismo error en una linea."""
    items = [{"linea": _linea_de(e), "nivel": "lexico", "estructura": "lexico", "texto": e,
              "mensaje": re.sub(r"^Linea \d+(, columna \d+)?: ", "", e), "clase": None, "origen": "lexico"}
             for e in lexicos]
    lineas_sint_general = {it["linea"] for it in general.items if it["nivel"] == "sintaxis"}
    especiales = []
    for origen, h in (("switch", sw), ("for", fr), ("while", wi)):
        for it in h.items:
            # el parser general es la autoridad en sintaxis: si el no ve error en esa linea, el aviso
            # del analizador de while/if (hecho con reglas por linea) se descarta para no dar falsos errores
            if (origen == "while" and it["nivel"] == "sintaxis" and it["linea"] not in lineas_sint_general
                    and "falta 'end'" not in it["mensaje"] and "falta '}'" not in it["mensaje"]):
                continue
            especiales.append(dict(it, origen=origen))
    lineas_esp = {it["linea"] for it in especiales if it["nivel"] != "aviso"}
    lineas_esp_todo = {it["linea"] for it in especiales}
    lineas_for = {it["linea"] for it in especiales if it["origen"] == "for"}

    def falta_cierre(it):
        return "falta 'end'" in it["mensaje"] or "falta '}'" in it["mensaje"]

    # 'falta end': el parser general sabe cuantos faltan; los analizadores por linea aportan la redaccion.
    faltan_gen = [it for it in general.items if it["clase"] == "falta_end"]
    faltan_esp = [it for it in especiales if falta_cierre(it)]
    lineas_gen = {it["linea"] for it in faltan_gen}
    lineas_falta_esp = {it["linea"] for it in faltan_esp}
    sueltos_esp = [it for it in faltan_esp if it["linea"] not in lineas_gen]
    sueltos_gen = [it for it in faltan_gen if it["linea"] not in lineas_falta_esp]
    comunes = min(len(sueltos_esp), len(sueltos_gen))
    descartar_esp = {id(it) for it in sueltos_esp[comunes:]}
    conservar = {id(it) for it in sueltos_gen[comunes:]}
    especiales = [it for it in especiales if id(it) not in descartar_esp]
    lineas_esp = {it["linea"] for it in especiales if it["nivel"] != "aviso"}
    lineas_esp_todo = {it["linea"] for it in especiales}

    generales = []
    for it in general.items:
        if it["nivel"] == "sintaxis":
            if it["clase"] == "falta_end":
                if id(it) not in conservar:
                    continue
            elif it["linea"] in lineas_esp:
                continue
            generales.append(dict(it, origen="general"))
    lineas_sintaxis = ({it["linea"] for it in items} | {it["linea"] for it in generales}
                       | {it["linea"] for it in especiales if it["nivel"] == "sintaxis"})
    for it in general.items:
        if it["nivel"] == "sintaxis":
            continue
        if it["linea"] in lineas_sintaxis and it["clase"] != "permanente":
            continue
        if it["clase"] == "comparacion" and it["linea"] in lineas_esp_todo:
            continue
        if it["clase"] in ("rango", "indice") and it["linea"] in lineas_for:
            continue
        if it["clase"] == "inalcanzable" and faltan_gen:
            continue
        generales.append(dict(it, origen="general"))
    todos, vistos = [], set()
    for it in items + especiales + generales:
        if it["texto"] not in vistos:
            vistos.add(it["texto"])
            todos.append(it)
    todos.sort(key=lambda it: (it["linea"], ORDEN_NIVEL[it["nivel"]]))
    return todos


def analizar_fuente(codigo):
    """Ejecuta todas las fases (lexico, sintaxis, semantica, ensamblador) y devuelve un diccionario."""
    tokens, lexicos = tokenizar_ruby(codigo)
    sw = analizar_switch_ruby(tokens)
    fr = analizar_for_ruby(tokens)
    wi = analizar_while_if_ruby(tokens)
    lineas_lex = {_linea_de(e) for e in lexicos}
    general, simbolos = ErrorHandler(), []
    try:
        ast = ParserRuby(tokens, general, lineas_lex).programa()
        if any(it["clase"] == "falta_end" for it in general.items):
            general = ErrorHandler()
            ast = ParserRuby(tokens, general, lineas_lex, usar_sangria=True).programa()
        simbolos = AnalizadorSemanticoRuby(ast, general).analizar().simbolos
    except RecursionError:
        general = ErrorHandler()
        general.advertencia(1, "el codigo tiene demasiados niveles de anidamiento para el analizador general.")
        ast = Nodo("programa", 1, cuerpo=[])
    items = combinar_resultados(lexicos, sw, fr, wi, general)
    lineas_error = sorted({it["linea"] for it in items if it["nivel"] != "aviso"})
    resumen = sw.resumen + fr.resumen + wi.resumen + general.resumen

    def orden(texto):
        m = re.search(r"\(lineas? (\d+)", texto)
        return int(m.group(1)) if m else 0
    return {"codigo": codigo, "tokens": tokens, "items": items, "resumen": sorted(resumen, key=orden),
            "resumenes": {"switch": sw.resumen, "for": fr.resumen, "while": wi.resumen},
            "simbolos": simbolos, "ast": ast, "lineas_error": lineas_error,
            "asm": generar_ensamblador(ast, codigo, lineas_error)}


def filtrar_items(res, modo):
    _, niveles, origen = MODOS_ANALISIS[modo]
    items = res["items"]
    if origen:
        items = [it for it in items if it["origen"] in ("lexico", origen)]
    if niveles:
        items = [it for it in items if it["nivel"] in niveles]
    return items


def estados_por_linea(codigo, tokens, items):
    """Devuelve {linea: 'error' | 'aviso' | 'ok'} para las lineas que tienen codigo."""
    con_codigo = {t["linea"] for t in tokens if t["tipo"] != "NUEVA_LINEA"}
    estados = {n: "ok" for n in con_codigo}
    total = len(codigo.splitlines())
    for it in items:
        n = min(max(it["linea"], 1), max(total, 1))
        if it["nivel"] == "aviso":
            if estados.get(n) != "error":
                estados[n] = "aviso"
        else:
            estados[n] = "error"
    return estados


def construir_reporte(res, modo="completo"):
    titulo = MODOS_ANALISIS[modo][0]
    codigo, tokens = res["codigo"], res["tokens"]
    items = filtrar_items(res, modo)
    fuente = codigo.splitlines()
    errores = [it for it in items if it["nivel"] != "aviso"]
    avisos = [it for it in items if it["nivel"] == "aviso"]
    estados = estados_por_linea(codigo, tokens, items)
    L = [titulo, "=" * len(titulo)]
    if not estados:
        L.append("No hay codigo para analizar: escribe o carga un programa en Ruby.")
        return "\n".join(L), estados
    cuenta = {nivel: sum(1 for it in errores if it["nivel"] == nivel) for nivel in ("lexico", "sintaxis", "semantica")}
    lineas_codigo = len(estados)
    if errores:
        L.append(f"RESULTADO: CODIGO CON ERRORES -> {len(errores)} error(es): {cuenta['lexico']} lexico(s), "
                 f"{cuenta['sintaxis']} de sintaxis, {cuenta['semantica']} semantico(s); "
                 f"{len(avisos)} advertencia(s).")
        L.append("Lineas con error: " + ", ".join(map(str, sorted({it["linea"] for it in errores}))))
    else:
        L.append(f"RESULTADO: CODIGO CORRECTO -> sin errores en {lineas_codigo} linea(s) de codigo"
                 + (f"; {len(avisos)} advertencia(s)." if avisos else "."))
    por_linea = {}
    for it in items:
        por_linea.setdefault(min(max(it["linea"], 1), len(fuente)), []).append(it)
    L += ["", "REVISION LINEA POR LINEA   (OK = correcta, ERROR = con error, AVISO = advertencia)"]
    marcas = {"ok": "OK", "error": "ERROR", "aviso": "AVISO"}
    for n, texto in enumerate(fuente, 1):
        L.append(f"{n:>4} | {marcas.get(estados.get(n), ''):<5} | {texto}".rstrip())
        for it in por_linea.get(n, []):
            prefijo = f"     |       |    ^ {ETIQUETA_NIVEL[it['nivel']]}: "
            mensaje = re.sub(r"^Linea \d+(, columna \d+)?: ", "", it["texto"])
            L += textwrap.wrap(mensaje, width=118, initial_indent=prefijo,
                               subsequent_indent="     |       |      ") or [prefijo]
    L += ["", f"ERRORES ({len(errores)})"]
    L += [f"- {it['texto']}" for it in errores] or ["Sin errores detectados."]
    L += ["", f"ADVERTENCIAS ({len(avisos)})"]
    L += [f"- {it['texto']}" for it in avisos] or ["Sin advertencias."]
    origen = MODOS_ANALISIS[modo][2]
    resumen = res["resumenes"][origen] if origen else res["resumen"]
    titulo_resumen = {"switch": TITULO_RESUMEN_SWITCH, "for": TITULO_RESUMEN_FOR,
                      "while": TITULO_RESUMEN_WHILE}.get(origen, TITULO_RESUMEN_CONTROL)
    if resumen and modo != "lexico":
        L += ["", titulo_resumen] + [f"- {r}" for r in resumen]
    if modo == "lexico":
        L += ["", "TOKENS (linea:columna | tipo | lexema)"] + lineas_de_tokens(tokens)
    else:
        L += ["", "El codigo ensamblador equivalente esta en el panel 'Ensamblador' (a la derecha).",
              "Doble clic sobre un error lleva el cursor a esa linea del editor."]
    return "\n".join(L), estados


def lineas_de_tokens(tokens):
    return [f"{t['linea']:>4}:{t['columna']:<3} | {t.get('rol', t['tipo']):<14} | {t['valor']}"
            for t in tokens if t["tipo"] != "NUEVA_LINEA"]


def texto_tabla_simbolos(res):
    simbolos = res["simbolos"]
    L = ["TABLA DE SIMBOLOS", "=================",
         f"{'Nombre':<18} | {'Clase':<20} | {'Tipo de dato':<20} | {'Linea':>5} | Ambito / detalle",
         "-" * 100]
    for s in sorted(simbolos, key=lambda s: (s["linea"], s["nombre"])):
        tipo = NOMBRE_TIPO.get(s["tipo"], s["tipo"])
        if s["clase"] == "arreglo" and s.get("tam") is not None:
            elem = s.get("elem")
            tipo = f"Array[{s['tam']}]" + (f" de {NOMBRE_TIPO.get(elem, elem)}" if elem else "")
        detalle = s.get("detalle") or s.get("ambito", "")
        L.append(f"{s['nombre']:<18} | {s['clase']:<20} | {tipo:<20} | {s['linea']:>5} | {detalle}")
    if not simbolos:
        L.append("(sin simbolos: no hay variables ni metodos declarados)")
    return "\n".join(L)


def escribir_en(widget, texto):
    widget.config(state="normal")
    widget.delete("1.0", tk.END)
    widget.insert("1.0", texto)


def escribir_salida(texto):
    escribir_en(salida, texto)
    colorear_salida()
    cuaderno.select(0)


def colorear_salida():
    for etiqueta in ("r_ok", "r_error", "r_aviso", "r_titulo"):
        salida.tag_remove(etiqueta, "1.0", "end")
    for n, linea in enumerate(salida.get("1.0", "end-1c").split("\n"), 1):
        etiqueta = None
        if re.match(r"\s*\d+ \| ERROR", linea) or "^ ERROR" in linea or linea.startswith("RESULTADO: CODIGO CON ERRORES") \
                or linea.startswith("Lineas con error") or linea.startswith("ERROR:"):
            etiqueta = "r_error"
        elif re.match(r"\s*\d+ \| AVISO", linea) or "^ ADVERTENCIA" in linea:
            etiqueta = "r_aviso"
        elif re.match(r"\s*\d+ \| OK", linea) or linea.startswith("RESULTADO: CODIGO CORRECTO"):
            etiqueta = "r_ok"
        elif linea and linea == linea.upper() and (linea[0].isalpha() or linea[0] == "="):
            etiqueta = "r_titulo"
        if etiqueta:
            salida.tag_add(etiqueta, f"{n}.0", f"{n}.end")


def marcar_editor(codigo, estados):
    global estados_lineas, texto_analizado
    estados_lineas, texto_analizado = dict(estados), codigo
    editor.tag_remove("linea_error", "1.0", "end")
    editor.tag_remove("linea_aviso", "1.0", "end")
    for n, estado in estados.items():
        if estado in ("error", "aviso"):
            editor.tag_add("linea_" + estado, f"{n}.0", f"{n}.0 lineend+1c")
    redibujar_numeros()


def limpiar_marcas():
    global estados_lineas, texto_analizado
    estados_lineas, texto_analizado = {}, None
    editor.tag_remove("linea_error", "1.0", "end")
    editor.tag_remove("linea_aviso", "1.0", "end")
    redibujar_numeros()


def redibujar_numeros(event=None):
    numeros.delete("all")
    indice = editor.index("@0,0")
    while True:
        datos = editor.dlineinfo(indice)
        if datos is None:
            break
        linea = int(indice.split(".")[0])
        estado = estados_lineas.get(linea)
        color = {"error": "#ff6b6b", "aviso": "#ffd54f", "ok": "#7ddc8a"}.get(estado, "#8fb3b3")
        if estado in ("error", "aviso"):
            numeros.create_text(3, datos[1], anchor="nw", text="x" if estado == "error" else "!",
                                fill=color, font=("Consolas", 11, "bold"))
        numeros.create_text(46, datos[1], anchor="ne", text=str(linea), fill=color, font=("Consolas", 11))
        siguiente = editor.index(f"{indice}+1line")
        if siguiente == indice:
            break
        indice = siguiente


def obtener_codigo_editor():
    return editor.get("1.0", "end-1c")


def ejecutar_analisis(modo="completo"):
    codigo = obtener_codigo_editor()
    res = analizar_fuente(codigo)
    reporte, estados = construir_reporte(res, modo)
    escribir_salida(reporte)
    escribir_en(salida_asm, res["asm"])
    escribir_en(salida_tokens, "TOKENS (linea:columna | tipo | lexema)\n" + "\n".join(lineas_de_tokens(res["tokens"])))
    escribir_en(salida_simbolos, texto_tabla_simbolos(res))
    marcar_editor(codigo, estados)
    errores = sum(1 for e in estados.values() if e == "error")
    avisos = sum(1 for e in estados.values() if e == "aviso")
    estado_var.set(f"Analisis terminado: {errores} linea(s) con error, {avisos} con advertencia, "
                   f"{sum(1 for e in estados.values() if e == 'ok')} correcta(s).")
    return res


def analizar_lexico():
    ejecutar_analisis("lexico")


def analizar_sintactico():
    ejecutar_analisis("sintactico")


def analizar_semantico():
    ejecutar_analisis("semantico")


def analizar_switch():
    ejecutar_analisis("switch")


def analizar_for():
    ejecutar_analisis("for")


def analizar_while_if():
    ejecutar_analisis("while")


def analizar_codigo():
    ejecutar_analisis("completo")


def mostrar_ensamblador():
    ejecutar_analisis("completo")
    salida_asm.focus_set()


def ir_a_linea_del_reporte(event=None):
    texto = salida.get("insert linestart", "insert lineend")
    m = re.search(r"Linea (\d+)", texto) or re.match(r"\s*(\d+) \|", texto)
    if m:
        n = int(m.group(1))
        editor.mark_set("insert", f"{n}.0")
        editor.see(f"{n}.0")
        editor.focus_set()
        actualizar_estado_cursor()
    return "break"


def analizar_automata_semantico():
    desplazamiento = 0
    try:
        texto = editor.get("sel.first", "sel.last")
        desplazamiento = int(editor.index("sel.first").split(".")[0]) - 1
    except tk.TclError:
        texto = obtener_codigo_editor()

    titulo = "AUTOMATA SEMANTICO DE EXPRESIONES (Ruby)"
    lineas = [titulo, "=" * len(titulo)]
    expresiones = [(n + desplazamiento, l.strip())
                   for n, l in enumerate(texto.splitlines(), 1) if l.strip()]
    if not expresiones:
        lineas.append("No hay expresiones para analizar. Escribe o selecciona una, por ejemplo: 6+6-4*3/5")
    for numero, expresion in expresiones:
        analizador = Analizador(Lexer(expresion))
        analizador.gramatica()
        lineas.append(f"\nExpresion (linea {numero}): {expresion}")
        lineas.extend(analizador.mensajes)

    escribir_salida("\n".join(lineas))

def cargar_ejemplo(codigo):
    actualizar_texto_editor(codigo)
    guardar_estado()
    for area in (salida, salida_asm, salida_tokens, salida_simbolos):
        area.delete("1.0", tk.END)
    estado_var.set("Ejemplo cargado: pulsa 'Analizar' (F5).")

ventana_buscar = None
patron_operadores = re.compile(r'[+\-*/=]')

def obtener_variables_declaradas():
    variables = set()
    for linea in editor.get("1.0", "end-1c").split("\n"):
        tokens = linea.strip().split()
        if len(tokens) == 2 and tokens[0] in tipos_validos and patron_identificador.match(tokens[1]):
            variables.add(tokens[1])
    return variables

def clasificar_palabra(palabra):
    if palabra in palabras_reservadas_c or palabra in palabras_reservadas_ruby:
        return "palabra reservada"
    if palabra in tipos_validos:
        return "tipo de dato"
    if palabra in obtener_variables_declaradas():
        return "variable"
    return "identificador"

def construir_patron(termino, distinguir_mayus, palabra_completa):
    texto = re.escape(termino)
    if palabra_completa:
        texto = r'(?<![A-Za-z0-9_])' + texto + r'(?![A-Za-z0-9_])'
    return re.compile(texto, 0 if distinguir_mayus else re.IGNORECASE)

def abrir_buscar_reemplazar(event=None):
    global ventana_buscar

    if ventana_buscar is not None and ventana_buscar.winfo_exists():
        ventana_buscar.lift()
        ventana_buscar.focus_force()
        return "break"

    ventana = tk.Toplevel(root)
    ventana_buscar = ventana
    ventana.title("Buscar y reemplazar")
    ventana.configure(bg="#ffffff")
    ventana.resizable(False, False)
    ventana.transient(root)

    editor.tag_configure("busqueda", background="#b58900", foreground="#ffffff")
    editor.tag_configure("actual", background="#ff8c00", foreground="#000000")

    var_buscar = tk.StringVar()
    var_reemplazar = tk.StringVar()
    var_mayus = tk.BooleanVar(value=True)
    var_completa = tk.BooleanVar(value=True)
    var_estado = tk.StringVar()

    def limpiar_tags():
        editor.tag_remove("busqueda", "1.0", "end")
        editor.tag_remove("actual", "1.0", "end")

    def palabra_valida(palabra, campo):
        if not palabra:
            messagebox.showwarning("Buscar y reemplazar",
                                   f"El campo '{campo}' está vacío.", parent=ventana)
            return False
        if patron_operadores.search(palabra):
            messagebox.showwarning(
                "Buscar y reemplazar",
                "Los operadores (+, -, *, /, =) no forman parte de la búsqueda.\n"
                "Escribe una palabra reservada, un tipo de dato o una variable.",
                parent=ventana)
            return False
        if not patron_identificador.match(palabra):
            messagebox.showwarning(
                "Buscar y reemplazar",
                f"'{palabra}' no es una palabra válida.\n"
                "Usa letras, dígitos y _ (sin iniciar con dígito).",
                parent=ventana)
            return False
        return True

    def obtener_coincidencias():
        patron = construir_patron(var_buscar.get(), var_mayus.get(), var_completa.get())
        return list(patron.finditer(editor.get("1.0", "end-1c")))

    def actualizar_resaltado(*_):
        limpiar_tags()
        termino = var_buscar.get()
        if not termino:
            var_estado.set("")
            return
        if patron_operadores.search(termino) or not patron_identificador.match(termino):
            var_estado.set("Entrada no válida: solo palabras, sin operadores.")
            return
        coincidencias = obtener_coincidencias()
        for m in coincidencias:
            editor.tag_add("busqueda", f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        var_estado.set(f"'{termino}' ({clasificar_palabra(termino)}): "
                       f"{len(coincidencias)} coincidencia(s)")

    def marcar_actual(m):
        ini, fin = f"1.0+{m.start()}c", f"1.0+{m.end()}c"
        editor.tag_remove("actual", "1.0", "end")
        editor.tag_add("actual", ini, fin)
        editor.mark_set("insert", fin)
        editor.see(ini)

    def buscar_siguiente():
        if not palabra_valida(var_buscar.get(), "Buscar"):
            return False
        actualizar_resaltado()
        coincidencias = obtener_coincidencias()
        if not coincidencias:
            return False
        cursor = len(editor.get("1.0", "insert"))
        elegido = next((m for m in coincidencias if m.start() >= cursor), coincidencias[0])
        marcar_actual(elegido)
        return True

    def confirmar_cambio_categoria(buscar, reemplazar):
        origen, destino = clasificar_palabra(buscar), clasificar_palabra(reemplazar)
        especiales = ("palabra reservada", "tipo de dato")
        if origen != destino and (origen in especiales or destino in especiales):
            return messagebox.askyesno(
                "Confirmar reemplazo",
                f"'{buscar}' es {origen} y '{reemplazar}' es {destino}.\n"
                "El reemplazo puede cambiar el significado del código.\n\n"
                "¿Deseas continuar?", parent=ventana)
        return True

    def reemplazar_uno():
        buscar, reemplazo = var_buscar.get(), var_reemplazar.get()
        if not (palabra_valida(buscar, "Buscar") and palabra_valida(reemplazo, "Reemplazar con")):
            return

        rangos = editor.tag_ranges("actual")
        if rangos:
            ini, fin = str(rangos[0]), str(rangos[1])
            texto = editor.get(ini, fin)
            igual = texto == buscar if var_mayus.get() else texto.lower() == buscar.lower()
        else:
            igual = False

        if not igual:
            buscar_siguiente()
            return

        if not confirmar_cambio_categoria(buscar, reemplazo):
            return

        editor.delete(ini, fin)
        editor.insert(ini, reemplazo)
        editor.mark_set("insert", f"{ini}+{len(reemplazo)}c")
        editor.tag_remove("actual", "1.0", "end")
        guardar_estado()
        resaltar_palabras_reservadas()
        buscar_siguiente()

    def reemplazar_todo():
        buscar, reemplazo = var_buscar.get(), var_reemplazar.get()
        if not (palabra_valida(buscar, "Buscar") and palabra_valida(reemplazo, "Reemplazar con")):
            return
        patron = construir_patron(buscar, var_mayus.get(), var_completa.get())
        contenido = editor.get("1.0", "end-1c")
        if not patron.search(contenido):
            var_estado.set("Sin coincidencias.")
            return
        if not confirmar_cambio_categoria(buscar, reemplazo):
            return

        nuevo, cantidad = patron.subn(lambda m: reemplazo, contenido)
        posicion_vista = editor.yview()[0]
        actualizar_texto_editor(nuevo)
        editor.yview_moveto(posicion_vista)
        guardar_estado()
        actualizar_resaltado()
        var_estado.set(f"Se reemplazaron {cantidad} coincidencia(s).")

    def cerrar():
        global ventana_buscar
        limpiar_tags()
        ventana.destroy()
        ventana_buscar = None

    tk.Label(ventana, text="Buscar:", bg="#ffffff").grid(row=0, column=0, padx=8, pady=(10, 4), sticky="e")
    entrada_buscar = tk.Entry(ventana, textvariable=var_buscar, width=30)
    entrada_buscar.grid(row=0, column=1, columnspan=2, padx=8, pady=(10, 4), sticky="we")

    tk.Label(ventana, text="Reemplazar con:", bg="#ffffff").grid(row=1, column=0, padx=8, pady=4, sticky="e")
    tk.Entry(ventana, textvariable=var_reemplazar, width=30).grid(row=1, column=1, columnspan=2, padx=8, pady=4, sticky="we")

    tk.Checkbutton(ventana, text="Distinguir mayúsculas", variable=var_mayus, bg="#ffffff",
                   command=actualizar_resaltado).grid(row=2, column=1, sticky="w", padx=8)
    tk.Checkbutton(ventana, text="Solo palabra completa", variable=var_completa, bg="#ffffff",
                   command=actualizar_resaltado).grid(row=3, column=1, sticky="w", padx=8)

    tk.Label(ventana, textvariable=var_estado, bg="#ffffff", fg="#003b3b",
             wraplength=330, justify="left").grid(row=4, column=0, columnspan=3, padx=8, pady=6, sticky="w")

    marco_botones = tk.Frame(ventana, bg="#ffffff")
    marco_botones.grid(row=5, column=0, columnspan=3, pady=(0, 10))
    for texto, comando in (("Buscar siguiente", buscar_siguiente),
                           ("Reemplazar", reemplazar_uno),
                           ("Reemplazar todo", reemplazar_todo),
                           ("Cerrar", cerrar)):
        tk.Button(marco_botones, text=texto, command=comando, bg="#003b3b", fg="#ffffff",
                  activebackground="#005555", activeforeground="#ffffff",
                  relief="flat", padx=10, pady=3).pack(side="left", padx=4)

    try:
        seleccion = editor.get("sel.first", "sel.last").strip()
        if patron_identificador.match(seleccion):
            var_buscar.set(seleccion)
    except tk.TclError:
        pass

    var_buscar.trace_add("write", actualizar_resaltado)
    ventana.bind("<Return>", lambda e: buscar_siguiente())
    ventana.bind("<Escape>", lambda e: cerrar())
    ventana.protocol("WM_DELETE_WINDOW", cerrar)

    actualizar_resaltado()
    entrada_buscar.focus_set()
    return "break"

root = editor = salida = salida_asm = salida_tokens = salida_simbolos = None
numeros = cuaderno = estado_var = cursor_var = None
estados_lineas = {}
texto_analizado = None

COLOR_FONDO = "#003b3b"
ESTILO_BOTON = dict(bg="#003b3b", fg="#ffffff", activebackground="#005555", activeforeground="#ffffff",
                    relief="flat", padx=12, pady=4)


def crear_area_texto(padre, alto=10, fuente=("Consolas", 10)):
    """Crea un Text con barras de desplazamiento vertical y horizontal. Devuelve (marco, texto)."""
    marco = tk.Frame(padre, bg="#ffffff")
    texto = tk.Text(marco, bg=COLOR_FONDO, fg="#ffffff", insertbackground="#ffffff", font=fuente, wrap="none",
                    height=alto, bd=0, highlightthickness=1, highlightbackground="#cccccc", undo=False)
    barra_y = tk.Scrollbar(marco, orient="vertical", command=texto.yview)
    barra_x = tk.Scrollbar(marco, orient="horizontal", command=texto.xview)
    texto.configure(yscrollcommand=barra_y.set, xscrollcommand=barra_x.set)
    marco.grid_rowconfigure(0, weight=1)
    marco.grid_columnconfigure(1, weight=1)
    texto.grid(row=0, column=1, sticky="nsew")
    barra_y.grid(row=0, column=2, sticky="ns")
    barra_x.grid(row=1, column=1, sticky="ew")
    return marco, texto, barra_y


def actualizar_estado_cursor(event=None):
    linea, columna = editor.index("insert").split(".")
    total = int(editor.index("end-1c").split(".")[0])
    cursor_var.set(f"Linea {linea}, columna {int(columna) + 1}   |   {total} linea(s)")


def al_soltar_tecla(event=None):
    guardar_estado(event)
    resaltar_palabras_reservadas()
    if texto_analizado is not None and editor.get("1.0", "end-1c") != texto_analizado:
        limpiar_marcas()
    else:
        redibujar_numeros()
    actualizar_estado_cursor()


def editar(accion):
    editor.focus_set()
    editor.event_generate(f"<<{accion}>>")
    editor.after(10, al_soltar_tecla)


def construir_interfaz():
    global root, editor, salida, salida_asm, salida_tokens, salida_simbolos, numeros, cuaderno, estado_var
    global cursor_var, historial_deshacer

    root = tk.Tk()
    root.title("Compilador de Ruby - analizador lexico, sintactico, semantico y generador de ensamblador")
    ancho = min(1280, root.winfo_screenwidth() - 80)
    alto = min(820, root.winfo_screenheight() - 120)
    root.geometry(f"{ancho}x{alto}+30+20")
    try:
        root.state("zoomed")                    # ventana maximizada (Windows)
    except tk.TclError:
        pass
    root.configure(bg="#ffffff")

    menubar = tk.Menu(root)

    menu_archivo = tk.Menu(menubar, tearoff=0)
    menu_archivo.add_command(label="Abrir", command=abrir_archivo, accelerator="Ctrl+A")
    menu_archivo.add_command(label="Guardar", command=guardar_archivo, accelerator="Ctrl+G")
    menu_archivo.add_command(label="Limpiar pantalla", command=limpiar_pantalla, accelerator="Ctrl+P")
    menu_archivo.add_command(label="Cerrar", command=cerrar_aplicacion, accelerator="Ctrl+Q")
    menubar.add_cascade(label="Archivo", menu=menu_archivo)

    menu_editar = tk.Menu(menubar, tearoff=0)
    menu_editar.add_command(label="Deshacer", command=deshacer, accelerator="Ctrl+Z")
    menu_editar.add_command(label="Rehacer", command=rehacer, accelerator="Ctrl+Y")
    menu_editar.add_command(label="Cortar", command=lambda: editar("Cut"), accelerator="Ctrl+X")
    menu_editar.add_command(label="Copiar", command=lambda: editar("Copy"), accelerator="Ctrl+C")
    menu_editar.add_command(label="Pegar", command=lambda: editar("Paste"), accelerator="Ctrl+V")
    menu_editar.add_separator()
    menu_editar.add_command(label="Buscar y reemplazar", command=abrir_buscar_reemplazar, accelerator="Ctrl+F")
    menubar.add_cascade(label="Editar", menu=menu_editar)

    menu_ejecutar = tk.Menu(menubar, tearoff=0)
    menu_ejecutar.add_command(label="Ejecutar (analizar todo)", command=analizar_codigo, accelerator="F5")
    menu_ejecutar.add_command(label="Detener", command=accion_vacia)
    menubar.add_cascade(label="Ejecutar", menu=menu_ejecutar)

    menu_compiladores = tk.Menu(menubar, tearoff=0)
    menu_compiladores.add_command(label="Analisis Completo", command=analizar_codigo, accelerator="F5")
    menu_compiladores.add_separator()
    menu_compiladores.add_command(label="Analisis Lexico", command=analizar_lexico, accelerator="Alt+L")
    menu_compiladores.add_command(label="Palabras Reservadas (Ruby)", command=mostrar_checklist_reservadas, accelerator="Alt+R")
    menu_compiladores.add_command(label="Analisis Sintactico", command=analizar_sintactico, accelerator="Alt+S")
    menu_compiladores.add_command(label="Analisis Semantico", command=analizar_semantico, accelerator="Ctrl+S")
    menu_compiladores.add_command(label="Analisis Switch (case/when)", command=analizar_switch, accelerator="Alt+W")
    menu_compiladores.add_command(label="Analisis For (for/in)", command=analizar_for, accelerator="Alt+F")
    menu_compiladores.add_command(label="Analisis While (if anidado)", command=analizar_while_if, accelerator="Alt+I")
    menu_compiladores.add_command(label="Automata Semantico (expresiones)", command=analizar_automata_semantico, accelerator="Alt+A")
    menu_compiladores.add_separator()
    menu_compiladores.add_command(label="Generacion Codigo Intermedio", command=accion_vacia, accelerator="shortcut")
    menu_compiladores.add_command(label="Codigo Objeto (Ensamblador)", command=mostrar_ensamblador, accelerator="Alt+E")
    menubar.add_cascade(label="Compiladores", menu=menu_compiladores)

    def menu_de_ejemplos(titulo, etiqueta_analizar, comando, atajo, grupos):
        menu = tk.Menu(menubar, tearoff=0)
        menu.add_command(label=etiqueta_analizar, command=comando, accelerator=atajo)
        menu.add_separator()
        for nombre_grupo, ejemplos in grupos:
            submenu = tk.Menu(menu, tearoff=0)
            for nombre, codigo in ejemplos:
                submenu.add_command(label=nombre, command=lambda c=codigo: cargar_ejemplo(c))
            menu.add_cascade(label=nombre_grupo, menu=submenu)
        menubar.add_cascade(label=titulo, menu=menu)

    menu_de_ejemplos("Switch", "Analizar switch (case/when)", analizar_switch, "Alt+W",
                     [("Cargar ejemplo", EJEMPLOS_SWITCH)])
    menu_de_ejemplos("For", "Analizar for (for/in)", analizar_for, "Alt+F", [("Cargar ejemplo", EJEMPLOS_FOR)])
    menu_de_ejemplos("While", "Analizar while (if anidado)", analizar_while_if, "Alt+I",
                     [("Cargar ejemplo while / if", EJEMPLOS_WHILE), ("Cargar ejemplo do-while", EJEMPLOS_DOWHILE)])
    menu_de_ejemplos("Metodos", "Analizar todo", analizar_codigo, "F5", [("Cargar ejemplo", EJEMPLOS_METODOS)])
    menu_de_ejemplos("Arreglos", "Analizar todo", analizar_codigo, "F5", [("Cargar ejemplo", EJEMPLOS_ARREGLOS)])
    menu_de_ejemplos("Ejemplos", "Analizar todo", analizar_codigo, "F5",
                     [("Programas completos, tipos de datos e if", EJEMPLOS_GENERALES)])

    menu_ayuda = tk.Menu(menubar, tearoff=0)

    menu_librerias = tk.Menu(menu_ayuda, tearoff=0)
    for libreria in ("stdio.h", "conio.h", "math.h", "string.h", "stdlib.h", "ctype.h"):
        menu_librerias.add_command(label=libreria, command=accion_vacia, accelerator="shortcut")
    menu_ayuda.add_cascade(label="Librerias", menu=menu_librerias)

    menu_ayuda_variables = tk.Menu(menu_ayuda, tearoff=0)
    menu_ayuda_tipos = tk.Menu(menu_ayuda_variables, tearoff=0)
    for tipo in tipos_validos:
        menu_ayuda_tipos.add_command(label=tipo, command=accion_vacia, accelerator="shortcut")
    menu_ayuda_variables.add_cascade(label="Tipos", menu=menu_ayuda_tipos)
    menu_ayuda.add_cascade(label="Variables", menu=menu_ayuda_variables)

    menu_ayuda.add_command(label="void main", command=accion_vacia, accelerator="shortcut")
    menubar.add_cascade(label="Ayuda", menu=menu_ayuda)

    menu_variables = tk.Menu(menubar, tearoff=0)
    menu_tipos = tk.Menu(menu_variables, tearoff=0)
    for tipo in tipos_validos:
        menu_tipos.add_command(label=tipo, command=accion_vacia, accelerator="shortcut")
    menu_variables.add_cascade(label="Tipos", menu=menu_tipos)
    menubar.add_cascade(label="Variables", menu=menu_variables)

    root.config(menu=menubar)

    # ---- barra de estado (abajo) ----
    estado_var = tk.StringVar(value="Listo. Escribe codigo Ruby y pulsa 'Analizar' (F5).")
    cursor_var = tk.StringVar(value="Linea 1, columna 1")
    barra_estado = tk.Frame(root, bg="#e6eeee")
    barra_estado.pack(side="bottom", fill="x")
    tk.Label(barra_estado, textvariable=cursor_var, bg="#e6eeee", fg="#003b3b", anchor="e",
             font=("Consolas", 9), padx=8).pack(side="right")
    tk.Label(barra_estado, textvariable=estado_var, bg="#e6eeee", fg="#003b3b", anchor="w",
             font=("Consolas", 9), padx=8).pack(side="left", fill="x")

    panel = tk.PanedWindow(root, orient="vertical", bg="#ffffff", sashwidth=6, bd=0)
    panel.pack(fill="both", expand=True, padx=8, pady=(8, 4))

    # ---- editor con lineas numeradas ----
    marco_editor = tk.Frame(panel, bg="#ffffff")
    editor = tk.Text(
        marco_editor, bg=COLOR_FONDO, fg="#ffffff", insertbackground="#ffffff",
        font=("Consolas", 11), wrap="none", bd=0, highlightthickness=1,
        highlightbackground="#cccccc", undo=False
    )
    numeros = tk.Canvas(marco_editor, width=52, bg="#002b2b", highlightthickness=0)
    barra_y = tk.Scrollbar(marco_editor, orient="vertical", command=editor.yview)
    barra_x = tk.Scrollbar(marco_editor, orient="horizontal", command=editor.xview)

    def al_desplazar(*args):
        barra_y.set(*args)
        redibujar_numeros()

    editor.configure(yscrollcommand=al_desplazar, xscrollcommand=barra_x.set)
    marco_editor.grid_rowconfigure(0, weight=1)
    marco_editor.grid_columnconfigure(1, weight=1)
    numeros.grid(row=0, column=0, sticky="ns")
    editor.grid(row=0, column=1, sticky="nsew")
    barra_y.grid(row=0, column=2, sticky="ns")
    barra_x.grid(row=1, column=1, sticky="ew")
    panel.add(marco_editor, minsize=160, stretch="always")

    editor.tag_configure("linea_error", background="#7a1f2b")
    editor.tag_configure("linea_aviso", background="#5c5200")
    for palabra in palabras_reservadas_ruby:
        editor.tag_configure("rw_" + palabra, foreground=COLOR_RESERVADA,
                             font=("Consolas", 11, "bold"))

    # ---- parte inferior: botones + resultados ----
    marco_inferior = tk.Frame(panel, bg="#ffffff")
    panel.add(marco_inferior, minsize=200, stretch="always")

    barra_botones = tk.Frame(marco_inferior, bg="#ffffff")
    barra_botones.pack(fill="x")
    botones = (("Analizar (F5)", analizar_codigo), ("Analizar switch", analizar_switch),
               ("Analizar for", analizar_for), ("Analizar while", analizar_while_if),
               ("Palabras reservadas", mostrar_checklist_reservadas),
               ("Automata semantico", analizar_automata_semantico), ("Ensamblador", mostrar_ensamblador))
    for k, (texto, comando) in enumerate(botones):
        tk.Button(barra_botones, text=texto, command=comando, **ESTILO_BOTON).pack(
            side="left", padx=(0 if k == 0 else 8, 0), pady=4)

    panel_resultados = tk.PanedWindow(marco_inferior, orient="horizontal", bg="#ffffff", sashwidth=6, bd=0)
    panel_resultados.pack(fill="both", expand=True)

    cuaderno = ttk.Notebook(panel_resultados)
    marco_salida, salida, _ = crear_area_texto(cuaderno, alto=16)
    marco_tokens, salida_tokens, _ = crear_area_texto(cuaderno, alto=16)
    marco_simbolos, salida_simbolos, _ = crear_area_texto(cuaderno, alto=16)
    cuaderno.add(marco_salida, text="  Analisis (errores por linea)  ")
    cuaderno.add(marco_tokens, text="  Tokens  ")
    cuaderno.add(marco_simbolos, text="  Tabla de simbolos (tipos de datos)  ")
    panel_resultados.add(cuaderno, minsize=300, stretch="always", width=760)

    marco_asm = tk.Frame(panel_resultados, bg="#ffffff")
    tk.Label(marco_asm, text="Ensamblador (x86, sintaxis NASM)", bg="#ffffff", fg="#003b3b",
             font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(2, 3))
    marco_texto_asm, salida_asm, _ = crear_area_texto(marco_asm, alto=16)
    marco_texto_asm.pack(fill="both", expand=True)
    panel_resultados.add(marco_asm, minsize=220, stretch="always")

    salida.tag_configure("r_ok", foreground="#8df0a0")
    salida.tag_configure("r_error", foreground="#ff8a8a")
    salida.tag_configure("r_aviso", foreground="#ffe082")
    salida.tag_configure("r_titulo", foreground="#4fc3f7", font=("Consolas", 10, "bold"))
    salida.bind("<Double-Button-1>", ir_a_linea_del_reporte)

    # ---- atajos de teclado ----
    def atajo(funcion):
        def manejador(evento=None):
            funcion()
            return "break"
        return manejador

    root.bind("<Control-z>", deshacer)
    root.bind("<Control-y>", rehacer)
    root.bind("<Control-p>", atajo(limpiar_pantalla))
    root.bind("<Control-q>", cerrar_aplicacion)
    root.bind("<Control-f>", abrir_buscar_reemplazar)
    root.bind("<Control-g>", atajo(guardar_archivo))
    root.bind("<F5>", atajo(analizar_codigo))
    root.bind("<Alt-r>", atajo(mostrar_checklist_reservadas))
    root.bind("<Alt-l>", atajo(analizar_lexico))
    root.bind("<Alt-s>", atajo(analizar_sintactico))
    root.bind("<Alt-w>", atajo(analizar_switch))
    root.bind("<Alt-f>", atajo(analizar_for))
    root.bind("<Alt-i>", atajo(analizar_while_if))
    root.bind("<Alt-a>", atajo(analizar_automata_semantico))
    root.bind("<Alt-e>", atajo(mostrar_ensamblador))
    root.bind("<Control-s>", atajo(analizar_semantico))
    editor.bind("<Control-a>", atajo(abrir_archivo))
    editor.bind("<Control-f>", abrir_buscar_reemplazar)
    editor.bind("<KeyRelease>", al_soltar_tecla)
    editor.bind("<ButtonRelease-1>", actualizar_estado_cursor)
    editor.bind("<Configure>", redibujar_numeros)
    editor.bind("<<Paste>>", lambda e: editor.after(10, al_soltar_tecla))
    editor.bind("<<Cut>>", lambda e: editor.after(10, al_soltar_tecla))

    root.protocol("WM_DELETE_WINDOW", cerrar_aplicacion)

    if os.path.exists(archivo_temporal):
        with open(archivo_temporal, "r", encoding="utf-8") as f:
            texto_recuperado = f.read()
        editor.insert("1.0", texto_recuperado)
        historial_deshacer = [texto_recuperado]
        resaltar_palabras_reservadas()

    def acomodar_paneles():
        root.update_idletasks()
        panel.sash_place(0, 0, int(panel.winfo_height() * 0.45))
        panel_resultados.sash_place(0, int(panel_resultados.winfo_width() * 0.58), 0)
        redibujar_numeros()

    root.after(80, acomodar_paneles)
    return root


if __name__ == "__main__":
    construir_interfaz()
    root.mainloop()
