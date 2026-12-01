"""Impresión del registro actual.

La impresión SOLO se hace desde Linux y de forma directa con `lp` (sin PDF intermedio
ni capturas de pantalla). La hoja se dibuja con los datos del registro que viene de la
base de datos: nombre, imagen, fecha en el menú y precio.

Se puede probar el diseño sin impresora, por ejemplo en WSL:
    python3 printer.py                     # usa datos de ejemplo
    python3 printer.py foto1.jpg foto2.jpg # usa tus imágenes en los platos de ejemplo
y se crea el archivo vista_previa_impresion.png
"""
import datetime
import io
import os
import platform
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

# ----------------------------------------------------------------------------
# Ajustes (se pueden cambiar sin tocar el resto del código)
# ----------------------------------------------------------------------------
MODO_IMPRESION = "diseno"   # "diseno" = hoja estilo menú | "texto" = texto plano
FONDO_OSCURO = False        # True = fondo gris oscuro como el modelo (gasta mucha tinta)
NOMBRE_RESTAURANTE = "Restaurante"
TELEFONO = ""               # opcional, por ejemplo "6000-0000"
REDES = ""                  # opcional, por ejemplo "@mirestaurante"

DPI = 300
ANCHO, ALTO = 2550, 3300    # hoja carta (8.5 x 11 pulgadas) a 300 dpi


# ----------------------------------------------------------------------------
# Sistema operativo
# ----------------------------------------------------------------------------
def es_linux() -> bool:
    return platform.system().lower() == "linux"


def es_wsl() -> bool:
    return "microsoft" in platform.release().lower()


def nombre_sistema() -> str:
    sistema = platform.system() or "Desconocido"
    return f"{sistema} (WSL)" if es_linux() and es_wsl() else sistema


# ----------------------------------------------------------------------------
# Versión en texto plano (respaldo)
# ----------------------------------------------------------------------------
def armar_contenido(plato: dict) -> str:
    """Texto plano del registro (respaldo si no se puede imprimir el diseño)."""
    return (
        "========================================\n"
        "        MENÚ DEL RESTAURANTE\n"
        "========================================\n"
        f"ID Plato      : {plato.get('id', 'N/A')}\n"
        f"Nombre        : {plato.get('nombre', '')}\n"
        f"En menú desde : {plato.get('fecha_menu', '')}\n"
        f"Precio        : ${float(plato.get('precio', 0)):.2f}\n"
        "========================================\n"
    )


# ----------------------------------------------------------------------------
# Diseño de la hoja
# ----------------------------------------------------------------------------
_NEGRITA = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    "DejaVuSans-Bold.ttf",
    "arialbd.ttf",
]
_NORMAL = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
    "DejaVuSans.ttf",
    "arial.ttf",
]
_SERIF = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "DejaVuSerif-Bold.ttf",
    "timesbd.ttf",
]


def _fuente(rutas, tam):
    for ruta in rutas:
        try:
            return ImageFont.truetype(ruta, tam)
        except OSError:
            continue
    try:
        return ImageFont.load_default(tam)
    except TypeError:  # Pillow antiguo
        return ImageFont.load_default()


def _paleta():
    if FONDO_OSCURO:
        return {
            "fondo": (59, 61, 70), "texto": (255, 255, 255), "suave": (203, 207, 217),
            "acento": (232, 93, 79), "puntos": (232, 164, 156), "borde": (255, 255, 255),
            "vacio": (86, 89, 99),
        }
    return {
        "fondo": (255, 255, 255), "texto": (31, 41, 55), "suave": (100, 116, 139),
        "acento": (217, 69, 58), "puntos": (148, 163, 184), "borde": (31, 41, 55),
        "vacio": (226, 232, 240),
    }


def _abrir_imagen(datos):
    """bytes de la BD -> imagen RGB, o None si no hay imagen o no es válida."""
    if not datos:
        return None
    try:
        img = Image.open(io.BytesIO(datos))
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((1600, 1600))
        return img
    except Exception:
        return None


