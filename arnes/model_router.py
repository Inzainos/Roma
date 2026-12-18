"""Model Router — Ensemble inteligente para modelos locales Ollama.

Selecciona el modelo óptimo por tarea basándose en benchmarks reales.
Todos los modelos corren en Ollama local; el router solo decide cuál usar.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .adaptador_ollama import AdaptadorOllama, ErrorAdaptador
from .loop import Loop, Presupuestos
from .mediador import Mediador
from .herramientas import registro_completo
from .politica import Politica


class TipoTarea(Enum):
    CODIGO = "codigo"
    RAZONAMIENTO_LOGICO = "razonamiento_logico"
    CALCULO = "calculo"
    CHAT_GENERAL = "chat_general"
    PERSONALIDAD_CAPITAN = "personalidad_capitan"
    TOOL_CALLING = "tool_calling"
    DESCONOCIDO = "desconocido"


@dataclass
class ModeloConfig:
    nombre: str
    alias: str
    fortalezas: list[TipoTarea]
    velocidad_media_s: float
    tokens_tipicos: int
    soporta_tools: bool
    notas: str = ""


# Configuración basada en benchmarks reales (2026-12-18)
MODELOS = {
    "qwen2.5-coder:7b": ModeloConfig(
        nombre="qwen2.5-coder:7b",
        alias="qwen_coder",
        fortalezas=[TipoTarea.CODIGO, TipoTarea.TOOL_CALLING],
        velocidad_media_s=15.0,
        tokens_tipicos=150,
        soporta_tools=True,
        notas="Mejor código estructurado, tools nativas, JSON válido. Lento.",
    ),
    "llama3.2:3b": ModeloConfig(
        nombre="llama3.2:3b",
        alias="llama3",
        fortalezas=[TipoTarea.CHAT_GENERAL, TipoTarea.CALCULO, TipoTarea.CODIGO, TipoTarea.TOOL_CALLING],
        velocidad_media_s=5.0,
        tokens_tipicos=80,
        soporta_tools=True,
        notas="Mejor balance velocidad/calidad. Default seguro.",
    ),
    "nemotron-mini:latest": ModeloConfig(
        nombre="nemotron-mini:latest",
        alias="nemotron",
        fortalezas=[TipoTarea.RAZONAMIENTO_LOGICO, TipoTarea.CHAT_GENERAL, TipoTarea.CODIGO],
        velocidad_media_s=8.0,
        tokens_tipicos=100,
        soporta_tools=False,
        notas="Único que acierta lógica formal (silogismos). Sin tools nativas.",
    ),
    "capitan-deamon:latest": ModeloConfig(
        nombre="capitan-deamon:latest",
        alias="capitan",
        fortalezas=[TipoTarea.PERSONALIDAD_CAPITAN, TipoTarea.CHAT_GENERAL],
        velocidad_media_s=6.0,
        tokens_tipicos=700,
        soporta_tools=True,
        notas="Personalidad Capitán integrada. Muy verboso.",
    ),
    "gemma3:4b": ModeloConfig(
        nombre="gemma3:4b",
        alias="gemma3",
        fortalezas=[TipoTarea.RAZONAMIENTO_LOGICO],
        velocidad_media_s=20.0,
        tokens_tipicos=150,
        soporta_tools=True,
        notas="Lento, acierta lógica formal. Vision capability.",
    ),
}


# Patrones de detección de tarea (ordenados por prioridad)
PATRONES_TAREA = [
    (TipoTarea.CODIGO, [
        r"\b(código|code|función|function|python|script|clase|class|API|endpoint|refactor|debug|implementa)\b",
        r"\b(escribe|crea|genera).*\b(código|función|script|programa)\b",
    ]),
    (TipoTarea.RAZONAMIENTO_LOGICO, [
        r"\b(razona|demuestra|prueba|lógica|silogismo|deduce|infiere|contraejemplo)\b",
        r"\b(si todos|algunos son|ningún|necesariamente|implica|equivale)\b",
    ]),
    (TipoTarea.CALCULO, [
        r"\b(calcula|compute|suma|resta|multiplica|divide|porcentaje|ecuación)\b",
        r"^\s*\d+\s*[\+\-\*\/]\s*\d+",
    ]),
    (TipoTarea.PERSONALIDAD_CAPITAN, [
        r"\b(capitán|capitan|1n2a1n05|inzainos|ingzainos)\b",
        r"\b(saluda|presenta|identifícate|quién eres)\b",
    ]),
    (TipoTarea.TOOL_CALLING, [
        r"\b(lee|busca|obtén|descarga|ejecuta|guarda|archivo|herramienta|tool)\b",
    ]),
]


class ModelRouter:
    """Router inteligente: selecciona modelo óptimo por tarea."""

    def __init__(
        self,
        default_model: str = "llama3.2:3b",
        preferir_velocidad: bool = False,
        base_url: str = "http://127.0.0.1:11434",
    ):
        self.default_model = default_model
        self.preferir_velocidad = preferir_velocidad
        self.base_url = base_url
        self._cache_adaptadores: dict[str, AdaptadorOllama] = {}
        self._stats = {m: {"usos": 0, "exitos": 0, "fallos": 0, "tiempo_total": 0.0} for m in MODELOS}

    def _get_adaptador(self, modelo: str) -> AdaptadorOllama:
        if modelo not in self._cache_adaptadores:
            self._cache_adaptadores[modelo] = AdaptadorOllama(modelo, base_url=self.base_url)
        return self._cache_adaptadores[modelo]

    def detectar_tarea(self, prompt: str) -> TipoTarea:
        """Clasifica la tarea basándose en palabras clave del prompt."""
        prompt_lower = prompt.lower()
        for tipo, patrones in PATRONES_TAREA:
            for patron in patrones:
                if re.search(patron, prompt_lower, re.IGNORECASE):
                    return tipo
        return TipoTarea.DESCONOCIDO

    def seleccionar(
        self,
        prompt: str,
        requiere_tools: bool = False,
        velocidad_critica: bool = False,
        tarea_override: Optional[TipoTarea] = None,
    ) -> str:
        """Selecciona el mejor modelo para la tarea."""
        tarea = tarea_override or self.detectar_tarea(prompt)

        # Filtrar modelos que soportan tools si se requieren
        candidatos = [
            (nombre, cfg) for nombre, cfg in MODELOS.items()
            if not requiere_tools or cfg.soporta_tools
        ]

        if not candidatos:
            candidatos = list(MODELOS.items())

        # Puntuar cada candidato
        mejores = []
        for nombre, cfg in candidatos:
            score = 0

            # Bonus por fortaleza en la tarea detectada
            if tarea in cfg.fortalezas:
                score += 100

            # Penalización por velocidad si es crítica
            if velocidad_critica or self.preferir_velocidad:
                score -= cfg.velocidad_media_s * 2

            # Penalización por verbosidad (tokens)
            score -= cfg.tokens_tipicos / 100

            # Bonus por stats históricos
            stats = self._stats[nombre]
            if stats["usos"] > 0:
                tasa_exito = stats["exitos"] / stats["usos"]
                score += tasa_exito * 20

            mejores.append((score, nombre, cfg))

        # Ordenar por score descendente
        mejores.sort(key=lambda x: x[0], reverse=True)

        seleccionado = mejores[0][1]
        return seleccionado

    def ejecutar(
        self,
        prompt: str,
        requiere_tools: bool = False,
        velocidad_critica: bool = False,
        presupuestos: Optional[Presupuestos] = None,
        **kwargs
    ):
        """Ejecuta el prompt con el modelo óptimo seleccionado."""
        modelo = self.seleccionar(prompt, requiere_tools, velocidad_critica)
        adaptador = self._get_adaptador(modelo)

        # Configurar mediador y loop si se requieren tools
        if requiere_tools:
            from pathlib import Path
            import tempfile
            tmp = Path(tempfile.gettempdir()) / "roma_router"
            tmp.mkdir(exist_ok=True)
            registro_h = registro_completo(tmp, comandos_concedidos=("echo", "python3", "cat", "ls"))
            politica = Politica(agente="router", tarea="router", nivel_max=4, limite_llamadas=10)
            mediador = Mediador(registro_h, politica)
            loop = Loop(adaptador, mediador, presupuestos or Presupuestos(max_turnos=5, max_llamadas=10))
            esquemas = [{
                "nombre": "leer_archivo", "descripcion": "Lee archivo",
                "parametros": {"type": "object", "properties": {"ruta": {"type": "string"}}, "required": ["ruta"]}
            }]
            resultado = loop.correr([{"rol": "usuario", "contenido": prompt}], esquemas)
        else:
            resultado = adaptador.enviar([{"rol": "usuario", "contenido": prompt}], [])

        # Actualizar stats
        stats = self._stats[modelo]
        stats["usos"] += 1
        if hasattr(resultado, 'cierre'):
            if resultado.cierre.value == "respuesta_final":
                stats["exitos"] += 1
            else:
                stats["fallos"] += 1
            stats["tiempo_total"] += getattr(resultado, 'tiempo_total', 0)
        else:
            # adaptador directo
            stats["exitos"] += 1

        return resultado, modelo

    def stats(self) -> dict:
        """Devuelve estadísticas de uso por modelo."""
        return {
            nombre: {
                **cfg.__dict__,
                **stats,
                "tasa_exito": stats["exitos"] / stats["usos"] if stats["usos"] > 0 else 0,
                "tiempo_promedio": stats["tiempo_total"] / stats["usos"] if stats["usos"] > 0 else 0,
            }
            for nombre, (cfg, stats) in zip(MODELOS.keys(), [(MODELOS[n], self._stats[n]) for n in MODELOS])
        }

    def benchmark_rapido(self, prompt: str = "Calcula 17+25*2") -> dict:
        """Corre un benchmark rápido en todos los modelos disponibles."""
        resultados = {}
        for nombre in MODELOS:
            try:
                adaptador = self._get_adaptador(nombre)
                t0 = time.perf_counter()
                r = adaptador.enviar([{"rol": "usuario", "contenido": prompt}], [])
                elapsed = time.perf_counter() - t0
                resultados[nombre] = {
                    "tiempo_s": round(elapsed, 2),
                    "tokens": r.tokens_entrada + r.tokens_salida,
                    "respuesta": r.texto[:80] if r.texto else "(vacío)",
                    "ok": True,
                }
            except Exception as e:
                resultados[nombre] = {"ok": False, "error": str(e)[:100]}
        return resultados


def crear_router(
    default_model: str = "llama3.2:3b",
    preferir_velocidad: bool = False,
    base_url: str = "http://127.0.0.1:11434",
) -> ModelRouter:
    """Factory para crear router con configuración estándar."""
    return ModelRouter(default_model, preferir_velocidad, base_url)