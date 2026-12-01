import datetime
import io
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageOps, ImageTk  # type: ignore

import db
import printer

# Cada cuántos milisegundos la app revisa si otro equipo cambió algo en la BD
INTERVALO_SYNC_MS = 3000


class AppRestaurante:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BD Simple :D - Menú del Restaurante")
        self.root.geometry("1040x680")
        self.root.minsize(960, 640)
        self.root.configure(bg="#E5E9F0")

        self.registros = []
        self.indice_actual = -1
        self.modo_nuevo = False
        self.imagen_actual_bytes = None
        self.foto_tk = None
        self.firma_bd = None
        self.filtro_busqueda = None  # texto de la búsqueda activa (None = se ven todos)

        self._configurar_estilos()
        self._construir_interfaz()
        self.cargar_todos(mantener_id=None)
        self._iniciar_sincronizacion()

    def _configurar_estilos(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Menu.Treeview",
            background="#FFFFFF",
            foreground="#1F2937",
            rowheight=30,
            fieldbackground="#FFFFFF",
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Menu.Treeview.Heading",
            background="#F8FAFC",
            foreground="#1E293B",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padding=(8, 6),
        )
        style.map(
            "Menu.Treeview",
            background=[("selected", "#D8E6F8")],
            foreground=[("selected", "#0F172A")],
        )

    def _construir_interfaz(self):
        # Encabezado superior oscuro
        header = tk.Frame(self.root, bg="#22303C", height=58)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="Menú del Restaurante",
            bg="#22303C",
            fg="#FFFFFF",
            font=("Segoe UI", 15, "bold"),
        ).pack(side="left", padx=(22, 10))

        tk.Label(
            header,
            text="Gestión de platos",
            bg="#22303C",
            fg="#94A3B8",
            font=("Segoe UI", 10),
        ).pack(side="left", pady=(4, 0))

        self.lbl_estado_sync = tk.Label(
            header,
            text="● Sincronizado",
            bg="#22303C",
            fg="#22C55E",
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_estado_sync.pack(side="right", padx=22)

        # Barra inferior de estado
        statusbar = tk.Frame(self.root, bg="#E2E8F0", height=28)
        statusbar.pack(fill="x", side="bottom")
        statusbar.pack_propagate(False)

        self.lbl_estado_app = tk.Label(
            statusbar,
            text="Listo",
            bg="#E2E8F0",
            fg="#475569",
            font=("Segoe UI", 9),
        )
        self.lbl_estado_app.pack(side="left", padx=16)

        self.lbl_ultima_sync = tk.Label(
            statusbar,
            text="Última sincronización: --:--:--",
            bg="#E2E8F0",
            fg="#475569",
            font=("Segoe UI", 9),
        )
        self.lbl_ultima_sync.pack(side="right", padx=16)

        self.lbl_sistema = tk.Label(
            statusbar,
            text=f"Sistema: {printer.nombre_sistema()}",
            bg="#E2E8F0",
            fg="#475569",
            font=("Segoe UI", 9),
        )
        self.lbl_sistema.pack(side="right", padx=16)

        # Contenedor principal de dos columnas
        contenedor = tk.Frame(self.root, bg="#E5E9F0", padx=16, pady=14)
        contenedor.pack(fill="both", expand=True)

        # Panel izquierdo: Datos del plato
        card_izq = tk.Frame(
            contenedor,
            bg="#FFFFFF",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            padx=20,
            pady=18,
            width=410,
        )
        card_izq.pack(side="left", fill="y", padx=(0, 8))
        card_izq.pack_propagate(False)

        tk.Label(
            card_izq,
            text="Datos del plato",
            bg="#FFFFFF",
            fg="#0F172A",
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w", pady=(0, 14))

        tk.Label(
            card_izq,
            text="NOMBRE DEL PLATO",
            bg="#FFFFFF",
            fg="#64748B",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w")

        self.ent_nombre = tk.Entry(
            card_izq,
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#0F172A",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightcolor="#2563EB",
            highlightbackground="#CBD5E1",
        )
        self.ent_nombre.pack(fill="x", ipady=5, pady=(3, 12))

        fila_fp = tk.Frame(card_izq, bg="#FFFFFF")
        fila_fp.pack(fill="x", pady=(0, 14))
        fila_fp.columnconfigure(0, weight=1, uniform="fp")
        fila_fp.columnconfigure(1, weight=1, uniform="fp")

        col_fecha = tk.Frame(fila_fp, bg="#FFFFFF")
        col_fecha.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        tk.Label(
            col_fecha,
            text="FECHA (AAAA-MM-DD)",
            bg="#FFFFFF",
            fg="#64748B",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w")
        self.ent_fecha = tk.Entry(
            col_fecha,
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#0F172A",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightcolor="#2563EB",
            highlightbackground="#CBD5E1",
        )
        self.ent_fecha.pack(fill="x", ipady=5, pady=(3, 0))

        col_precio = tk.Frame(fila_fp, bg="#FFFFFF")
        col_precio.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        tk.Label(
            col_precio,
            text="PRECIO ($)",
            bg="#FFFFFF",
            fg="#64748B",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w")
        self.ent_precio = tk.Entry(
            col_precio,
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#0F172A",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightcolor="#2563EB",
            highlightbackground="#CBD5E1",
        )
        self.ent_precio.pack(fill="x", ipady=5, pady=(3, 0))

        # Área de imagen + botón Seleccionar imagen
        fila_img = tk.Frame(card_izq, bg="#FFFFFF")
        fila_img.pack(fill="x", pady=(0, 14))

        marco_img = tk.Frame(
            fila_img,
            bg="#F1F5F9",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            width=210,
            height=145,
        )
        marco_img.pack(side="left")
        marco_img.pack_propagate(False)

        self.lbl_imagen = tk.Label(
            marco_img,
            text="Sin imagen",
            bg="#F1F5F9",
            fg="#64748B",
            font=("Segoe UI", 9),
        )
        self.lbl_imagen.pack(fill="both", expand=True)

        col_img_btns = tk.Frame(fila_img, bg="#FFFFFF", padx=12)
        col_img_btns.pack(side="left", fill="y", expand=True)

        tk.Button(
            col_img_btns,
            text="Seleccionar\nimagen...",
            command=self.seleccionar_imagen,
            bg="#F1F5F9",
            fg="#0F172A",
            activebackground="#E2E8F0",
            activeforeground="#0F172A",
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=8,
            padx=10,
        ).pack(fill="x", pady=(6, 6))

        tk.Label(
            col_img_btns,
            text="PNG, JPG, BMP\no GIF",
            bg="#FFFFFF",
            fg="#64748B",
            font=("Segoe UI", 8),
            justify="left",
        ).pack(anchor="w")

        # Barra de navegación
        fila_nav = tk.Frame(card_izq, bg="#FFFFFF")
        fila_nav.pack(fill="x", pady=(2, 12))
        fila_nav.columnconfigure(0, weight=1)
        fila_nav.columnconfigure(1, weight=2)
        fila_nav.columnconfigure(2, weight=1)

        self.btn_anterior = tk.Button(
            fila_nav,
            text="◀ Anterior",
            command=self.ir_anterior,
            bg="#1D4ED8",
            fg="#FFFFFF",
            activebackground="#1E40AF",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=6,
        )
        self.btn_anterior.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.lbl_contador = tk.Label(
            fila_nav,
            text="Registro 0 de 0",
            bg="#FFFFFF",
            fg="#1E293B",
            font=("Segoe UI", 9, "bold"),
        )
        self.lbl_contador.grid(row=0, column=1)

        self.btn_siguiente = tk.Button(
            fila_nav,
            text="Siguiente ▶",
            command=self.ir_siguiente,
            bg="#1D4ED8",
            fg="#FFFFFF",
            activebackground="#1E40AF",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=6,
        )
        self.btn_siguiente.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        # Acciones CRUD e impresión (cuadrícula 2x2)
        fila_crud = tk.Frame(card_izq, bg="#FFFFFF")
        fila_crud.pack(fill="x")
        fila_crud.columnconfigure(0, weight=1, uniform="crud")
        fila_crud.columnconfigure(1, weight=1, uniform="crud")

        self.btn_agregar = tk.Button(
            fila_crud,
            text="Guardar",
            command=self.guardar_registro,
            bg="#16A34A",
            fg="#FFFFFF",
            activebackground="#15803D",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=7,
        )
        self.btn_agregar.grid(row=0, column=0, sticky="ew", padx=(0, 5), pady=(0, 8))

        self.btn_limpiar = tk.Button(
            fila_crud,
            text="Nuevo / Limpiar",
            command=self.preparar_nuevo,
            bg="#E2E8F0",
            fg="#0F172A",
            activebackground="#CBD5E1",
            activeforeground="#0F172A",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=7,
        )
        self.btn_limpiar.grid(row=0, column=1, sticky="ew", padx=(5, 0), pady=(0, 8))

        self.btn_borrar = tk.Button(
            fila_crud,
            text="Borrar registro",
            command=self.borrar_registro,
            bg="#DC2626",
            fg="#FFFFFF",
            activebackground="#B91C1C",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=7,
        )
        self.btn_borrar.grid(row=1, column=0, sticky="ew", padx=(0, 5))

        self.btn_imprimir = tk.Button(
            fila_crud,
            text="Imprimir (Linux)",
            command=self.imprimir_actual,
            bg="#334155",
            fg="#FFFFFF",
            activebackground="#1E293B",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            pady=7,
        )
        self.btn_imprimir.grid(row=1, column=1, sticky="ew", padx=(5, 0))

        # Panel derecho: Platos registrados
        card_der = tk.Frame(
            contenedor,
            bg="#FFFFFF",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            padx=20,
            pady=18,
        )
        card_der.pack(side="left", fill="both", expand=True, padx=(8, 0))

        tk.Label(
            card_der,
            text="Platos registrados",
            bg="#FFFFFF",
            fg="#0F172A",
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        # Barra de búsqueda
        fila_buscar = tk.Frame(card_der, bg="#FFFFFF")
        fila_buscar.pack(fill="x", pady=(0, 12))

        self.placeholder_buscar = "Buscar por nombre..."
        self.ent_buscar = tk.Entry(
            fila_buscar,
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#64748B",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightcolor="#2563EB",
            highlightbackground="#CBD5E1",
        )
        self.ent_buscar.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self.ent_buscar.insert(0, self.placeholder_buscar)
        self.ent_buscar.bind("<FocusIn>", self._limpiar_placeholder)
        self.ent_buscar.bind("<FocusOut>", self._restaurar_placeholder)
        self.ent_buscar.bind("<Return>", lambda _e: self.buscar_nombre())

        tk.Button(
            fila_buscar,
            text="Buscar",
            command=self.buscar_nombre,
            bg="#1D4ED8",
            fg="#FFFFFF",
            activebackground="#1E40AF",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            padx=18,
            pady=7,
        ).pack(side="right")

        # Tabla de registros
        marco_tabla = tk.Frame(
            card_der,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightthickness=1,
        )
        marco_tabla.pack(fill="both", expand=True, pady=(0, 14))

        columnas = ("id", "nombre", "precio", "fecha")
        self.tree = ttk.Treeview(
            marco_tabla,
            columns=columnas,
            show="headings",
            style="Menu.Treeview",
            selectmode="browse",
        )
        self.tree.heading("id", text="#", anchor="w")
        self.tree.heading("nombre", text="Nombre", anchor="w")
        self.tree.heading("precio", text="Precio", anchor="e")
        self.tree.heading("fecha", text="Fecha", anchor="center")

        self.tree.column("id", width=46, minwidth=38, stretch=False, anchor="w")
        self.tree.column("nombre", width=250, minwidth=140, stretch=True, anchor="w")
        self.tree.column("precio", width=85, minwidth=70, stretch=False, anchor="e")
        self.tree.column("fecha", width=110, minwidth=95, stretch=False, anchor="center")

        scrollbar = ttk.Scrollbar(marco_tabla, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._al_seleccionar_tabla)

        # Pie del panel derecho
        fila_pie_der = tk.Frame(card_der, bg="#FFFFFF")
        fila_pie_der.pack(fill="x")

        tk.Button(
            fila_pie_der,
            text="Buscar todos",
            command=self.cargar_todos,
            bg="#1D4ED8",
            fg="#FFFFFF",
            activebackground="#1E40AF",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            padx=14,
            pady=6,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            fila_pie_der,
            text="Limpiar lista",
            command=self.limpiar_lista,
            bg="#E2E8F0",
            fg="#0F172A",
            activebackground="#CBD5E1",
            activeforeground="#0F172A",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            padx=14,
            pady=6,
        ).pack(side="left")

        self.lbl_total_platos = tk.Label(
            fila_pie_der,
            text="0 platos",
            bg="#FFFFFF",
            fg="#64748B",
            font=("Segoe UI", 9),
        )
        self.lbl_total_platos.pack(side="right")

        self._configurar_segun_sistema()

    def _configurar_segun_sistema(self):
        """Imprimir solo existe en Linux: en Windows el botón se bloquea y se oculta."""
        if printer.es_linux():
            self.btn_imprimir.config(state="normal")
            self.btn_imprimir.grid()  # vuelve a mostrarlo en su lugar original
            self.btn_borrar.grid_configure(columnspan=1, padx=(0, 5))
        else:
            self.btn_imprimir.config(state="disabled")
            self.btn_imprimir.grid_remove()  # lo oculta (recuerda su posición)
            self.btn_borrar.grid_configure(columnspan=2, padx=0)  # Borrar usa todo el ancho

    def _limpiar_placeholder(self, _event):
        if self.ent_buscar.get() == self.placeholder_buscar:
            self.ent_buscar.delete(0, tk.END)
            self.ent_buscar.config(fg="#0F172A")

    def _restaurar_placeholder(self, _event):
        if not self.ent_buscar.get().strip():
            self.ent_buscar.delete(0, tk.END)
            self.ent_buscar.insert(0, self.placeholder_buscar)
            self.ent_buscar.config(fg="#64748B")

    def _marcar_sincronizado(self, ok=True):
        hora = datetime.datetime.now().strftime("%H:%M:%S")
        if ok:
            self.lbl_estado_sync.config(text="● Sincronizado", fg="#22C55E")
            self.lbl_ultima_sync.config(text=f"Última sincronización: {hora}")
            self.lbl_estado_app.config(text="Listo")
        else:
            self.lbl_estado_sync.config(text="● Sin conexión", fg="#EF4444")
            self.lbl_estado_app.config(text="Error de conexión con el servidor")

    def _mostrar_imagen_bytes(self, datos_bytes):
        if not datos_bytes:
            self.lbl_imagen.config(image="", text="Sin imagen")
            self.foto_tk = None
            return
        try:
            img = Image.open(io.BytesIO(datos_bytes))
            img.thumbnail((200, 136))
            self.foto_tk = ImageTk.PhotoImage(img)
            self.lbl_imagen.config(image=self.foto_tk, text="")
        except Exception:
            self.lbl_imagen.config(image="", text="Imagen no válida")
            self.foto_tk = None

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

        items = self.tree.get_children()
        if idx < len(items):
            item_id = items[idx]
            if self.tree.selection() != (item_id,):
                self.tree.selection_set(item_id)
                self.tree.see(item_id)

    def preparar_nuevo(self):
        self.modo_nuevo = True
        self.ent_nombre.delete(0, tk.END)
        self.ent_fecha.delete(0, tk.END)
        self.ent_precio.delete(0, tk.END)
        self.imagen_actual_bytes = None
        self._mostrar_imagen_bytes(None)
        self.lbl_contador.config(text=f"Nuevo registro (Total: {len(self.registros)})")
        if self.tree.selection():
            self.tree.selection_remove(self.tree.selection())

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
                "Cada plato debe tener su propia imagen.\nUsa 'Seleccionar imagen...'.",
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
            self.filtro_busqueda = None
            self._refrescar_tabla()
            self._marcar_sincronizado(ok=True)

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
            self._marcar_sincronizado(ok=False)
            messagebox.showerror("Error de conexión", f"No se pudo conectar al servidor:\n{e}")

    def buscar_nombre(self):
        texto = self.ent_buscar.get().strip()
        if not texto or texto == self.placeholder_buscar:
            self.cargar_todos()
            return
        try:
            resultados = db.buscar_por_nombre(texto)
            self.filtro_busqueda = texto
            self.registros = resultados
            self._refrescar_tabla()
            self._marcar_sincronizado(ok=True)
            if resultados:
                self.mostrar_registro(0)
            else:
                self.mostrar_registro(-1)
                messagebox.showinfo("Búsqueda", "No se encontraron platos con ese nombre.")
        except Exception as e:
            self._marcar_sincronizado(ok=False)
            messagebox.showerror("Error de búsqueda", str(e))

    def _refrescar_tabla(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for r in self.registros:
            self.tree.insert(
                "",
                tk.END,
                values=(
                    r["id"],
                    r["nombre"],
                    f"${float(r['precio']):.2f}",
                    str(r["fecha_menu"]),
                ),
            )
        cantidad = len(self.registros)
        self.lbl_total_platos.config(text=f"{cantidad} {'plato' if cantidad == 1 else 'platos'}")

    def limpiar_lista(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.lbl_total_platos.config(text="0 platos")

    def _al_seleccionar_tabla(self, _event):
        seleccion = self.tree.selection()
        if not seleccion:
            return
        idx = self.tree.index(seleccion[0])
        if 0 <= idx < len(self.registros) and (idx != self.indice_actual or self.modo_nuevo):
            self.mostrar_registro(idx)

    def imprimir_actual(self):
        if not printer.es_linux():
            messagebox.showwarning(
                "Impresión", "La impresión solo está disponible en el equipo Linux."
            )
            return
        if self.modo_nuevo or not self.registros or self.indice_actual < 0:
            messagebox.showwarning("Impresión", "Selecciona un registro guardado para imprimir.")
            return
        try:
            self.lbl_estado_app.config(text="Imprimiendo...")
            self.root.update_idletasks()
            try:
                menu = db.obtener_todos()  # datos al día para armar toda la hoja del menú
            except Exception:
                menu = list(self.registros)
            modo = printer.imprimir_registro(self.registros[self.indice_actual], menu=menu)
            if modo == "texto":
                messagebox.showinfo(
                    "Impresión",
                    "Registro enviado a la impresora en formato de texto.",
                )
            else:
                messagebox.showinfo("Impresión", "Registro enviado directamente a la impresora.")
        except Exception as e:
            messagebox.showerror("Error de impresión", str(e))
        finally:
            self.lbl_estado_app.config(text="Listo")

    # ------------------------------------------------------------------
    # Sincronización entre equipos (consulta la BD cada INTERVALO_SYNC_MS)
    # ------------------------------------------------------------------
    def _iniciar_sincronizacion(self):
        self.root.after(INTERVALO_SYNC_MS, self._sincronizar)

    def _sincronizar(self):
        try:
            nueva_firma = db.obtener_firma_sincronizacion()
            self._marcar_sincronizado(ok=True)
            # Si la carga inicial falló (firma_bd es None) también se aplica: así la app
            # se recupera sola cuando el servidor se enciende después.
            if nueva_firma != self.firma_bd:
                self._aplicar_cambios_remotos(nueva_firma)
        except Exception as e:
            # Sin red o servidor caído: no se interrumpe la app, se reintenta luego.
            print(f"[sincronizacion] {e}")
            self._marcar_sincronizado(ok=False)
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

    def _seleccionar_fila(self, idx):
        """Resalta la fila idx de la tabla sin tocar el formulario."""
        items = self.tree.get_children()
        if 0 <= idx < len(items):
            self.tree.selection_set(items[idx])
            self.tree.see(items[idx])

    def _aplicar_cambios_remotos(self, nueva_firma):
        if self.filtro_busqueda:
            nuevos = db.buscar_por_nombre(self.filtro_busqueda)  # se respeta la búsqueda activa
        else:
            nuevos = db.obtener_todos()
        self.firma_bd = nueva_firma

        # Estado ANTES de reemplazar la lista
        habia_registros = bool(self.registros)
        editando = self._hay_edicion_en_curso()
        id_actual = None
        if not self.modo_nuevo and 0 <= self.indice_actual < len(self.registros):
            id_actual = self.registros[self.indice_actual]["id"]

        self.registros = nuevos
        self._refrescar_tabla()

        # 1) Modo "Nuevo": no se toca el formulario (el usuario puede estar escribiendo)
        if self.modo_nuevo and (editando or habia_registros):
            self.lbl_contador.config(text=f"Nuevo registro (Total: {len(self.registros)})")
            return

        # 2) La BD (o la búsqueda) quedó vacía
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
                self._seleccionar_fila(idx)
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