def _precio_txt(valor):
    try:
        return f"$ {float(valor):.2f}"
    except (TypeError, ValueError):
        return f"$ {valor}"


def _recortar(d, texto, fuente, ancho):
    """Acorta el texto con '…' para que quepa en `ancho` píxeles."""
    if d.textlength(texto, font=fuente) <= ancho:
        return texto
    while texto and d.textlength(texto + "…", font=fuente) > ancho:
        texto = texto[:-1]
    return texto.rstrip() + "…"


def _envolver(d, texto, fuente, ancho, max_lineas):
    """Parte el texto en líneas que caben en `ancho` (la última se acorta si sobra)."""
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if d.textlength(prueba, font=fuente) <= ancho or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    if len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        lineas[-1] = _recortar(d, lineas[-1] + " …", fuente, ancho)
    return [_recortar(d, linea, fuente, ancho) for linea in lineas] or [""]


def _fila_con_puntos(d, x0, x1, y, izq, der, f_izq, f_der, p):
    """Una línea del menú:  NOMBRE ............ $ 10.00   (y = línea base)."""
    w_der = d.textlength(der, font=f_der)
    izq = _recortar(d, izq, f_izq, (x1 - x0) - w_der - 90)
    d.text((x0, y), izq, font=f_izq, fill=p["texto"], anchor="ls")
    d.text((x1, y), der, font=f_der, fill=p["texto"], anchor="rs")
    x = x0 + d.textlength(izq, font=f_izq) + 28
    x_fin = x1 - w_der - 28
    while x < x_fin:
        d.ellipse((x, y - 12, x + 7, y - 5), fill=p["puntos"])
        x += 24


def _pegar_tarjeta(lienzo, img, caja, radio, p):
    """Pega la imagen recortada y con esquinas redondeadas (o un recuadro vacío)."""
    x, y, w, h = caja
    d = ImageDraw.Draw(lienzo)
    if img is None:
        d.rounded_rectangle((x, y, x + w, y + h), radius=radio, fill=p["vacio"])
        d.text((x + w // 2, y + h // 2), "Sin imagen", font=_fuente(_NORMAL, 46),
               fill=p["suave"], anchor="mm")
    else:
        ajustada = ImageOps.fit(img, (w, h), method=Image.LANCZOS)
        mascara = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mascara).rounded_rectangle((0, 0, w - 1, h - 1), radius=radio, fill=255)
        lienzo.paste(ajustada, (x, y), mascara)
    d.rounded_rectangle((x, y, x + w, y + h), radius=radio, outline=p["borde"], width=4)


def _banner(lienzo, imagenes, alto, p):
    """Franja superior con fotos de los platos (como el collage del modelo)."""
    d = ImageDraw.Draw(lienzo)
    if not imagenes:
        d.rectangle((0, 0, ANCHO, alto), fill=p["vacio"])
        return
    n = max(3, min(5, len(imagenes)))
    ancho_tira = ANCHO // n
    for i in range(n):
        x0 = i * ancho_tira
        w = ANCHO - x0 if i == n - 1 else ancho_tira
        tira = ImageOps.fit(imagenes[i % len(imagenes)], (w, alto), method=Image.LANCZOS)
        lienzo.paste(tira, (x0, 0))
        if i:
            d.line((x0, 0, x0, alto), fill=p["fondo"], width=6)


