
"""Ventana del sistema de archivos simulado.

La vista presenta el árbol de carpetas, el contenido de la carpeta actual
y una vista previa automática de los elementos seleccionados.

Las reglas y operaciones del sistema siguen estando en el controlador.
"""

from __future__ import annotations

import posixpath
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Callable


# ----------------------------------------------------------------------
# Iconos de 16x16 dibujados con rectángulos.
# ----------------------------------------------------------------------

def _dibujar(
    rectangulos: list[tuple[str, tuple[int, int, int, int]]]
) -> tk.PhotoImage:
    imagen = tk.PhotoImage(width=16, height=16)

    for color, area in rectangulos:
        imagen.put(color, to=area)

    return imagen


def _crear_iconos() -> dict[str, tk.PhotoImage]:

    def carpeta(borde: str, relleno: str) -> tk.PhotoImage:
        return _dibujar([
            (borde, (1, 2, 7, 4)),
            (borde, (0, 4, 16, 14)),
            (relleno, (1, 5, 15, 13)),
        ])

    def archivo(relleno: str, lineas: str) -> tk.PhotoImage:
        return _dibujar([
            ("#7a7a7a", (3, 1, 13, 15)),
            (relleno, (4, 2, 12, 14)),
            (lineas, (5, 5, 11, 6)),
            (lineas, (5, 8, 11, 9)),
            (lineas, (5, 11, 9, 12)),
        ])

    return {
        "carpeta": carpeta("#c9932b", "#f2c14e"),
        "carpeta_bloqueada": carpeta("#7a7a7a", "#c4c4c4"),
        "archivo": archivo("#ffffff", "#9aa5b1"),
        "ejecutable": archivo("#e3f4e4", "#2e7d32"),
    }


def _texto_permisos(elemento: dict[str, Any]) -> str:
    permisos = elemento.get("permisos", {})

    letras = "".join(
        letra if permisos.get(clave) else "-"
        for clave, letra in (
            ("lectura", "r"),
            ("escritura", "w"),
            ("ejecucion", "x"),
        )
    )

    return ("d" if elemento.get("tipo") == "carpeta" else "-") + letras


def _texto_tamano(elemento: dict[str, Any]) -> str:
    if elemento.get("tipo") == "carpeta":
        return "—"

    tamano = float(elemento.get("tamano", 0))

    for unidad in ("B", "KB", "MB"):
        if tamano < 1024:
            return (
                f"{tamano:.0f} {unidad}"
                if unidad == "B"
                else f"{tamano:.1f} {unidad}"
            )

        tamano /= 1024

    return f"{tamano:.1f} GB"


# ----------------------------------------------------------------------
# Ventana principal del sistema de archivos.
# ----------------------------------------------------------------------

