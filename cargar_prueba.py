import io
import os
from PIL import Image, ImageDraw
import db

PLATOS_PRUEBA = [
    ("Arroz con Pollo", "2026-11-28", 8.50, "plato1.jpg", (235, 180, 60)),
    ("Ceviche de Corvina", "2026-11-28", 9.75, "plato2.jpg", (70, 160, 200)),
    ("Sancocho Panameño", "2026-11-28", 7.25, "plato3.jpg", (190, 130, 70)),
    ("Filete de Res a la Plancha", "2026-11-28", 14.50, "plato4.jpg", (150, 60, 60)),
    ("Pasta Alfredo con Camarones", "2026-11-28", 12.90, "plato5.jpg", (210, 195, 140)),
]

CARPETA_IMG = os.path.join(os.path.dirname(__file__), "imagenes_prueba")


def obtener_bytes_imagen(nombre_archivo, titulo, color_fondo):
    ruta = os.path.join(CARPETA_IMG, nombre_archivo)
    if os.path.exists(ruta):
        img = Image.open(ruta)
        img.thumbnail((600, 600))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
    else:
        img = Image.new("RGB", (400, 300), color=color_fondo)
        draw = ImageDraw.Draw(img)
        draw.text((20, 140), titulo, fill=(255, 255, 255))

    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


def main():
    for nombre, fecha, precio, archivo, color in PLATOS_PRUEBA:
        img_bytes = obtener_bytes_imagen(archivo, nombre, color)
        nuevo_id = db.insertar_plato(nombre, fecha, precio, img_bytes)
        print(f"[OK] Insertado ID #{nuevo_id}: {nombre} ({len(img_bytes)} bytes de imagen)")


if __name__ == "__main__":
    main()