def crear_imagen_menu(plato: dict, menu=None) -> Image.Image:
    """Dibuja la hoja del menú con los datos del `plato` (y opcionalmente el resto del menú)."""
    p = _paleta()
    lienzo = Image.new("RGB", (ANCHO, ALTO), p["fondo"])
    d = ImageDraw.Draw(lienzo)

    f_titulo = _fuente(_SERIF, 270)
    f_seccion = _fuente(_NEGRITA, 66)
    f_plato = _fuente(_NEGRITA, 80)
    f_fila = _fuente(_NEGRITA, 58)
    f_normal = _fuente(_NORMAL, 46)
    f_caja_t = _fuente(_NEGRITA, 54)

    # Platos con imagen para el collage y las miniaturas
    otros = [r for r in (menu or []) if r.get("id") != plato.get("id")]
    img_plato = _abrir_imagen(plato.get("imagen"))
    otras_img = []
    for r in otros:
        im = _abrir_imagen(r.get("imagen"))
        if im is not None:
            otras_img.append(im)
        if len(otras_img) >= 6:
            break

    # --- Franja superior ------------------------------------------------------
    _banner(lienzo, ([img_plato] if img_plato else []) + otras_img[:4], 560, p)

    # --- Columna izquierda: imagen del plato, miniaturas y datos de impresión --
    izq_x, izq_w = 150, 850
    _pegar_tarjeta(lienzo, img_plato, (izq_x, 700, izq_w, izq_w), 40, p)
    if otras_img:
        lado = (izq_w - 30) // 2
        for i, im in enumerate(otras_img[:2]):
            _pegar_tarjeta(lienzo, im, (izq_x + i * (lado + 30), 700 + izq_w + 70, lado, lado), 30, p)

    lineas = [f"Plato N.º {plato.get('id', '-')}",
              f"Impreso: {datetime.datetime.now():%d/%m/%Y %H:%M}"]
    if TELEFONO:
        lineas.append(f"Tel.: {TELEFONO}")
    if REDES:
        lineas.append(f"Redes: {REDES}")
    alto_caja = 130 + 70 * len(lineas)
    caja_y = 3150 - alto_caja
    d.rounded_rectangle((izq_x, caja_y, izq_x + izq_w, 3150), radius=40, outline=p["borde"], width=5)
    d.text((izq_x + 50, caja_y + 90), _recortar(d, NOMBRE_RESTAURANTE, f_caja_t, izq_w - 100),
           font=f_caja_t, fill=p["acento"], anchor="ls")
    for i, texto in enumerate(lineas):
        d.text((izq_x + 50, caja_y + 170 + i * 70), texto, font=f_normal, fill=p["texto"], anchor="ls")

    # --- Columna derecha: título y datos ---------------------------------------
    c0, c1 = 1150, 2400
    cx = (c0 + c1) // 2
    d.text((cx, 930), "Menú", font=f_titulo, fill=p["texto"], anchor="ms")
    d.line((c0, 1000, c1, 1000), fill=p["texto"], width=6)
    for x in (c0, c1):
        d.ellipse((x - 10, 990, x + 10, 1010), fill=p["texto"])

    d.text((cx, 1130), "PLATO SELECCIONADO", font=f_seccion, fill=p["acento"], anchor="ms")
    y = 1270
    for linea in _envolver(d, str(plato.get("nombre", "")).upper(), f_plato, c1 - c0, 2):
        d.text((cx, y), linea, font=f_plato, fill=p["texto"], anchor="ms")
        y += 100
    y = max(y, 1470) + 40
    _fila_con_puntos(d, c0, c1, y, "PRECIO", _precio_txt(plato.get("precio", 0)), f_fila, f_fila, p)
    y += 105
    _fila_con_puntos(d, c0, c1, y, "EN EL MENÚ DESDE", str(plato.get("fecha_menu", "")), f_fila, f_fila, p)

    # --- Otros platos del menú (con puntos y precio, como el modelo) ---------------
    if otros:
        d.text((cx, 1960), "OTROS PLATOS", font=f_seccion, fill=p["acento"], anchor="ms")
        y0, paso, y_max = 2110, 100, 3080
        max_filas = (y_max - y0) // paso + 1
        mostrar = otros if len(otros) <= max_filas else otros[:max_filas - 1]
        for i, r in enumerate(mostrar):
            _fila_con_puntos(d, c0, c1, y0 + i * paso, str(r.get("nombre", "")).upper(),
                             _precio_txt(r.get("precio", 0)), f_fila, f_fila, p)
        if len(mostrar) < len(otros):
            resto = len(otros) - len(mostrar)
            d.text((cx, y0 + len(mostrar) * paso), f"+ {resto} plato{'s' if resto != 1 else ''} más",
                   font=f_normal, fill=p["suave"], anchor="ms")
    return lienzo


