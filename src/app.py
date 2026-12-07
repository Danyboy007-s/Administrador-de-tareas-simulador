
"""Punto de entrada gráfico del simulador.

Coordina los controladores, las ventanas y el único reloj de simulación.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from src.archivos.controllers import SistemaArchivos
from src.archivos.views import VentanaArchivos
from src.procesos.controllers import AdministradorProcesos
from src.procesos.views import VentanaProcesos, VentanaRendimiento
from src.usuarios.controllers import ControladorUsuarios
from src.usuarios.views import VentanaLogin


class Aplicacion:
    """Ventana principal y coordinador de la simulación."""

    def __init__(self, raiz: tk.Tk, usuario_actual: dict) -> None:
        self.raiz = raiz
        self.usuario_actual = usuario_actual

        self.raiz.title("Simulador de administrador de tareas")
        self.raiz.geometry("680x390")
        self.raiz.minsize(560, 330)

        self.procesos = AdministradorProcesos()
        self.archivos = SistemaArchivos()

        self.ventana_procesos: VentanaProcesos | None = None
        self.ventana_archivos: VentanaArchivos | None = None
        self.ventana_rendimiento: VentanaRendimiento | None = None

        self.segundos = 0
        self._after_id: str | None = None

        marco = ttk.Frame(raiz, padding=24)
        marco.pack(fill="both", expand=True)

        encabezado = ttk.Frame(marco)
        encabezado.pack(fill="x", pady=(0, 15))

        ttk.Label(
            encabezado,
            text="Simulador de sistema operativo",
            font=("Segoe UI", 20, "bold"),
        ).pack(side="left")

        ttk.Button(
            encabezado,
            text="Cerrar sesión",
            command=self.cerrar_sesion,
        ).pack(side="right")

        botones = ttk.Frame(marco)
        botones.pack(fill="x")

        ttk.Button(
            botones,
            text="Administrador de procesos",
            command=self.abrir_procesos,
        ).pack(fill="x", pady=5, ipady=8)

        ttk.Button(
            botones,
            text="Sistema de archivos",
            command=self.abrir_archivos,
        ).pack(fill="x", pady=5, ipady=8)

        self.reloj = tk.StringVar(value="Tiempo simulado: 00:00")

        ttk.Label(
            marco,
            textvariable=self.reloj,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(22, 0))

        ttk.Label(
            marco,
            text=(
                "Todo es simulado: los cambios se guardan en data/ "
                "y no modifican procesos ni archivos reales."
            ),
            wraplength=580,
        ).pack(anchor="w", pady=(8, 0))

        self.raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._programar_pulso()

    # ---------------------------------------------------------
    # Ventanas
    # ---------------------------------------------------------

    def abrir_procesos(self) -> None:
        if self.ventana_procesos is not None and self.ventana_procesos.existe():
            self.ventana_procesos.traer_al_frente()
            return

        self.ventana_procesos = VentanaProcesos(
            self.raiz,
            self.procesos,
            al_cerrar=lambda: setattr(self, "ventana_procesos", None),
            al_fallo_critico=self.fallo_critico,
            al_buscar_archivo=self.buscar_archivo,
            al_abrir_rendimiento=self.abrir_rendimiento,
        )

    def abrir_rendimiento(self) -> None:
        if (
            self.ventana_rendimiento is not None
            and self.ventana_rendimiento.existe()
        ):
            self.ventana_rendimiento.traer_al_frente()
            return

        self.ventana_rendimiento = VentanaRendimiento(
            self.raiz,
            al_cerrar=lambda: setattr(
                self,
                "ventana_rendimiento",
                None,
            ),
        )

        # Mostrar inmediatamente la medición actual.
        datos = self.procesos.obtener_rendimiento()
        self.ventana_rendimiento.actualizar_rendimiento(datos)

    def abrir_archivos(self) -> None:
        if self.ventana_archivos is not None and self.ventana_archivos.existe():
            self.ventana_archivos.traer_al_frente()
            return

        self.ventana_archivos = VentanaArchivos(
            self.raiz,
            self.archivos,
            al_cerrar=lambda: setattr(self, "ventana_archivos", None),
            al_ejecutar=self.ejecutar_archivo,
            al_cerrar_sesion=self.cerrar_sesion,
        )

    def buscar_archivo(self, ruta: str) -> None:
        self.abrir_archivos()

        if self.ventana_archivos is not None and self.ventana_archivos.existe():
            self.ventana_archivos.traer_al_frente()
            self.ventana_archivos.mostrar_archivo(ruta)

    # ---------------------------------------------------------
    # Comunicación entre archivos y procesos
    # ---------------------------------------------------------

    def ejecutar_archivo(self, ruta: str) -> str:
        archivo = self.archivos.ejecutar(ruta)

        memoria_mb = max(
            4,
            archivo["tamano"] // (1024 * 1024),
        )

        proceso = self.procesos.crear(
            archivo["nombre"],
            5,
            memoria_mb,
            archivos_abiertos=[ruta],
        )

        if self.ventana_procesos is not None and self.ventana_procesos.existe():
            self.ventana_procesos.actualizar()

        return (
            f"«{archivo['nombre']}» se cargó como el proceso PID {proceso['pid']}. "
            "Puedes verlo en el Administrador de procesos."
        )

    # ---------------------------------------------------------
    # Reloj central y actualización del rendimiento
    # ---------------------------------------------------------

    def _programar_pulso(self) -> None:
        self._after_id = self.raiz.after(1000, self._pulso)

    def _pulso(self) -> None:
        self.segundos += 1

        # Avanzar la simulación de procesos.
        self.procesos.pulso()

        # Actualizar reloj visual.
        minutos, segundos = divmod(self.segundos, 60)
        self.reloj.set(
            f"Tiempo simulado: {minutos:02d}:{segundos:02d}"
        )

        # Actualizar administrador de procesos.
        if self.ventana_procesos is not None and self.ventana_procesos.existe():
            self.ventana_procesos.actualizar()

        # Obtener una única medición de CPU y RAM por segundo.
        datos_rendimiento = self.procesos.obtener_rendimiento()

        # Actualizar el monitor si está abierto.
        if (
            self.ventana_rendimiento is not None
            and self.ventana_rendimiento.existe()
        ):
            self.ventana_rendimiento.actualizar_rendimiento(
                datos_rendimiento
            )

        self._programar_pulso()

    # ---------------------------------------------------------
    # Cierre y errores críticos
    # ---------------------------------------------------------

    def _detener_reloj(self) -> None:
        if self._after_id is not None:
            try:
                self.raiz.after_cancel(self._after_id)
            except tk.TclError:
                pass

            self._after_id = None

    def fallo_critico(self, proceso: dict) -> None:
        self._detener_reloj()

        padre = (
            self.ventana_procesos.ventana
            if self.ventana_procesos is not None
            else self.raiz
        )

        messagebox.showerror(
            "Fallo crítico del sistema",
            f"Se detuvo «{proceso['nombre']}» (PID {proceso['pid']}), "
            "un proceso crítico.\n\n"
            "El sistema no puede continuar y se apagará.\n"
            "Al volver a abrir el programa, el sistema arrancará de nuevo.",
            parent=padre,
        )

        self.cerrar()

    def cerrar(self) -> None:
        self._detener_reloj()

        # Destruir las ventanas secundarias antes de la principal.
        for ventana in (
            self.ventana_rendimiento,
            self.ventana_archivos,
            self.ventana_procesos,
        ):
            if ventana is not None and ventana.existe():
                ventana.ventana.destroy()

        self.raiz.destroy()

    def cerrar_sesion(self) -> None:
        self._detener_reloj()

        # Cerrar monitor de rendimiento.
        if self.ventana_rendimiento is not None:
            if self.ventana_rendimiento.existe():
                self.ventana_rendimiento.cerrar()
            self.ventana_rendimiento = None

        # Cerrar sistema de archivos.
        if self.ventana_archivos is not None:
            if self.ventana_archivos.existe():
                self.ventana_archivos.cerrar()
            self.ventana_archivos = None

        # Cerrar administrador de procesos.
        if self.ventana_procesos is not None:
            if self.ventana_procesos.existe():
                self.ventana_procesos.cerrar()
            self.ventana_procesos = None

        # Limpiar la ventana principal.
        for widget in self.raiz.winfo_children():
            widget.destroy()

        controlador_usuarios = ControladorUsuarios()

        VentanaLogin(
            self.raiz,
            controlador_usuarios,
            self._abrir_nueva_sesion,
        )

    def _abrir_nueva_sesion(self, usuario: dict) -> None:
        self.nueva_aplicacion = Aplicacion(self.raiz, usuario)


def main() -> None:
    raiz = tk.Tk()

    controlador_usuarios = ControladorUsuarios()
    aplicacion = None

    def abrir_sistema(usuario):
        nonlocal aplicacion
        aplicacion = Aplicacion(raiz, usuario)

    VentanaLogin(
        raiz,
        controlador_usuarios,
        abrir_sistema,
    )

    raiz.mainloop()


if __name__ == "__main__":
    try:
        main()
    except tk.TclError as error:
        messagebox.showerror(
            "No se pudo iniciar la aplicación",
            str(error),
        )
