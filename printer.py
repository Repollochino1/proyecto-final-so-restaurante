import os
import platform
import shutil
import subprocess
import tempfile


def armar_contenido(plato: dict) -> str:
    """Arma el texto que se imprime (separado para poder probarlo sin impresora)."""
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


def imprimir_registro(plato: dict):
    if not plato:
        raise ValueError("No hay ningún registro seleccionado para imprimir.")

    contenido = armar_contenido(plato)

    if platform.system().lower() != "linux":
        raise RuntimeError(
            "Según las especificaciones del proyecto, la impresión directa "
            "debe ejecutarse desde el cliente Linux."
        )

    comandos = [c for c in ("lp", "lpr") if shutil.which(c)]
    if not comandos:
        raise RuntimeError(
            "No se encontró el comando 'lp'. Instala CUPS con: sudo apt install cups"
        )

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(contenido)
        ruta_tmp = tmp.name

    try:
        errores = []
        for cmd in comandos:
            res = subprocess.run([cmd, ruta_tmp], capture_output=True, text=True)
            if res.returncode == 0:
                return
            errores.append(res.stderr.strip() or res.stdout.strip())
        raise RuntimeError("Error de impresión en Linux: " + " | ".join(e for e in errores if e))
    finally:
        if os.path.exists(ruta_tmp):
            os.remove(ruta_tmp)
