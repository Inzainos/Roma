"""Pieza 8 — agentes como configuración y cola de tareas con prioridad.

Un agente es config declarativa (nombre, modelo, nivel máximo, dominios
concedidos, presupuesto), no código. La cola ordena por prioridad y
antigüedad; su estado se persiste en Honeycomb por el cliente
autenticado cuando hay panal, y en memoria si no (declarado, no
disfrazado).

Clave fija `cola:roma` con overwrite atómico para evitar acumulación
infinita de claves con timestamp.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field


ESTADOS_VALIDOS = ("pendiente", "corriendo", "cerrada", "fallida")


@dataclass
class Agente:
    nombre: str
    modelo: str
    nivel_max: int = 1
    dominios_concedidos: tuple = ()
    presupuesto_tokens: int = 20000
    presupuesto_llamadas: int = 25


@dataclass
class Tarea:
    descripcion: str
    agente: str
    prioridad: int = 5  # 1 = más urgente
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    creada: float = field(default_factory=time.time)
    estado: str = "pendiente"  # pendiente|corriendo|cerrada|fallida
    evidencia: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.estado not in ESTADOS_VALIDOS:
            raise ValueError(f"estado inválido: {self.estado}; válidos: {ESTADOS_VALIDOS}")

    def a_dict(self) -> dict:
        return {
            "id": self.id, "descripcion": self.descripcion,
            "agente": self.agente, "prioridad": self.prioridad,
            "creada": self.creada, "estado": self.estado,
            "evidencia": self.evidencia,
        }


class Cola:
    """Cola por prioridad; persistencia opcional en Honeycomb."""

    CLAVE_FIJA = "cola:roma"

    def __init__(self, panal=None):
        self.tareas: list[Tarea] = []
        self.panal = panal  # HoneycombHTTP o None

    def encolar(self, tarea: Tarea) -> Tarea:
        self.tareas.append(tarea)
        self._persistir()
        return tarea

    def siguiente(self) -> Tarea | None:
        pendientes = [t for t in self.tareas if t.estado == "pendiente"]
        if not pendientes:
            return None
        elegida = min(pendientes, key=lambda t: (t.prioridad, t.creada))
        elegida.estado = "corriendo"
        self._persistir()
        return elegida

    def cerrar(self, tarea: Tarea, evidencia: dict) -> None:
        # Cierre solo con evidencia (hash/resultado), nunca de palabra.
        if not evidencia:
            raise ValueError("cerrar tarea exige evidencia")
        tarea.estado = "cerrada"
        tarea.evidencia = evidencia
        self._persistir()

    def limpiar_antiguas(self, max_edad_segundos: float = 86400) -> int:
        """Elimina tareas cerradas/fallidas más antiguas que max_edad_segundos.
        Retorna número de tareas eliminadas.
        """
        ahora = time.time()
        originales = len(self.tareas)
        self.tareas = [
            t for t in self.tareas
            if t.estado in ("pendiente", "corriendo") or (ahora - t.creada) < max_edad_segundos
        ]
        self._persistir()
        return originales - len(self.tareas)

    def _persistir(self) -> None:
        if self.panal is None:
            return
        # Clave fija con overwrite atómico (el manifiesto Honeycomb maneja atomicidad)
        self.panal.depositar(
            self.CLAVE_FIJA,
            {"tareas": [t.a_dict() for t in self.tareas]},
            tipo="estado",
        )
