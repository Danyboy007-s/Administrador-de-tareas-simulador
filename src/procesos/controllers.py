
# Lógica del administrador de tareas: cambios de estado, acciones y reloj.
# La interfaz NO cambia los procesos directamente: llama a estas funciones
# y muestra lo que devuelven. Si algo no se permite, se lanza ValueError.

import json
import random
from pathlib import Path

from src.procesos.models import (
    Proceso,
    NUEVO,
    LISTO,
    EN_EJECUCION,
    EN_ESPERA,
    TERMINADO,
)

RUTA = Path(__file__).resolve().parents[2] / "data" / "procesos.json"

TRANSICIONES = {
    NUEVO: (LISTO, TERMINADO),
    LISTO: (EN_EJECUCION, EN_ESPERA, TERMINADO),
    EN_EJECUCION: (LISTO, EN_ESPERA, TERMINADO),
    EN_ESPERA: (LISTO, TERMINADO),
    TERMINADO: (),
}

PROCESOS_SISTEMA = [
    ("systemd", 0, 12),
    ("Xorg", 1, 85),
]

CONSUMO_ALTO_MB = 1000
CONSUMO_MEDIO_MB = 300

RAM_TOTAL_MB = 8192


def nivel_consumo(memoria_mb):
    if memoria_mb >= CONSUMO_ALTO_MB:
        return "Alto"
    if memoria_mb >= CONSUMO_MEDIO_MB:
        return "Medio"
    return "Bajo"


