import io
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageOps, ImageTk

import db
import printer

# Cada cuántos milisegundos la app revisa si otro equipo cambió algo en la BD
INTERVALO_SYNC_MS = 3000


class AppRestaurante:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BD Simple :D - Menú del Restaurante")
        self.root.geometry("540x680")
        self.root.resizable(False, False)

        self.registros = []
        self.indice_actual = -1
        self.modo_nuevo = False
        self.imagen_actual_bytes = None
        self.foto_tk = None
        self.firma_bd = None

        self._construir_interfaz()
        self.cargar_todos(mantener_id=None)
        self._iniciar_sincronizacion()

    def _construir_interfaz(self):
        frame_form = tk.Frame(self.root, padx=20, pady=10)
        frame_form.pack(fill="x")

        tk.Label(frame_form, text="Nombre del Plato:").grid(row=0, column=0, sticky="w", pady=4)
        self.ent_nombre = tk.Entry(frame_form, width=38)
        self.ent_nombre.grid(row=0, column=1, pady=4, padx=5)

        tk.Label(frame_form, text="Fecha en Menú (AAAA-MM-DD):").grid(row=1, column=0, sticky="w", pady=4)
        self.ent_fecha = tk.Entry(frame_form, width=38)
        self.ent_fecha.grid(row=1, column=1, pady=4, padx=5)

        tk.Label(frame_form, text="Precio ($):").grid(row=2, column=0, sticky="w", pady=4)
        self.ent_precio = tk.Entry(frame_form, width=38)
        self.ent_precio.grid(row=2, column=1, pady=4, padx=5)

        frame_img = tk.Frame(self.root, pady=5)
        frame_img.pack()

        self.lbl_imagen = tk.Label(
            frame_img,
            text="Sin imagen",
            width=28,
            height=9,
            bg="#e0e0e0",
            relief="sunken",
        )
        self.lbl_imagen.pack()

        tk.Button(
            frame_img, text="Seleccionar Imagen...", command=self.seleccionar_imagen
        ).pack(pady=4)

        self.lbl_contador = tk.Label(
            self.root, text="Registro 0 de 0", font=("Arial", 9, "bold")
        )
        self.lbl_contador.pack(pady=2)

        frame_nav = tk.Frame(self.root, pady=6)
        frame_nav.pack()

        self.btn_anterior = tk.Button(frame_nav, text="Anterior", width=11, command=self.ir_anterior)
        self.btn_anterior.grid(row=0, column=0, padx=4)

        self.btn_agregar = tk.Button(frame_nav, text="Guardar", width=11, command=self.guardar_registro)
        self.btn_agregar.grid(row=0, column=1, padx=4)

        self.btn_limpiar = tk.Button(frame_nav, text="Nuevo / Limpiar", width=13, command=self.preparar_nuevo)
        self.btn_limpiar.grid(row=0, column=2, padx=4)

        self.btn_siguiente = tk.Button(frame_nav, text="Siguiente", width=11, command=self.ir_siguiente)
        self.btn_siguiente.grid(row=0, column=3, padx=4)

        frame_acciones = tk.Frame(self.root, pady=4)
        frame_acciones.pack()

        self.btn_borrar = tk.Button(
            frame_acciones, text="Borrar Registro", width=22, command=self.borrar_registro
        )
        self.btn_borrar.grid(row=0, column=0, padx=6)

        self.btn_imprimir = tk.Button(
            frame_acciones, text="Imprimir Registro (Linux)", width=22, command=self.imprimir_actual
        )
        self.btn_imprimir.grid(row=0, column=1, padx=6)

        frame_busqueda = tk.Frame(self.root, padx=20, pady=8)
        frame_busqueda.pack(fill="x")

        self.ent_buscar = tk.Entry(frame_busqueda, width=36)
        self.ent_buscar.grid(row=0, column=0, padx=5)
        self.ent_buscar.insert(0, "Buscar x Nombre")
        self.ent_buscar.bind("<FocusIn>", self._limpiar_placeholder)

        tk.Button(frame_busqueda, text="Buscar", width=14, command=self.buscar_nombre).grid(
            row=0, column=1, padx=5
        )

        frame_lista = tk.Frame(self.root, padx=20, pady=4)
        frame_lista.pack(fill="both", expand=True)

        self.listbox = tk.Listbox(frame_lista, width=42, height=8)
        self.listbox.grid(row=0, column=0, rowspan=2, padx=5, sticky="nsew")
        self.listbox.bind("<<ListboxSelect>>", self._al_seleccionar_lista)

        frame_btns_lista = tk.Frame(frame_lista)
        frame_btns_lista.grid(row=0, column=1, padx=5, sticky="n")

        tk.Button(frame_btns_lista, text="Buscar Todos", width=14, command=self.cargar_todos).pack(
            pady=4
        )
        tk.Button(frame_btns_lista, text="Limpiar Lista", width=14, command=self.limpiar_lista).pack(
            pady=4
        )

    def _limpiar_placeholder(self, _event):
        if self.ent_buscar.get() == "Buscar x Nombre":
            self.ent_buscar.delete(0, tk.END)

    def _mostrar_imagen_bytes(self, datos_bytes):
        if not datos_bytes:
            self.lbl_imagen.config(image="", text="Sin imagen", width=28, height=9)
            self.foto_tk = None
            return
        try:
            img = Image.open(io.BytesIO(datos_bytes))
            img.thumbnail((200, 140))
            self.foto_tk = ImageTk.PhotoImage(img)
            self.lbl_imagen.config(image=self.foto_tk, text="", width=200, height=140)
        except Exception:
            self.lbl_imagen.config(image="", text="Imagen no válida", width=28, height=9)

    def seleccionar_imagen(self):
        ruta = filedialog.askopenfilename(
            title="Seleccionar imagen del plato",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp *.gif")],
        )
        if not ruta:
            return
        try:
            img = Image.open(ruta)
            img = ImageOps.exif_transpose(img)  # respeta la rotación de fotos de celular
            img.thumbnail((600, 600))           # evita guardar fotos gigantes en la BD
            buffer = io.BytesIO()
            if ruta.lower().endswith(".png"):
                img.save(buffer, format="PNG")
            else:
                img.convert("RGB").save(buffer, format="JPEG", quality=85)
            datos = buffer.getvalue()
        except Exception as e:
            messagebox.showerror("Imagen no válida", f"No se pudo cargar la imagen:\n{e}")
            return
        self.imagen_actual_bytes = datos
        self._mostrar_imagen_bytes(self.imagen_actual_bytes)

    def mostrar_registro(self, idx):
        if not self.registros or idx < 0 or idx >= len(self.registros):
            self.preparar_nuevo()
            self.lbl_contador.config(text="Registro 0 de 0")
            return

        self.modo_nuevo = False
        self.indice_actual = idx
        reg = self.registros[idx]

        self.ent_nombre.delete(0, tk.END)
        self.ent_nombre.insert(0, reg["nombre"])

        self.ent_fecha.delete(0, tk.END)
        self.ent_fecha.insert(0, str(reg["fecha_menu"]))

        self.ent_precio.delete(0, tk.END)
        self.ent_precio.insert(0, f"{float(reg['precio']):.2f}")

        self.imagen_actual_bytes = reg.get("imagen")
        self._mostrar_imagen_bytes(self.imagen_actual_bytes)
        self.lbl_contador.config(text=f"Registro {idx + 1} de {len(self.registros)}")

    def preparar_nuevo(self):
        self.modo_nuevo = True
        self.ent_nombre.delete(0, tk.END)
        self.ent_fecha.delete(0, tk.END)
        self.ent_precio.delete(0, tk.END)
        self.imagen_actual_bytes = None
        self._mostrar_imagen_bytes(None)
        self.lbl_contador.config(text=f"Nuevo registro (Total: {len(self.registros)})")

    def ir_anterior(self):
        if self.registros and self.indice_actual > 0:
            self.mostrar_registro(self.indice_actual - 1)

    def ir_siguiente(self):
        if self.registros and self.indice_actual < len(self.registros) - 1:
            self.mostrar_registro(self.indice_actual + 1)

    def guardar_registro(self):
        nombre = self.ent_nombre.get().strip()
        fecha = self.ent_fecha.get().strip()
        precio_txt = self.ent_precio.get().strip()

        if not nombre or not fecha or not precio_txt:
            messagebox.showwarning("Campos incompletos", "Completa nombre, fecha y precio.")
            return

        try:
            precio = float(precio_txt)
        except ValueError:
            messagebox.showerror("Dato inválido", "El precio debe ser un número válido.")
            return

        es_nuevo = self.modo_nuevo or not self.registros
        if es_nuevo and not self.imagen_actual_bytes:
            messagebox.showwarning(
                "Imagen requerida",
                "Cada plato debe tener su propia imagen.\nUsa 'Seleccionar Imagen...'.",
            )
            return

        try:
            if es_nuevo:
                nuevo_id = db.insertar_plato(nombre, fecha, precio, self.imagen_actual_bytes)
                messagebox.showinfo("Éxito", "Plato agregado correctamente.")
                self.cargar_todos(mantener_id=nuevo_id)
            else:
                reg = self.registros[self.indice_actual]
                plato_id = reg["id"]
                # Solo se reenvía la imagen si el usuario eligió una distinta; así no se
                # pisa una imagen que otro equipo haya cambiado mientras tanto.
                imagen_nueva = (
                    self.imagen_actual_bytes
                    if self.imagen_actual_bytes != reg.get("imagen")
                    else None
                )
                db.actualizar_plato(plato_id, nombre, fecha, precio, imagen_nueva)
                messagebox.showinfo("Éxito", "Plato actualizado correctamente.")
                self.cargar_todos(mantener_id=plato_id)
        except Exception as e:
            messagebox.showerror("Error de Base de Datos", str(e))

    def borrar_registro(self):
        if self.modo_nuevo or not self.registros or self.indice_actual < 0:
            messagebox.showwarning("Aviso", "No hay un registro guardado seleccionado.")
            return

        reg = self.registros[self.indice_actual]
        if not messagebox.askyesno(
            "Confirmar eliminación", f"¿Seguro que deseas eliminar '{reg['nombre']}'?"
        ):
            return

        try:
            db.eliminar_plato(reg["id"])
            messagebox.showinfo("Eliminado", "Registro eliminado correctamente.")
            self.cargar_todos(mantener_id=None)
        except Exception as e:
            messagebox.showerror("Error al eliminar", str(e))

    def cargar_todos(self, mantener_id=None):
        try:
            # La firma se lee ANTES que los datos: si otro equipo cambia algo entre las
            # dos lecturas, el siguiente ciclo de sincronización lo detecta y refresca.
            firma = db.obtener_firma_sincronizacion()
            self.registros = db.obtener_todos()
            self.firma_bd = firma
            self._refrescar_listbox()

            if not self.registros:
                self.mostrar_registro(-1)
                return

            idx_destino = 0
            if mantener_id is not None:
                for i, r in enumerate(self.registros):
                    if r["id"] == mantener_id:
                        idx_destino = i
                        break
            elif 0 <= self.indice_actual < len(self.registros):
                idx_destino = self.indice_actual

            self.mostrar_registro(idx_destino)
        except Exception as e:
            messagebox.showerror("Error de conexión", f"No se pudo conectar al servidor:\n{e}")

    def buscar_nombre(self):
        texto = self.ent_buscar.get().strip()
        if not texto or texto == "Buscar x Nombre":
            self.cargar_todos()
            return
        try:
            resultados = db.buscar_por_nombre(texto)
            self.registros = resultados
            self._refrescar_listbox()
            if resultados:
                self.mostrar_registro(0)
            else:
                messagebox.showinfo("Búsqueda", "No se encontraron platos con ese nombre.")
        except Exception as e:
            messagebox.showerror("Error de búsqueda", str(e))

    def _refrescar_listbox(self):
        self.listbox.delete(0, tk.END)
        for r in self.registros:
            self.listbox.insert(
                tk.END, f"#{r['id']} | {r['nombre']} - ${float(r['precio']):.2f} ({r['fecha_menu']})"
            )

    def limpiar_lista(self):
        self.listbox.delete(0, tk.END)

    def _al_seleccionar_lista(self, _event):
        seleccion = self.listbox.curselection()
        if seleccion:
            self.mostrar_registro(seleccion[0])

    def imprimir_actual(self):
        if self.modo_nuevo or not self.registros or self.indice_actual < 0:
            messagebox.showwarning("Impresión", "Selecciona un registro guardado para imprimir.")
            return
        try:
            printer.imprimir_registro(self.registros[self.indice_actual])
            messagebox.showinfo("Impresión", "Registro enviado directamente a la impresora.")
        except Exception as e:
            messagebox.showerror("Error de impresión", str(e))

    # ------------------------------------------------------------------
    # Sincronización entre equipos (consulta la BD cada INTERVALO_SYNC_MS)
    # ------------------------------------------------------------------
    def _iniciar_sincronizacion(self):
        self.root.after(INTERVALO_SYNC_MS, self._sincronizar)

    def _sincronizar(self):
        try:
            nueva_firma = db.obtener_firma_sincronizacion()
            # Si la carga inicial falló (firma_bd es None) también se aplica: así la app
            # se recupera sola cuando el servidor se enciende después.
            if nueva_firma != self.firma_bd:
                self._aplicar_cambios_remotos(nueva_firma)
        except Exception as e:
            # Sin red o servidor caído: no se interrumpe la app, se reintenta luego.
            print(f"[sincronizacion] {e}")
        finally:
            self.root.after(INTERVALO_SYNC_MS, self._sincronizar)

    def _hay_edicion_en_curso(self):
        """True si el formulario tiene algo escrito que todavía no se ha guardado."""
        if self.modo_nuevo:
            return bool(
                self.ent_nombre.get().strip()
                or self.ent_fecha.get().strip()
                or self.ent_precio.get().strip()
                or self.imagen_actual_bytes
            )
        if not (0 <= self.indice_actual < len(self.registros)):
            return False
        reg = self.registros[self.indice_actual]
        return (
            self.ent_nombre.get() != reg["nombre"]
            or self.ent_fecha.get() != str(reg["fecha_menu"])
            or self.ent_precio.get() != f"{float(reg['precio']):.2f}"
            or self.imagen_actual_bytes != reg.get("imagen")
        )

    def _aplicar_cambios_remotos(self, nueva_firma):
        nuevos = db.obtener_todos()
        self.firma_bd = nueva_firma

        # Estado ANTES de reemplazar la lista
        habia_registros = bool(self.registros)
        editando = self._hay_edicion_en_curso()
        id_actual = None
        if not self.modo_nuevo and 0 <= self.indice_actual < len(self.registros):
            id_actual = self.registros[self.indice_actual]["id"]

        self.registros = nuevos
        self._refrescar_listbox()

        # 1) Modo "Nuevo": no se toca el formulario (el usuario puede estar escribiendo)
        if self.modo_nuevo and (editando or habia_registros):
            self.lbl_contador.config(text=f"Nuevo registro (Total: {len(self.registros)})")
            return

        # 2) La BD quedó vacía
        if not self.registros:
            self.mostrar_registro(-1)
            return

        # 3) Buscar el registro que se estaba viendo en la lista nueva
        idx = None
        if id_actual is not None:
            for i, r in enumerate(self.registros):
                if r["id"] == id_actual:
                    idx = i
                    break

        if idx is not None:
            self.indice_actual = idx
            if editando:
                # El usuario está modificando este registro: se conserva lo que escribe
                self.lbl_contador.config(text=f"Registro {idx + 1} de {len(self.registros)}")
            else:
                self.mostrar_registro(idx)  # refleja el cambio hecho en el otro equipo
            return

        # 4) El registro fue eliminado desde otro equipo: saltar al siguiente
        if id_actual is None:
            destino = 0
        else:
            destino = next(
                (i for i, r in enumerate(self.registros) if r["id"] > id_actual),
                len(self.registros) - 1,
            )
        self.mostrar_registro(destino)


if __name__ == "__main__":
    root = tk.Tk()
    app = AppRestaurante(root)
    root.mainloop()