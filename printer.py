import os
import platform
import subprocess
import tempfile


def imprimir_registro(plato: dict):
    if not plato:
        raise ValueError("No hay ningún registro seleccionado para imprimir.")

    contenido = (
        "========================================\n"
        "        MENÚ DEL RESTAURANTE\n"
        "========================================\n"
        f"ID Plato      : {plato.get('id', 'N/A')}\n"
        f"Nombre        : {plato.get('nombre', '')}\n"
        f"En menú desde : {plato.get('fecha_menu', '')}\n"
        f"Precio        : ${float(plato.get('precio', 0)):.2f}\n"
        "========================================\n"
    )

    sistema = platform.system().lower()
    if sistema != "linux":
        raise RuntimeError(
            "Según las especificaciones del proyecto, la impresión directa "
            "debe ejecutarse desde el cliente Linux."
        )

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(contenido)
        ruta_tmp = tmp.name

    try:
        resultado = subprocess.run(
            ["lp", ruta_tmp], capture_output=True, text=True
        )
        if resultado.returncode != 0:
            res_lpr = subprocess.run(
                ["lpr", ruta_tmp], capture_output=True, text=True
            )
            if res_lpr.returncode != 0:
                raise RuntimeError(
                    f"Error de impresión en Linux: {resultado.stderr or res_lpr.stderr}"
                )
    finally:
        if os.path.exists(ruta_tmp):
            os.remove(ruta_tmp)