class AdministradorProcesos:

    def __init__(self):
        # Información del planificador Round Robin.
        self._turnos = {}
        self._siguiente_turno = 0
        self._pulsos_en_cpu = 0

        # Porcentaje actual de uso simulado del CPU.
        self._uso_cpu = 0

        # Procesos iniciales del sistema.
        self.procesos = []

        for nombre, prioridad, memoria in PROCESOS_SISTEMA:
            self.crear(nombre, prioridad, memoria, critico=True)

    # ------------------------------------------------------------------
    # Guardar
    # ------------------------------------------------------------------

    def guardar(self):
        datos = [p.to_dict() for p in self.procesos]
        RUTA.parent.mkdir(exist_ok=True)

        RUTA.write_text(
            json.dumps(datos, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # Funciones de apoyo
    # ------------------------------------------------------------------

    def _buscar(self, pid):
        for p in self.procesos:
            if p.pid == pid:
                return p

        raise ValueError(f"No existe un proceso con PID {pid}")

    def _en_ejecucion(self):
        for p in self.procesos:
            if p.estado == EN_EJECUCION:
                return p

        return None

    def _cambiar(self, proceso, nuevo_estado):
        permitidos = TRANSICIONES[proceso.estado]

        if nuevo_estado not in permitidos:
            raise ValueError(
                f"{proceso.nombre} (PID {proceso.pid}) no puede pasar de "
                f"'{proceso.estado}' a '{nuevo_estado}'"
            )

        proceso.cambiar_estado(nuevo_estado)

        if nuevo_estado == LISTO:
            self._formar(proceso)

        elif nuevo_estado == EN_EJECUCION:
            self._pulsos_en_cpu = 0

    def _despachar(self):
        actual = self._en_ejecucion()

        if actual is None:
            listos = [
                p for p in self.procesos
                if p.estado == LISTO
            ]

            if listos:
                actual = min(
                    listos,
                    key=lambda p: self._turnos.get(p.pid, 0),
                )

                self._cambiar(actual, EN_EJECUCION)

        return actual

    def _formar(self, proceso):
        self._turnos[proceso.pid] = self._siguiente_turno
        self._siguiente_turno += 1

    @staticmethod
    def _quantum(proceso):
        return 1 + (10 - proceso.prioridad) // 2

    def _terminar(self, proceso):
        self._cambiar(proceso, TERMINADO)
        proceso.archivos_abiertos = []
        proceso.dispositivos = []

    # ------------------------------------------------------------------
    # Datos de rendimiento del sistema
    # ------------------------------------------------------------------

    def obtener_rendimiento(self):
        """
        Calcula el rendimiento simulado.

        CPU:
            Depende del proceso en ejecución, su prioridad
            y la cantidad de procesos esperando.

        RAM:
            Suma la memoria de todos los procesos no terminados.
        """

        proceso_actual = self._en_ejecucion()

        procesos_listos = [
            p for p in self.procesos
            if p.estado == LISTO
        ]

        # Calcular demanda del CPU.
        if proceso_actual is None:
            objetivo = 0

        else:
            # Mayor prioridad representa mayor demanda.
            demanda = 20 + (proceso_actual.prioridad * 6)

            # Los procesos esperando aumentan la carga de trabajo.
            carga_espera = min(len(procesos_listos) * 5, 25)

            objetivo = min(95, demanda + carga_espera)

        # Suavizar los cambios para la gráfica.
        self._uso_cpu = int(
            self._uso_cpu * 0.6 + objetivo * 0.4
        )

        # Llevar el consumo a cero cuando no existe actividad.
        if objetivo == 0 and self._uso_cpu < 2:
            self._uso_cpu = 0

        self._uso_cpu = max(0, min(100, self._uso_cpu))

        # Calcular RAM utilizada.
        memoria_usada = sum(
            p.memoria_mb
            for p in self.procesos
            if p.estado != TERMINADO
        )

        porcentaje_ram = min(
            100,
            round((memoria_usada / RAM_TOTAL_MB) * 100, 1),
        )

        return {
            "cpu": self._uso_cpu,
            "ram_usada": memoria_usada,
            "ram_total": RAM_TOTAL_MB,
            "ram_porcentaje": porcentaje_ram,
            "procesos_activos": sum(
                1 for p in self.procesos
                if p.estado != TERMINADO
            ),
            "proceso_actual": (
                proceso_actual.nombre
                if proceso_actual is not None
                else "Ninguno"
            ),
        }

    # ------------------------------------------------------------------
    # Acciones que utiliza la interfaz
    # ------------------------------------------------------------------

    def listar(self):
        return [
            {
                **p.to_dict(),
                "consumo": (
                    "—"
                    if p.estado == TERMINADO
                    else nivel_consumo(p.memoria_mb)
                ),
            }
            for p in self.procesos
        ]

    def crear(
        self,
        nombre,
        prioridad,
        memoria_mb,
        archivos_abiertos=None,
        critico=False,
    ):
        nombre = nombre.strip()

        if not nombre:
            raise ValueError("El nombre del proceso no puede estar vacío")

        if not 0 <= prioridad <= 10:
            raise ValueError("La prioridad debe estar entre 0 y 10")

        if memoria_mb <= 0:
            raise ValueError("La memoria debe ser mayor que 0 MB")

        nuevo_pid = max(
            (p.pid for p in self.procesos),
            default=0,
        ) + 1

        proceso = Proceso(
            nuevo_pid,
            nombre,
            prioridad,
            memoria_mb,
            ppid=0 if critico else 1,
            usuario="root" if critico else "usuario",
            tiempo_restante=(
                None if critico else random.randint(20, 60)
            ),
            archivos_abiertos=list(archivos_abiertos or []),
            critico=critico,
        )

        self.procesos.append(proceso)
        self.guardar()

        return proceso.to_dict()

    def ejecutar(self, pid):
        proceso = self._buscar(pid)

        if proceso.estado == EN_EJECUCION:
            raise ValueError(f"{proceso.nombre} ya está en ejecución")

        if proceso.estado == TERMINADO:
            raise ValueError(
                f"{proceso.nombre} ya terminó y no se puede ejecutar; "
                "ábrelo de nuevo como un proceso nuevo"
            )

        if proceso.estado in (NUEVO, EN_ESPERA):
            self._cambiar(proceso, LISTO)

        actual = self._en_ejecucion()

        if actual is not None:
            self._cambiar(actual, LISTO)

        self._cambiar(proceso, EN_EJECUCION)
        self.guardar()

        return proceso.to_dict()

    def pausar(self, pid):
        proceso = self._buscar(pid)

        if proceso.estado == EN_ESPERA:
            raise ValueError(
                f"{proceso.nombre} ya está en pausa (En espera)"
            )

        if proceso.estado == TERMINADO:
            raise ValueError(
                f"{proceso.nombre} ya terminó; no se puede pausar"
            )

        if proceso.estado == NUEVO:
            self._cambiar(proceso, LISTO)

        self._cambiar(proceso, EN_ESPERA)
        self.guardar()

        return proceso.to_dict()

    def relanzar(self, pid):
        proceso = self._buscar(pid)

        if proceso.estado != TERMINADO:
            raise ValueError(
                f"{proceso.nombre} sigue activo; "
                "no hace falta abrirlo de nuevo"
            )

        if proceso.critico:
            raise ValueError(
                "Los procesos del sistema solo arrancan al encender el equipo"
            )

        return self.crear(
            proceso.nombre,
            proceso.prioridad,
            proceso.memoria_mb,
        )

    def detener(self, pid):
        proceso = self._buscar(pid)

        if proceso.estado == TERMINADO:
            raise ValueError(f"{proceso.nombre} ya está terminado")

        self._terminar(proceso)
        self.guardar()

        return proceso.to_dict()

    # ------------------------------------------------------------------
    # Reloj de la simulación
    # ------------------------------------------------------------------

    def pulso(self):

        # 1. Admitir procesos nuevos.
        for p in self.procesos:
            if p.estado == NUEVO:
                self._cambiar(p, LISTO)

        # 2. Seleccionar proceso para el CPU.
        actual = self._despachar()

        # 3. Avanzar la ejecución.
        if actual is not None:
            actual.tiempo_cpu += 1

            if actual.tiempo_restante is not None:
                actual.tiempo_restante -= 1

            actual.contador_programa += 4

            self._pulsos_en_cpu += 1

            for nombre_registro in actual.registros:
                actual.registros[nombre_registro] = random.randint(0, 255)

            # 4. Comprobar si el proceso terminó.
            if (
                actual.tiempo_restante is not None
                and actual.tiempo_restante <= 0
            ):
                self._terminar(actual)

            # 5. Aplicar quantum de Round Robin.
            elif (
                self._pulsos_en_cpu >= self._quantum(actual)
                and any(p.estado == LISTO for p in self.procesos)
            ):
                self._cambiar(actual, LISTO)

        # 6. Despachar el siguiente proceso.
        self._despachar()

        self.guardar()