# ----------------------------------------------------------------------------
# Envío a la impresora (directo, con lp)
# ----------------------------------------------------------------------------
def _archivo_diseno(plato, menu):
    img = crear_imagen_menu(plato, menu)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        ruta = tmp.name
    img.save(ruta, "PNG", dpi=(DPI, DPI))
    return ruta


def _archivo_texto(plato, _menu):
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(armar_contenido(plato))
        return tmp.name


def _enviar(comandos, ruta, opciones):
    """Prueba lp y luego lpr. Devuelve (True, '') o (False, mensaje_de_error)."""
    errores = []
    for cmd in comandos:
        res = subprocess.run([cmd, *opciones, ruta], capture_output=True, text=True)
        if res.returncode == 0:
            return True, ""
        errores.append(res.stderr.strip() or res.stdout.strip())
    return False, " | ".join(e for e in errores if e) or "sin detalle"


def imprimir_registro(plato: dict, menu=None) -> str:
    """Imprime el registro. Devuelve 'diseno' o 'texto' según lo que se imprimió."""
    if not plato:
        raise ValueError("No hay ningún registro seleccionado para imprimir.")

    if not es_linux():
        raise RuntimeError(
            "Según las especificaciones del proyecto, la impresión directa "
            "debe ejecutarse desde el cliente Linux."
        )

    comandos = [c for c in ("lp", "lpr") if shutil.which(c)]
    if not comandos:
        raise RuntimeError(
            "No se encontró el comando 'lp'. Instala CUPS con: sudo apt install cups"
        )

    pasos = [("texto", _archivo_texto, [])]
    if MODO_IMPRESION != "texto":
        # Primero la hoja con diseño; si algo falla, se imprime el texto plano.
        pasos.insert(0, ("diseno", _archivo_diseno, ["-o", "fit-to-page"]))

    errores = []
    for modo, generar, opciones in pasos:
        ruta = None
        try:
            ruta = generar(plato, menu)
            ok, detalle = _enviar(comandos, ruta, opciones)
            if ok:
                return modo
            errores.append(f"{modo}: {detalle}")
        except Exception as e:
            errores.append(f"{modo}: {e}")
        finally:
            if ruta and os.path.exists(ruta):
                os.remove(ruta)
        print(f"[impresion] falló el modo '{modo}': {errores[-1]}")
    raise RuntimeError("Error de impresión en Linux: " + " | ".join(errores))


# ----------------------------------------------------------------------------
# Vista previa sin impresora:  python3 printer.py [imagen1 imagen2 ...]
# ----------------------------------------------------------------------------
def _demo(rutas_imagenes):
    fotos = []
    for ruta in rutas_imagenes:
        with open(ruta, "rb") as f:
            fotos.append(f.read())
    nombres = ["Arroz con pollo", "Sancocho panameño", "Ceviche de corvina",
               "Hojaldras con queso", "Patacones con carne", "Tamal de olla"]
    precios = [6.5, 5.0, 8.0, 3.5, 7.25, 4.0]
    menu = [
        {"id": i + 1, "nombre": nombres[i], "precio": precios[i],
         "fecha_menu": datetime.date(2026, 11, 30), "imagen": fotos[i % len(fotos)] if fotos else None}
        for i in range(len(nombres))
    ]
    salida = "vista_previa_impresion.png"
    crear_imagen_menu(menu[0], menu).save(salida, "PNG", dpi=(DPI, DPI))
    print(f"Vista previa creada: {salida}")


if __name__ == "__main__":
    _demo(sys.argv[1:])
