"""Pieza 8 — agentes como configuración y cola de tareas con prioridad.

Un agente es config declarativa (nombre, modelo, nivel máximo, dominios
concedidos, presupuesto), no código. La cola ordena por prioridad y
antigüedad; su estado se persiste en Honeycomb por el cliente
autenticado cuando hay panal, y en memoria si no (declarado, no
disfrazado).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field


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

    def a_dict(self) -> dict:
        return {
            "id": self.id, "descripcion": self.descripcion,
            "agente": self.agente, "prioridad": self.prioridad,
            "creada": self.creada, "estado": self.estado,
            "evidencia": self.evidencia,
        }


class Cola:
    """Cola por prioridad; persistencia opcional en Honeycomb."""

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

    def _persistir(self) -> None:
        if self.panal is None:
            return
        clave = f"cola:roma-{int(time.time())}"
        self.panal.depositar(
            clave,
            {"tareas": [t.a_dict() for t in self.tareas]},
            tipo="estado",
        )