class VentanaArchivos:
    """Vista del sistema de archivos virtual."""

    def __init__(
        self,
        master: tk.Misc,
        controlador: Any,
        al_cerrar: Callable[[], None] | None = None,
        al_ejecutar: Callable[[str], str] | None = None,
        al_cerrar_sesion: Callable[[], None] | None = None,
    ) -> None:

        self.controlador = controlador
        self.al_cerrar = al_cerrar
        self.al_ejecutar = al_ejecutar
        self.al_cerrar_sesion = al_cerrar_sesion

        self.ruta = "/"
        self.elementos: dict[str, dict[str, Any]] = {}

        # Portapapeles temporal.
        self.portapapeles: dict[str, str] | None = None

        # Inicializar iconos antes de dibujar la tabla y el árbol.
        self.iconos = _crear_iconos()

        self.ventana = tk.Toplevel(master)
        self.ventana.title("Sistema de archivos simulado")
        self.ventana.geometry("1250x680")
        self.ventana.minsize(1000, 500)
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)

        # Menú contextual para las acciones sobre archivos y carpetas.
        self.menu = tk.Menu(self.ventana, tearoff=False)

        contenedor = ttk.Frame(self.ventana, padding=12)
        contenedor.pack(fill="both", expand=True)

        # --------------------------------------------------------------
        # Encabezado.
        # --------------------------------------------------------------

        encabezado = ttk.Frame(contenedor)
        encabezado.pack(fill="x", pady=(0, 10))

        ttk.Label(
            encabezado,
            text="Sistema de archivos simulado",
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")

        if self.al_cerrar_sesion is not None:
            ttk.Button(
                encabezado,
                text="Cerrar sesión",
                command=self.al_cerrar_sesion,
            ).pack(side="right")

        # --------------------------------------------------------------
        # Barra de ubicación y creación.
        # --------------------------------------------------------------

        barra = ttk.Frame(contenedor)
        barra.pack(fill="x", pady=(0, 8))

        ttk.Button(
            barra,
            text="Subir",
            command=self.subir,
        ).pack(side="left", padx=(0, 6))

        ttk.Label(
            barra,
            text="Ubicación:",
        ).pack(side="left")

        self.ruta_texto = tk.StringVar(value=self.ruta)

        ttk.Label(
            barra,
            textvariable=self.ruta_texto,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=5)

        ttk.Button(
            barra,
            text="Instalar programa",
            command=self.instalar,
        ).pack(side="right", padx=(6, 0))

        ttk.Button(
            barra,
            text="Crear archivo",
            command=lambda: self.crear("archivo"),
        ).pack(side="right", padx=(6, 0))

        ttk.Button(
            barra,
            text="Crear carpeta",
            command=lambda: self.crear("carpeta"),
        ).pack(side="right", padx=6)

        # --------------------------------------------------------------
        # Barra secundaria.
        # --------------------------------------------------------------

        opciones = ttk.Frame(contenedor)
        opciones.pack(fill="x", pady=(0, 8))

        ttk.Button(
            opciones,
            text="Papelera",
            command=self.abrir_papelera,
        ).pack(side="left", padx=(0, 8))

        self.orden_var = tk.StringVar(value="Nombre (A-Z)")

        ttk.Label(
            opciones,
            text="Ordenar por:",
        ).pack(side="left", padx=(0, 4))

        selector_orden = ttk.Combobox(
            opciones,
            textvariable=self.orden_var,
            values=(
                "Nombre (A-Z)",
                "Nombre (Z-A)",
                "Tipo",
                "Tamaño (menor a mayor)",
                "Tamaño (mayor a menor)",
                "Modificación (recientes)",
                "Modificación (antiguos)",
            ),
            state="readonly",
            width=25,
        )

        selector_orden.pack(side="left")

        selector_orden.bind(
            "<<ComboboxSelected>>",
            lambda _evento: self.actualizar(),
        )

        self.estado_portapapeles = tk.StringVar(
            value="Portapapeles vacío"
        )

        ttk.Label(
            opciones,
            textvariable=self.estado_portapapeles,
        ).pack(side="left", padx=12)

        ttk.Button(
            opciones,
            text="Actualizar",
            command=self.actualizar,
        ).pack(side="right")

        # --------------------------------------------------------------
        # Panel dividido: árbol, tabla y vista previa.
        # --------------------------------------------------------------

        panel = ttk.PanedWindow(
            contenedor,
            orient="horizontal",
        )
        panel.pack(fill="both", expand=True)

        # Árbol de carpetas.
        marco_arbol = ttk.Frame(panel)

        self.arbol = ttk.Treeview(
            marco_arbol,
            show="tree",
            selectmode="browse",
        )

        self.arbol.column("#0", width=190)

        barra_arbol = ttk.Scrollbar(
            marco_arbol,
            orient="vertical",
            command=self.arbol.yview,
        )

        self.arbol.configure(yscrollcommand=barra_arbol.set)

        self.arbol.pack(
            side="left",
            fill="both",
            expand=True,
        )

        barra_arbol.pack(
            side="right",
            fill="y",
        )

        self.arbol.bind(
            "<<TreeviewSelect>>",
            self._al_elegir_en_arbol,
        )

        panel.add(marco_arbol, weight=1)

        # Tabla de archivos.
        marco_tabla = ttk.Frame(panel)

        columnas = (
            "tipo",
            "tamano",
            "creado",
            "modificado",
            "permisos",
        )

        self.tabla = ttk.Treeview(
            marco_tabla,
            columns=columnas,
            show="tree headings",
            selectmode="browse",
        )

        self.tabla.heading("#0", text="Nombre")
        self.tabla.column("#0", width=180)

        titulos = {
            "tipo": "Tipo",
            "tamano": "Tamaño",
            "creado": "Creado",
            "modificado": "Modificado",
            "permisos": "Permisos",
        }

        anchos = {
            "tipo": 75,
            "tamano": 75,
            "creado": 115,
            "modificado": 115,
            "permisos": 75,
        }

        for columna in columnas:
            self.tabla.heading(
                columna,
                text=titulos[columna],
            )

            self.tabla.column(
                columna,
                width=anchos[columna],
                anchor="w",
            )

        barra_tabla = ttk.Scrollbar(
            marco_tabla,
            orient="vertical",
            command=self.tabla.yview,
        )

        self.tabla.configure(
            yscrollcommand=barra_tabla.set,
        )

        self.tabla.pack(
            side="left",
            fill="both",
            expand=True,
        )

        barra_tabla.pack(
            side="right",
            fill="y",
        )

        self.tabla.bind(
            "<Double-1>",
            self.abrir_seleccion,
        )

        self.tabla.bind(
            "<<TreeviewSelect>>",
            self._mostrar_propiedades,
        )

        self.tabla.bind(
            "<Button-3>",
            self._menu_contextual,
        )

        panel.add(marco_tabla, weight=3)

        # --------------------------------------------------------------
        # Panel lateral de vista previa automática.
        # --------------------------------------------------------------

        marco_previa = ttk.Frame(
            panel,
            padding=8,
        )

        ttk.Label(
            marco_previa,
            text="Vista previa",
            font=("Segoe UI", 12, "bold"),
        ).pack(
            anchor="w",
            pady=(0, 6),
        )

        self.vista_titulo = tk.StringVar(
            value="Selecciona un archivo"
        )

        ttk.Label(
            marco_previa,
            textvariable=self.vista_titulo,
            font=("Segoe UI", 10, "bold"),
            wraplength=230,
        ).pack(anchor="w")

        self.vista_info = tk.StringVar(value="")

        ttk.Label(
            marco_previa,
            textvariable=self.vista_info,
            wraplength=230,
            justify="left",
        ).pack(
            anchor="w",
            pady=(5, 8),
        )

        marco_texto_previa = ttk.Frame(marco_previa)
        marco_texto_previa.pack(
            fill="both",
            expand=True,
        )

        self.vista_texto = tk.Text(
            marco_texto_previa,
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
            width=30,
        )

        barra_previa = ttk.Scrollbar(
            marco_texto_previa,
            orient="vertical",
            command=self.vista_texto.yview,
        )

        self.vista_texto.configure(
            yscrollcommand=barra_previa.set,
        )

        self.vista_texto.pack(
            side="left",
            fill="both",
            expand=True,
        )

        barra_previa.pack(
            side="right",
            fill="y",
        )

        panel.add(marco_previa, weight=2)

        # --------------------------------------------------------------
        # Información inferior.
        # --------------------------------------------------------------

        self.propiedades = tk.StringVar(value="")

        ttk.Label(
            contenedor,
            textvariable=self.propiedades,
        ).pack(
            anchor="w",
            pady=(8, 0),
        )

        self.estado = tk.StringVar(
            value="Doble clic en una carpeta para entrar."
        )

        ttk.Label(
            contenedor,
            textvariable=self.estado,
        ).pack(
            anchor="w",
            pady=(2, 0),
        )

        self.actualizar()

    # ------------------------------------------------------------------
    # Ventana.
    # ------------------------------------------------------------------

    def existe(self) -> bool:
        return bool(self.ventana.winfo_exists())

    def traer_al_frente(self) -> None:
        if self.existe():
            self.ventana.deiconify()
            self.ventana.lift()
            self.ventana.focus_set()

    def cerrar(self) -> None:
        if self.al_cerrar:
            self.al_cerrar()

        self.ventana.destroy()

    # ------------------------------------------------------------------
    # Iconos.
    # ------------------------------------------------------------------

    def _icono(self, elemento: dict[str, Any]) -> tk.PhotoImage:
        permisos = elemento.get("permisos", {})

        if elemento.get("tipo") == "carpeta":
            return self.iconos[
                "carpeta" if permisos.get("ejecucion")
                else "carpeta_bloqueada"
            ]

        return self.iconos[
            "ejecutable" if permisos.get("ejecucion")
            else "archivo"
        ]

    # ------------------------------------------------------------------
    # Dibujar árbol y tabla.
    # ------------------------------------------------------------------

    def _llenar_arbol(self, nodo: str) -> None:
        try:
            hijos = self.controlador.listar(nodo)
        except Exception:
            return

        for hijo in hijos:
            if hijo.get("tipo") != "carpeta":
                continue

            ruta = posixpath.join(nodo, hijo["nombre"])

            self.arbol.insert(
                nodo,
                "end",
                iid=ruta,
                text=" " + hijo["nombre"],
                image=self._icono(hijo),
            )

            self._llenar_arbol(ruta)

    def _dibujar_arbol(self) -> None:
        abiertas = {"/"} | {
            nodo
            for nodo in self._todos_los_nodos()
            if self.arbol.item(nodo, "open")
        }

        self.arbol.delete(*self.arbol.get_children())

        self.arbol.insert(
            "",
            "end",
            iid="/",
            text=" / (raíz)",
            image=self.iconos["carpeta"],
        )

        self._llenar_arbol("/")

        ruta = self.ruta

        while ruta != "/":
            abiertas.add(ruta)
            ruta = posixpath.dirname(ruta)

        for nodo in abiertas:
            if self.arbol.exists(nodo):
                self.arbol.item(nodo, open=True)

        if self.arbol.exists(self.ruta):
            self.arbol.selection_set(self.ruta)
            self.arbol.see(self.ruta)

    def _todos_los_nodos(self, padre: str = "") -> list[str]:
        nodos = []

        for nodo in self.arbol.get_children(padre):
            nodos.append(nodo)
            nodos.extend(self._todos_los_nodos(nodo))

        return nodos

    def _dibujar_tabla(
        self,
        elementos: list[dict[str, Any]],
    ) -> None:

        orden = self.orden_var.get()

        if orden == "Nombre (A-Z)":
            elementos.sort(
                key=lambda e: e["nombre"].casefold()
            )

        elif orden == "Nombre (Z-A)":
            elementos.sort(
                key=lambda e: e["nombre"].casefold(),
                reverse=True,
            )

        elif orden == "Tipo":
            elementos.sort(
                key=lambda e: (
                    0 if e["tipo"] == "carpeta" else 1,
                    e["nombre"].casefold(),
                )
            )

        elif orden == "Tamaño (menor a mayor)":
            elementos.sort(
                key=lambda e: e.get("tamano", 0)
            )

        elif orden == "Tamaño (mayor a menor)":
            elementos.sort(
                key=lambda e: e.get("tamano", 0),
                reverse=True,
            )

        elif orden == "Modificación (recientes)":
            elementos.sort(
                key=lambda e: e.get("modificado", ""),
                reverse=True,
            )

        elif orden == "Modificación (antiguos)":
            elementos.sort(
                key=lambda e: e.get("modificado", "")
            )

        self.tabla.delete(*self.tabla.get_children())
        self.elementos = {}

        for elemento in elementos:
            ruta = posixpath.join(
                self.ruta,
                elemento["nombre"],
            )

            self.elementos[ruta] = elemento

            self.tabla.insert(
                "",
                "end",
                iid=ruta,
                text=" " + elemento["nombre"],
                image=self._icono(elemento),
                values=(
                    elemento["tipo"],
                    _texto_tamano(elemento),
                    elemento["creado"],
                    elemento["modificado"],
                    _texto_permisos(elemento),
                ),
            )

        self.propiedades.set("")
        self._limpiar_vista_previa()

    def actualizar(self) -> None:
        while True:
            try:
                elementos = list(
                    self.controlador.listar(self.ruta) or []
                )
                break

            except Exception as error:
                if self.ruta == "/":
                    self.estado.set(
                        f"No se pudo listar la raíz: {error}"
                    )
                    return

                self.ruta = posixpath.dirname(self.ruta)

        self.ruta_texto.set(self.ruta)
        self._dibujar_tabla(elementos)
        self._dibujar_arbol()

        self.estado.set(
            f"{len(elementos)} elemento(s). "
            "Doble clic en una carpeta para entrar."
        )

    # ------------------------------------------------------------------
    # Navegación.
    # ------------------------------------------------------------------

    def ir_a(self, ruta: str) -> None:
        try:
            elementos = list(
                self.controlador.listar(ruta) or []
            )

        except Exception as error:
            messagebox.showerror(
                "No se pudo abrir la carpeta",
                str(error),
                parent=self.ventana,
            )

            if self.arbol.exists(self.ruta):
                self.arbol.selection_set(self.ruta)

            return

        self.ruta = ruta
        self.ruta_texto.set(ruta)

        self._dibujar_tabla(elementos)

        if self.arbol.exists(ruta):
            self.arbol.selection_set(ruta)
            self.arbol.see(ruta)

        self.estado.set(
            f"{len(elementos)} elemento(s). "
            "Doble clic en una carpeta para entrar."
        )

    def mostrar_archivo(self, ruta: str) -> None:
        carpeta = posixpath.dirname(ruta) or "/"
        self.ir_a(carpeta)

        if self.ruta != carpeta:
            return

        if self.tabla.exists(ruta):
            self.tabla.selection_set(ruta)
            self.tabla.focus(ruta)
            self.tabla.see(ruta)

            self.estado.set(f"Archivo encontrado: {ruta}")

        else:
            self.estado.set(
                f"El archivo {ruta} ya no existe en esta carpeta."
            )

    def _al_elegir_en_arbol(self, _evento: Any = None) -> None:
        seleccion = self.arbol.selection()

        if seleccion and seleccion[0] != self.ruta:
            self.ir_a(seleccion[0])

    def subir(self) -> None:
        if self.ruta != "/":
            self.ir_a(posixpath.dirname(self.ruta))

    def _seleccion(
        self,
    ) -> tuple[str, dict[str, Any]] | None:

        seleccion = self.tabla.selection()

        if not seleccion or seleccion[0] not in self.elementos:
            messagebox.showinfo(
                "Selecciona un elemento",
                "Elige un archivo o carpeta de la lista.",
                parent=self.ventana,
            )
            return None

        return seleccion[0], self.elementos[seleccion[0]]

    # ------------------------------------------------------------------
    # Propiedades y vista previa automática.
    # ------------------------------------------------------------------

    def _mostrar_propiedades(self, _evento: Any = None) -> None:
        seleccion = self.tabla.selection()

        if not seleccion or seleccion[0] not in self.elementos:
            self.propiedades.set("")
            self._limpiar_vista_previa()
            return

        ruta = seleccion[0]
        elemento = self.elementos[ruta]

        self.propiedades.set(
            f"Ruta: {ruta}   |   "
            f"Tipo: {elemento['tipo']}   |   "
            f"Tamaño: {_texto_tamano(elemento)}   |   "
            f"Permisos: {_texto_permisos(elemento)}"
        )

        self._actualizar_vista_previa(ruta, elemento)

    def _limpiar_vista_previa(self) -> None:
        self.vista_titulo.set("Selecciona un archivo")
        self.vista_info.set("")

        self.vista_texto.configure(state="normal")
        self.vista_texto.delete("1.0", "end")
        self.vista_texto.configure(state="disabled")

    def _actualizar_vista_previa(
        self,
        ruta: str,
        elemento: dict[str, Any],
    ) -> None:

        self.vista_titulo.set(elemento["nombre"])

        informacion = (
            f"Tipo: {elemento['tipo']}\n"
            f"Tamaño: {_texto_tamano(elemento)}\n"
            f"Modificado: {elemento.get('modificado', '—')}"
        )

        self.vista_info.set(informacion)

        self.vista_texto.configure(state="normal")
        self.vista_texto.delete("1.0", "end")

        if elemento["tipo"] == "carpeta":
            self.vista_texto.insert(
                "1.0",
                "Es una carpeta.\n\n"
                "Haz doble clic para consultar su contenido.",
            )

            self.vista_texto.configure(state="disabled")
            return

        extensiones_texto = {
            ".txt", ".py", ".json", ".csv", ".md",
            ".html", ".htm", ".css", ".js", ".xml",
            ".yaml", ".yml", ".log", ".ini", ".sh",
            ".c", ".cpp", ".h", ".java", ".sql",
        }

        extension = posixpath.splitext(
            elemento["nombre"]
        )[1].lower()

        if extension not in extensiones_texto:
            self.vista_texto.insert(
                "1.0",
                "No hay vista previa disponible para este formato.\n\n"
                "Puedes consultar sus propiedades o utilizar "
                "las acciones del menú contextual.",
            )

            self.vista_texto.configure(state="disabled")
            return

        try:
            contenido = self.controlador.leer(ruta)

            if contenido is None or contenido == "":
                contenido = "Este archivo está vacío."

            self.vista_texto.insert(
                "1.0",
                str(contenido),
            )

        except Exception as error:
            self.vista_texto.insert(
                "1.0",
                f"No se pudo mostrar la vista previa:\n\n{error}",
            )

        self.vista_texto.configure(state="disabled")

    # ------------------------------------------------------------------
    # Apertura de elementos.
    # ------------------------------------------------------------------

    def abrir_seleccion(self, _evento: Any = None) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        if elemento["tipo"] == "carpeta":
            self.ir_a(ruta)
        else:
            self.leer()

    # ------------------------------------------------------------------
    # Menú contextual.
    # ------------------------------------------------------------------

    def _menu_contextual(self, evento: Any) -> None:
        fila = self.tabla.identify_row(evento.y)

        if fila:
            self.tabla.selection_set(fila)
            self.tabla.focus(fila)

        menu = self.menu
        menu.delete(0, "end")

        if fila and fila in self.elementos:
            elemento = self.elementos[fila]
            es_carpeta = elemento["tipo"] == "carpeta"

            if es_carpeta:
                menu.add_command(
                    label="Abrir carpeta",
                    command=lambda: self.ir_a(fila),
                )
            else:
                menu.add_command(
                    label="Abrir / leer",
                    command=self.leer,
                )

                menu.add_command(
                    label="Modificar",
                    command=self.modificar,
                )

            menu.add_separator()

            menu.add_command(
                label="Copiar",
                command=self.copiar,
            )

            menu.add_command(
                label="Cortar",
                command=self.cortar,
            )

            menu.add_command(
                label="Pegar aquí",
                command=lambda: self.pegar(
                    fila if es_carpeta else self.ruta
                ),
                state=(
                    "normal"
                    if self.portapapeles
                    else "disabled"
                ),
            )

            menu.add_separator()

            menu.add_command(
                label="Eliminar",
                command=self.eliminar,
            )

            menu.add_command(
                label="Permisos",
                command=self.permisos,
            )

            if not es_carpeta and self.al_ejecutar is not None:
                menu.add_command(
                    label="Ejecutar",
                    command=self.ejecutar,
                )

        else:
            menu.add_command(
                label="Pegar",
                command=self.pegar,
                state=(
                    "normal"
                    if self.portapapeles
                    else "disabled"
                ),
            )

            menu.add_command(
                label="Actualizar",
                command=self.actualizar,
            )

        self.menu.tk_popup(evento.x_root, evento.y_root)

    # ------------------------------------------------------------------
    # Operaciones del portapapeles.
    # ------------------------------------------------------------------

    def copiar(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        self.portapapeles = {
            "ruta": ruta,
            "operacion": "copiar",
        }

        self.estado_portapapeles.set(
            f"Copiando: {elemento['nombre']}"
        )

        self.estado.set(
            f"«{elemento['nombre']}» preparado para copiar"
        )

    def cortar(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        self.portapapeles = {
            "ruta": ruta,
            "operacion": "cortar",
        }

        self.estado_portapapeles.set(
            f"Cortando: {elemento['nombre']}"
        )

        self.estado.set(
            f"«{elemento['nombre']}» preparado para mover"
        )

    def pegar(self, destino: str | None = None) -> None:
        if self.portapapeles is None:
            messagebox.showinfo(
                "Portapapeles vacío",
                "Primero selecciona un archivo o carpeta "
                "y pulsa Copiar o Cortar.",
                parent=self.ventana,
            )
            return

        ruta_origen = self.portapapeles["ruta"]
        operacion = self.portapapeles["operacion"]
        ruta_destino = destino or self.ruta

        try:
            if operacion == "copiar":
                elemento = self.controlador.copiar(
                    ruta_origen,
                    ruta_destino,
                )

                mensaje = (
                    f"«{elemento['nombre']}» copiado correctamente"
                )

            elif operacion == "cortar":
                elemento = self.controlador.mover(
                    ruta_origen,
                    ruta_destino,
                )

                mensaje = (
                    f"«{elemento['nombre']}» movido correctamente"
                )

                self.portapapeles = None

                self.estado_portapapeles.set(
                    "Portapapeles vacío"
                )

            else:
                raise ValueError(
                    "Operación de portapapeles no válida"
                )

            # Si se pegó en otra carpeta, mostrar su contenido.
            if ruta_destino != self.ruta:
                self.ir_a(ruta_destino)
            else:
                self.actualizar()

            self.estado.set(mensaje)

        except Exception as error:
            messagebox.showerror(
                "No se pudo pegar",
                str(error),
                parent=self.ventana,
            )

    # ------------------------------------------------------------------
    # Crear e instalar.
    # ------------------------------------------------------------------

    def crear(self, tipo: str) -> None:
        nombre = simpledialog.askstring(
            "Crear elemento",
            f"Nombre del {tipo}:",
            parent=self.ventana,
        )

        if nombre is None:
            return

        try:
            self.controlador.crear(
                self.ruta,
                nombre.strip(),
                tipo,
            )

            self.actualizar()

            self.estado.set(
                f"{tipo.capitalize()} «{nombre.strip()}» creado"
            )

        except Exception as error:
            messagebox.showerror(
                "No se pudo crear",
                str(error),
                parent=self.ventana,
            )

    def instalar(self) -> None:
        nombre = simpledialog.askstring(
            "Instalar programa",
            "Nombre del programa:",
            parent=self.ventana,
        )

        if nombre is None:
            return

        tamano = simpledialog.askinteger(
            "Instalar programa",
            "Tamaño del programa en MB:\n"
            "(más tamaño = más memoria al ejecutarlo)",
            parent=self.ventana,
            minvalue=1,
            maxvalue=100000,
        )

        if tamano is None:
            return

        try:
            programa = self.controlador.instalar(
                nombre.strip(),
                tamano,
            )

        except Exception as error:
            messagebox.showerror(
                "No se pudo instalar",
                str(error),
                parent=self.ventana,
            )
            return

        self.ruta = "/programas"
        self.actualizar()

        ruta = f"/programas/{programa['nombre']}"

        if self.tabla.exists(ruta):
            self.tabla.selection_set(ruta)
            self.tabla.see(ruta)

        self.estado.set(
            f"«{programa['nombre']}» instalado ({tamano} MB). "
            "Selecciónalo para consultar su información."
        )

    # ------------------------------------------------------------------
    # Leer archivos.
    # ------------------------------------------------------------------

    def leer(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        if elemento["tipo"] == "carpeta":
            self.ir_a(ruta)
            return

        try:
            contenido = self.controlador.leer(ruta)

        except Exception as error:
            messagebox.showerror(
                "No se pudo leer",
                str(error),
                parent=self.ventana,
            )
            return

        ventana = tk.Toplevel(self.ventana)

        ventana.title(
            f"Lectura: {posixpath.basename(ruta)}"
        )

        ventana.geometry("560x380")

        ttk.Label(
            ventana,
            text="Solo lectura. Para editar, cierra y usa Modificar.",
            padding=(10, 0, 10, 10),
        ).pack(
            side="bottom",
            anchor="w",
        )

        texto = tk.Text(
            ventana,
            wrap="word",
        )

        texto.pack(
            side="top",
            fill="both",
            expand=True,
            padx=10,
            pady=10,
        )

        texto.insert("1.0", str(contenido))
        texto.configure(state="disabled")

    # ------------------------------------------------------------------
    # Vista previa manual, conservada por compatibilidad.
    # La vista principal ahora se actualiza automáticamente.
    # ------------------------------------------------------------------

    def vista_previa(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        if elemento["tipo"] == "carpeta":
            messagebox.showinfo(
                "Vista previa",
                "Selecciona un archivo, no una carpeta.",
                parent=self.ventana,
            )
            return

        try:
            contenido = self.controlador.leer(ruta)

        except Exception as error:
            messagebox.showerror(
                "No se pudo mostrar la vista previa",
                str(error),
                parent=self.ventana,
            )
            return

        ventana = tk.Toplevel(self.ventana)

        ventana.title(
            f"Vista previa: {elemento['nombre']}"
        )

        ventana.geometry("620x450")
        ventana.minsize(400, 300)

        marco = ttk.Frame(
            ventana,
            padding=12,
        )

        marco.pack(
            fill="both",
            expand=True,
        )

        ttk.Label(
            marco,
            text=elemento["nombre"],
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w")

        informacion = (
            f"Tipo: {elemento['tipo']}    "
            f"Tamaño: {_texto_tamano(elemento)}"
        )

        ttk.Label(
            marco,
            text=informacion,
        ).pack(
            anchor="w",
            pady=(4, 10),
        )

        marco_contenido = ttk.Frame(marco)

        marco_contenido.pack(
            fill="both",
            expand=True,
        )

        texto = tk.Text(
            marco_contenido,
            wrap="word",
            font=("Consolas", 10),
        )

        barra = ttk.Scrollbar(
            marco_contenido,
            orient="vertical",
            command=texto.yview,
        )

        texto.configure(
            yscrollcommand=barra.set,
        )

        texto.pack(
            side="left",
            fill="both",
            expand=True,
        )

        barra.pack(
            side="right",
            fill="y",
        )

        if contenido:
            texto.insert("1.0", str(contenido))
        else:
            texto.insert("1.0", "Este archivo está vacío.")

        texto.configure(state="disabled")

        ttk.Button(
            marco,
            text="Cerrar",
            command=ventana.destroy,
        ).pack(
            anchor="e",
            pady=(10, 0),
        )

    # ------------------------------------------------------------------
    # Modificar archivos.
    # ------------------------------------------------------------------

    def modificar(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        if elemento["tipo"] == "carpeta":
            messagebox.showinfo(
                "Modificar archivo",
                "Selecciona un archivo, no una carpeta.",
                parent=self.ventana,
            )
            return

        try:
            contenido = self.controlador.leer(ruta)

        except Exception as error:
            messagebox.showerror(
                "No se pudo abrir el archivo",
                str(error),
                parent=self.ventana,
            )
            return

        nombre = posixpath.basename(ruta)

        editor = tk.Toplevel(self.ventana)

        editor.title(f"Modificar: {nombre}")
        editor.geometry("620x440")
        editor.minsize(400, 250)

        botones = ttk.Frame(
            editor,
            padding=(10, 0, 10, 10),
        )

        botones.pack(
            side="bottom",
            fill="x",
        )

        aviso = tk.StringVar(
            value="Ctrl+S para guardar"
        )

        ttk.Label(
            botones,
            textvariable=aviso,
        ).pack(side="left")

        caja = tk.Text(
            editor,
            wrap="word",
            undo=True,
        )

        caja.pack(
            side="top",
            fill="both",
            expand=True,
            padx=10,
            pady=10,
        )

        caja.insert("1.0", str(contenido))
        caja.edit_modified(False)
        caja.focus_set()

        def guardar(_evento: Any = None) -> bool:
            try:
                self.controlador.modificar(
                    ruta,
                    caja.get("1.0", "end-1c"),
                )

            except Exception as error:
                messagebox.showerror(
                    "No se pudo guardar",
                    str(error),
                    parent=editor,
                )
                return False

            caja.edit_modified(False)
            editor.title(f"Modificar: {nombre}")
            aviso.set("Cambios guardados")

            self.actualizar()

            self.estado.set(
                f"Archivo «{nombre}» guardado"
            )

            return True

        def guardar_y_cerrar() -> None:
            if guardar():
                editor.destroy()

        def al_cerrar() -> None:
            if caja.edit_modified():
                respuesta = messagebox.askyesnocancel(
                    "Cambios sin guardar",
                    f"¿Guardar los cambios en «{nombre}»?",
                    parent=editor,
                )

                if respuesta is None:
                    return

                if respuesta and not guardar():
                    return

            editor.destroy()

        def al_cambiar(_evento: Any = None) -> None:
            if caja.edit_modified():
                editor.title(f"*Modificar: {nombre}")
                aviso.set("Hay cambios sin guardar")

        caja.bind(
            "<<Modified>>",
            al_cambiar,
        )

        editor.bind(
            "<Control-s>",
            guardar,
        )

        editor.protocol(
            "WM_DELETE_WINDOW",
            al_cerrar,
        )

        ttk.Button(
            botones,
            text="Cerrar",
            command=al_cerrar,
        ).pack(side="right")

        ttk.Button(
            botones,
            text="Guardar y cerrar",
            command=guardar_y_cerrar,
        ).pack(
            side="right",
            padx=6,
        )

        ttk.Button(
            botones,
            text="Guardar",
            command=guardar,
        ).pack(side="right")

    # ------------------------------------------------------------------
    # Papelera de reciclaje.
    # ------------------------------------------------------------------

    def abrir_papelera(self) -> None:
        ventana = tk.Toplevel(self.ventana)

        ventana.title("Papelera de reciclaje")
        ventana.geometry("850x420")
        ventana.minsize(650, 320)

        contenedor = ttk.Frame(
            ventana,
            padding=12,
        )

        contenedor.pack(
            fill="both",
            expand=True,
        )

        ttk.Label(
            contenedor,
            text="Papelera de reciclaje",
            font=("Segoe UI", 16, "bold"),
        ).pack(
            anchor="w",
            pady=(0, 10),
        )

        columnas = (
            "tipo",
            "tamano",
            "ruta",
            "eliminado",
        )

        tabla = ttk.Treeview(
            contenedor,
            columns=columnas,
            show="tree headings",
            selectmode="browse",
        )

        tabla.heading("#0", text="Nombre")
        tabla.heading("tipo", text="Tipo")
        tabla.heading("tamano", text="Tamaño")
        tabla.heading("ruta", text="Ubicación original")
        tabla.heading("eliminado", text="Fecha de eliminación")

        tabla.column("#0", width=160)
        tabla.column("tipo", width=80)
        tabla.column("tamano", width=80)
        tabla.column("ruta", width=200)
        tabla.column("eliminado", width=140)

        barra = ttk.Scrollbar(
            contenedor,
            orient="vertical",
            command=tabla.yview,
        )

        tabla.configure(
            yscrollcommand=barra.set,
        )

        tabla.pack(
            side="left",
            fill="both",
            expand=True,
        )

        barra.pack(
            side="left",
            fill="y",
        )

        elementos = {}

        def actualizar_papelera():
            tabla.delete(*tabla.get_children())
            elementos.clear()

            registros = self.controlador.listar_papelera()

            for indice, elemento in enumerate(registros):
                elementos[indice] = elemento

                tabla.insert(
                    "",
                    "end",
                    iid=str(indice),
                    text=elemento["nombre"],
                    values=(
                        elemento["tipo"],
                        _texto_tamano(elemento),
                        elemento["ruta_original"],
                        elemento["eliminado"],
                    ),
                )

            estado.set(
                f"{len(registros)} elemento(s) en la papelera."
            )

        def obtener_seleccion():
            seleccion = tabla.selection()

            if not seleccion:
                messagebox.showinfo(
                    "Selecciona un elemento",
                    "Elige un archivo o carpeta de la papelera.",
                    parent=ventana,
                )
                return None

            return int(seleccion[0])

        def restaurar_seleccion():
            indice = obtener_seleccion()

            if indice is None:
                return

            try:
                elemento = self.controlador.restaurar(indice)

                actualizar_papelera()
                self.actualizar()

                messagebox.showinfo(
                    "Elemento restaurado",
                    f"«{elemento['nombre']}» se restauró correctamente.",
                    parent=ventana,
                )

            except Exception as error:
                messagebox.showerror(
                    "No se pudo restaurar",
                    str(error),
                    parent=ventana,
                )

        def eliminar_seleccion():
            indice = obtener_seleccion()

            if indice is None:
                return

            elemento = elementos[indice]

            confirmar = messagebox.askyesno(
                "Eliminar definitivamente",
                f"¿Eliminar definitivamente «{elemento['nombre']}»?\n\n"
                "Esta acción no se puede deshacer.",
                parent=ventana,
            )

            if not confirmar:
                return

            try:
                self.controlador.eliminar_definitivamente(indice)
                actualizar_papelera()

            except Exception as error:
                messagebox.showerror(
                    "No se pudo eliminar",
                    str(error),
                    parent=ventana,
                )

        botones = ttk.Frame(contenedor)

        botones.pack(
            fill="x",
            pady=(10, 0),
        )

        ttk.Button(
            botones,
            text="Restaurar",
            command=restaurar_seleccion,
        ).pack(
            side="left",
            padx=(0, 6),
        )

        ttk.Button(
            botones,
            text="Eliminar definitivamente",
            command=eliminar_seleccion,
        ).pack(
            side="left",
            padx=6,
        )

        ttk.Button(
            botones,
            text="Actualizar",
            command=actualizar_papelera,
        ).pack(side="right")

        estado = tk.StringVar(value="")

        ttk.Label(
            contenedor,
            textvariable=estado,
        ).pack(
            anchor="w",
            pady=(8, 0),
        )

        actualizar_papelera()

    # ------------------------------------------------------------------
    # Eliminar elementos.
    # ------------------------------------------------------------------

    def eliminar(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        aviso = (
            f"¿Eliminar «{posixpath.basename(ruta)}» "
            "del sistema simulado?"
        )

        if elemento["tipo"] == "carpeta":
            aviso += (
                "\n\nSe eliminará también todo lo que contiene."
            )

        if not messagebox.askyesno(
            "Eliminar elemento",
            aviso,
            parent=self.ventana,
        ):
            return

        try:
            self.controlador.eliminar(ruta)
            self.actualizar()

            self.estado.set(
                f"«{posixpath.basename(ruta)}» eliminado"
            )

        except Exception as error:
            messagebox.showerror(
                "No se pudo eliminar",
                str(error),
                parent=self.ventana,
            )

    # ------------------------------------------------------------------
    # Ejecutar programas.
    # ------------------------------------------------------------------

    def ejecutar(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None or self.al_ejecutar is None:
            return

        ruta, elemento = seleccionado

        if elemento["tipo"] == "carpeta":
            messagebox.showinfo(
                "Ejecutar",
                "Selecciona un archivo, no una carpeta.",
                parent=self.ventana,
            )
            return

        try:
            mensaje = self.al_ejecutar(ruta)
            self.estado.set(mensaje)

            messagebox.showinfo(
                "Archivo ejecutado",
                mensaje,
                parent=self.ventana,
            )

        except Exception as error:
            messagebox.showerror(
                "No se pudo ejecutar",
                str(error),
                parent=self.ventana,
            )

    # ------------------------------------------------------------------
    # Permisos.
    # ------------------------------------------------------------------

    def permisos(self) -> None:
        seleccionado = self._seleccion()

        if seleccionado is None:
            return

        ruta, elemento = seleccionado

        actuales = elemento.get("permisos", {})
        es_carpeta = elemento["tipo"] == "carpeta"

        dialogo = tk.Toplevel(self.ventana)

        dialogo.title(
            f"Permisos: {posixpath.basename(ruta)}"
        )

        dialogo.transient(self.ventana)
        dialogo.grab_set()

        marco = ttk.Frame(
            dialogo,
            padding=16,
        )

        marco.pack(
            fill="both",
            expand=True,
        )

        ttk.Label(
            marco,
            text=f"Permisos de «{posixpath.basename(ruta)}»",
            font=("Segoe UI", 10, "bold"),
        ).pack(
            anchor="w",
            pady=(0, 8),
        )

        opciones = (
            (
                "lectura",
                "Lectura (r)",
                "listar su contenido"
                if es_carpeta
                else "ver su contenido",
            ),
            (
                "escritura",
                "Escritura (w)",
                "crear y eliminar dentro"
                if es_carpeta
                else "modificarlo",
            ),
            (
                "ejecucion",
                "Ejecución (x)",
                "entrar en ella"
                if es_carpeta
                else "ejecutarlo",
            ),
        )

        variables: dict[str, tk.BooleanVar] = {}

        for clave, etiqueta, significado in opciones:
            variables[clave] = tk.BooleanVar(
                value=bool(actuales.get(clave, False))
            )

            ttk.Checkbutton(
                marco,
                text=f"{etiqueta}: {significado}",
                variable=variables[clave],
            ).pack(
                anchor="w",
                pady=2,
            )

        def guardar() -> None:
            try:
                self.controlador.cambiar_permisos(
                    ruta,
                    {
                        clave: variable.get()
                        for clave, variable in variables.items()
                    },
                )

                dialogo.destroy()
                self.actualizar()

                self.estado.set(
                    f"Permisos de «{posixpath.basename(ruta)}» actualizados"
                )

            except Exception as error:
                messagebox.showerror(
                    "No se pudieron cambiar los permisos",
                    str(error),
                    parent=dialogo,
                )

        ttk.Button(
            marco,
            text="Guardar",
            command=guardar,
        ).pack(
            anchor="e",
            pady=(10, 0),
        )
