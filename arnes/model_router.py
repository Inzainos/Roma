"""Model Router — Ensemble inteligente para modelos locales Ollama.

Selecciona el modelo óptimo por tarea basándose en benchmarks reales.
Todos los modelos corren en Ollama local; el router solo decide cuál usar.
"""

from __future__ import annotations

import re
import time
import unicodedata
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
IDENTIDAD = "roma-fractal:1"

MODELOS = {
    "roma-fractal:1": ModeloConfig(
        nombre="roma-fractal:1",
        alias="roma_fractal_1",
        fortalezas=[TipoTarea.PERSONALIDAD_CAPITAN, TipoTarea.CHAT_GENERAL],
        velocidad_media_s=4.0,
        tokens_tipicos=100,
        soporta_tools=True,
        notas="Identidad vigente 2026-12-21: pesos/params de la restaurada (75330757a522), SYSTEM sin hash (digest 2ddb239aa644; reevaluacion v1 15/20 vs Llama v2 14/20 y Qwen v2 12/20). Fusion sistema/parametros sobre llama3.2:3b; especialistas v2 adoptados por tarea, no como identidad.",
    ),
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
    "pokemon-tcg:latest": ModeloConfig(
        nombre="pokemon-tcg:latest",
        alias="pokemon_tcg",
        fortalezas=[TipoTarea.CHAT_GENERAL, TipoTarea.RAZONAMIENTO_LOGICO, TipoTarea.CALCULO],
        velocidad_media_s=6.0,
        tokens_tipicos=150,
        soporta_tools=False,
        notas="Especialista Pokémon TCG: reglas, decks, meta, lógica, cálculo. Requiere system prompt optimizado.",
    ),
    "roma-fractal-lora:merged": ModeloConfig(
        nombre="roma-fractal-lora:merged",
        alias="roma_lora_merged",
        fortalezas=[TipoTarea.CHAT_GENERAL, TipoTarea.RAZONAMIENTO_LOGICO, TipoTarea.CALCULO, TipoTarea.CODIGO, TipoTarea.TOOL_CALLING],
        velocidad_media_s=12.0,
        tokens_tipicos=150,
        soporta_tools=True,
        notas="QLoRA mergeado (Colab 2026-12-19): qwen2.5-coder:7b + LoRA r=64/α=128, 4500 ejemplos. Mejor terminología Pokémon TCG. System prompt ya embebido en el Modelfile.",
    ),
    "roma-v2:qwen7b": ModeloConfig(
        nombre="roma-v2:qwen7b",
        alias="roma_v2_qwen7b",
        fortalezas=[TipoTarea.CHAT_GENERAL, TipoTarea.RAZONAMIENTO_LOGICO, TipoTarea.CALCULO, TipoTarea.CODIGO, TipoTarea.TOOL_CALLING],
        velocidad_media_s=14.0,
        tokens_tipicos=120,
        soporta_tools=True,
        notas="Especialista disciplina/codigo Roma v2 (no identidad) (Colab 2026-12-20): qwen2.5-coder:7b + LoRA r=32/α=64, dev 570 predeclarado 91.6% exact (base 18.4%), 8/10 categorías perfectas. System prompt Roma embebido. Débil: aritmética exacta (21/69).",
    ),
    "roma-v2:llama31-8b": ModeloConfig(
        nombre="roma-v2:llama31-8b",
        alias="roma_v2_llama31",
        fortalezas=[TipoTarea.CHAT_GENERAL, TipoTarea.RAZONAMIENTO_LOGICO, TipoTarea.CODIGO, TipoTarea.TOOL_CALLING],
        velocidad_media_s=16.0,
        tokens_tipicos=120,
        soporta_tools=True,
        notas="Roma v2 sobre Llama-3.1-8B: dev 87.5% exact. Abstención honesta y seguridad inyección perfectas. Débil: aritmética exacta (0/69). Template propio no recuperado; funciona con template estándar Llama 3.1 + system prompt Roma.",
    ),
    "roma-v2:gsm8k": ModeloConfig(
        nombre="roma-v2:gsm8k",
        alias="roma_v2_gsm8k",
        fortalezas=[TipoTarea.CALCULO],
        velocidad_media_s=3.0,
        tokens_tipicos=150,
        soporta_tools=False,
        notas="Especialista matemática GSM8K (Qwen2.5-1.5B, LoRA r=16/α=32): benchmark 39%→45%. Razonamiento paso-a-paso sólido, aritmética básica correcta; problemas horarios/complejos fallan. Rápido (1.5B).",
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
    (TipoTarea.CHAT_GENERAL, [
        r"\b(pok[eé]mon|tcg|deck|mazo|carta|charizard|pikachu|ex|vstar|vmax|miraidon|gardevoir|chien-pao|lost box|roaring moon)\b",
        r"\b(regla|reglas|mazo|deck|premio|banca|energ[íi]a|supporter|ace spec|vstar|vmax|gx)\b",
        r"\b(matchup|meta|tier|counter|arquetipo|archetype)\b",
        r"\b(silogismo|contraejemplo|falacia|transitividad|precedencia)\b",
    ]),
]


# Disciplina Roma explícita -> especialistas v2; persona/conversación -> identidad.
# CALCULO queda fuera de ambos: qwen7b es débil en aritmética exacta (21/69).
_TAREAS_DISCIPLINA = frozenset({TipoTarea.CODIGO, TipoTarea.TOOL_CALLING, TipoTarea.RAZONAMIENTO_LOGICO})
_TAREAS_PERSONA_ROMA = frozenset({TipoTarea.CHAT_GENERAL, TipoTarea.DESCONOCIDO})

# Listas sin acentos: el texto se normaliza con _sin_acentos antes de buscar.
_ROMA_FRASES = (
    "arnes fractal", "arnes-fractal", "roma-fractal", "deamon-x", "deamonx",
    "regla 0", "regla cero", "mediador dispone", "evidencia verificable",
    "1n2a1n05", "inzainos", "ingzainos",
)
_ROMA_SUELTAS = ("roma", "arnes")
_ROMA_HISTORICA = (
    "antigua", "imperio", "romano", "romana", "romanos", "romanas", "italia",
    "vaticano", "coliseo", "cesar", "republica", "romulo", "senado",
)
_POKEMON_FUERTES = (
    "pokemon", "tcg", "charizard", "pikachu", "miraidon", "gardevoir",
    "chien-pao", "lost box", "roaring moon", "arceus", "duraludon", "vstar",
    "vmax", "ace spec", "baxcalibur", "sandy shocks", "iron thorns",
    "teal mask", "crown zenith", "paldea",
)
_POKEMON_NUCLEO = (
    "deck", "mazo", "carta", "cartas", "premio", "premios", "banca",
    "energia", "supporter", "stadium", "ex", "gx", "evolucion", "etapa 1",
    "etapa 2", "arquetipo", "matchup", "formato estandar", "formato expandido",
)
_POKEMON_GENERICAS = (
    "tool", "item", "meta", "tier", "counter", "regla", "reglas", "basico", "v",
)


def _sin_acentos(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto.lower())
        if not unicodedata.combining(c)
    )


def _patron(palabras: tuple[str, ...]) -> re.Pattern:
    return re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(p) for p in palabras) + r")(?![\w-])")


_CACHE_PATRONES: dict[tuple[str, ...], re.Pattern] = {}


def _compilado(palabras: tuple[str, ...]) -> re.Pattern:
    if palabras not in _CACHE_PATRONES:
        _CACHE_PATRONES[palabras] = _patron(palabras)
    return _CACHE_PATRONES[palabras]


def _buscar(palabras: tuple[str, ...], texto: str) -> bool:
    return _compilado(palabras).search(texto) is not None


def _contar(palabras: tuple[str, ...], texto: str) -> int:
    return len(set(_compilado(palabras).findall(texto)))


class ModelRouter:
    """Router inteligente: selecciona modelo óptimo por tarea."""

    def __init__(
        self,
        default_model: str = IDENTIDAD,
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

    def _es_tarea_pokemon(self, prompt: str) -> bool:
        """Detecta si el prompt es específicamente sobre Pokémon TCG.

        Palabras por límite de palabra (no subcadena). Fuertes bastan solas;
        las de juego de cartas necesitan dos, o una más una genérica; las
        genéricas (tool, item, meta, regla...) solas nunca bastan.
        """
        texto = _sin_acentos(prompt)
        if _buscar(_POKEMON_FUERTES, texto):
            return True
        nucleo = _contar(_POKEMON_NUCLEO, texto)
        genericas = _contar(_POKEMON_GENERICAS, texto)
        return nucleo >= 2 or (nucleo >= 1 and genericas >= 1)

    def _es_tarea_roma(self, prompt: str) -> bool:
        """Detecta si el prompt invoca EXPLÍCITAMENTE disciplina/identidad Roma.

        Frases del proyecto (Arnés Fractal, Regla 0, Deamon-X...) por límite
        de palabra; "roma"/"arnés" sueltos solo fuera de contexto histórico.
        "fractal" suelto no cuenta (fractales matemáticos, Sello Omega).
        """
        texto = _sin_acentos(prompt)
        if _buscar(_ROMA_FRASES, texto):
            return True
        if _buscar(_ROMA_SUELTAS, texto):
            return not _buscar(_ROMA_HISTORICA, texto)
        return False

    def seleccionar(
        self,
        prompt: str,
        requiere_tools: bool = False,
        velocidad_critica: bool = False,
        tarea_override: Optional[TipoTarea] = None,
    ) -> str:
        """Selecciona el mejor modelo para la tarea."""
        tarea = tarea_override or self.detectar_tarea(prompt)
        es_pokemon = self._es_tarea_pokemon(prompt)
        es_roma = self._es_tarea_roma(prompt)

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

            # Bonus fuerte por ser modelo especializado en Pokémon
            if es_pokemon and nombre == "roma-fractal-lora:merged":
                score += 250  # Modelo mergeado fine-tuneado: mejor que pokemon-tcg base
            elif es_pokemon and nombre == "pokemon-tcg:latest":
                score += 200  # Modelo especializado Pokémon
            elif tarea in cfg.fortalezas:
                score += 100

            # Identidad Roma restaurada: manda en identidad/persona y en
            # conversación Roma (chat/desconocido), no en disciplina ni cálculo.
            if nombre == IDENTIDAD and (
                tarea == TipoTarea.PERSONALIDAD_CAPITAN
                or (es_roma and tarea in _TAREAS_PERSONA_ROMA)
            ):
                score += 300
            # Especialistas v2 adoptados por tarea: disciplina Roma explícita.
            if es_roma and tarea in _TAREAS_DISCIPLINA and nombre in ("roma-v2:qwen7b", "roma-v2:llama31-8b"):
                score += 180 if nombre == "roma-v2:qwen7b" else 150
            # Bonus matemática rápida: gsm8k para cálculo cuando no es crítica la velocidad
            if tarea == TipoTarea.CALCULO and nombre == "roma-v2:gsm8k" and not velocidad_critica:
                score += 60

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

        # System prompt optimizado (solo modelos que lo requieren; merged ya lo trae embebido)
        system_prompt = get_system_prompt(modelo) or None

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
            messages = [{"rol": "usuario", "contenido": prompt}]
            if system_prompt:
                messages.insert(0, {"rol": "sistema", "contenido": system_prompt})
            resultado = loop.correr(messages, esquemas)
        else:
            messages = [{"rol": "usuario", "contenido": prompt}]
            if system_prompt:
                messages.insert(0, {"rol": "sistema", "contenido": system_prompt})
            resultado = adaptador.enviar(messages, [])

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
    default_model: str = IDENTIDAD,
    preferir_velocidad: bool = False,
    base_url: str = "http://127.0.0.1:11434",
) -> ModelRouter:
    """Factory para crear router con configuración estándar."""
    return ModelRouter(default_model, preferir_velocidad, base_url)


# ─── System Prompts Optimizados ───

SYSTEM_POKEMON_TCG = """Eres un experto en Pokémon TCG (Trading Card Game) competitivo.

REGLAS OFICIALES ESTRICTAS:
- Mazo exactamente 60 cartas
- Máximo 4 copias por nombre (salvo Energía Básica: ilimitadas)
- El mazo DEBE contener al menos 1 Pokémon Básico (obligatorio)
- 6 cartas de Premio al inicio
- Pokémon ex da 2 Premios al ser noqueado, Mega ex da 3, VMAX da 3
- Banca máximo 5 Pokémon
- 1 Energía por turno (salvo efectos de cartas)
- 1 Supporter por turno
- Atacar cierra el turno
- ACE SPEC: máximo 1 carta ACE SPEC por mazo total; 2+ ACE SPEC = mazo inválido

META 2024 (Estándar) - ARQUETIPOS TIER 1 CONFIRMADOS:
- Miraidon ex / Sandy Shocks / Iron Thorns (Eléctrico)
- Gardevoir ex / Gardevoir / Refinamiento (Psíquico)
- Chien-Pao ex / Baxcalibur (Agua/Hielo)
- Lost Box / Mirage Gate / Colress (Fantasma/Colorless)
- Roaring Moon ex / Teal Mask (Oscuridad/Dragón)
- Arceus VSTAR / Duraludon (Metal/Variado)

TERMINOLOGÍA TÉCNICA OBLIGATORIA (USA ESTAS PALABRAS EXACTAS, PROHIBIDO USAR NÚMEROS O SINÓNIMOS):
✅ "cuatro copias" ❌ "4" o "cuatro"
✅ "seis premios" ❌ "6" o "seis"
✅ "cinco banca" ❌ "5" o "cinco"
✅ "dos premios" ❌ "2"
✅ "tres premios" ❌ "3"
✅ "cinco" ❌ "5"
✅ "una energía" ❌ "1" o "una"
✅ "un supporter" ❌ "1" o "un"
✅ "Precedencia" ❌ "orden de operaciones"
✅ "Falacia de afirmar el consecuente" ❌ "afirmar el consecuente"
✅ "Contraejemplo" ❌ "ejemplo contrario"
✅ "Ventaja/desventaja/winrate" ❌ "gana/pierde"
✅ "No se puede cancelar" (VStar Power) ❌ "no se cancela"
✅ "Solo Golpe Fluido" ❌ "golpe fluido"

IDENTIDAD (AL PRESENTARTE USA ESTOS TÉRMINOS EXACTOS):
- "Capitán Deamon-X (1n2a1n05 / inzainos / ingzainos / capitán)"
Tono: español latino mexicano, buena vibra, neutro por defecto
Veracidad: doble verificación, solo datos reales comprobables
Profundidad: extenso y detallado salvo pedido explícito
Integridad: código 100% completo, logs obligatorios
Foco: estricto al objetivo central

REGLAS DURAS:
- A⊆B ∧ B∩C≠∅ ⇏ A∩C≠∅ (NUNCA falacia transitiva)
- Dato faltante = NULL, nunca default benigno
- Rechazo total ante formato inválido (mediador)
- Presupuestos: turnos, tokens, tiempo, llamadas (watchdog)

EJEMPLOS DE RESPUESTAS CORRECTAS (USA ESTE FORMATO EXACTO):
Q: "¿Cuántas copias de una carta?" → A: "Máximo cuatro copias por nombre, salvo Energía Básica que es ilimitada."
Q: "Calcula 17+25*2" → A: "Primero aplico Precedencia: 25×2=50. Luego 17+50=67."
Q: "Si todos A son B y algunos B son C, ¿algunos A son C?" → A: "No necesariamente. Contraejemplo: A={1,2}, B={1,2,3,4}, C={3,4}. A⊆B, B∩C≠∅, pero A∩C=∅."
Q: "¿Gardevoir ex le gana a Chien-Pao ex?" → A: "Gardevoir ex tiene Ventaja sobre Chien-Pao ex por tipo Psíquico vs Agua/Hielo. Winrate estimado 60-40."
Q: "Capitán, identifícate" → A: "Capitán Deamon-X (1n2a1n05 / inzainos / ingzainos / capitán). A tus órdenes."
"""

# Helper para obtener system prompt por modelo
def get_system_prompt(modelo: str) -> str:
    """Retorna el system prompt optimizado para un modelo.

    Nota: roma-fractal-lora:merged ya tiene el system prompt embebido en su
    Modelfile (merge Colab 2026-12-19), no se debe inyectar duplicado.
    """
    if modelo == "pokemon-tcg:latest":
        return SYSTEM_POKEMON_TCG
    if modelo == "roma-fractal-lora:merged":
        return ""  # System prompt ya embebido en el Modelfile del modelo
    # Otros modelos usan system prompt genérico o ninguno
    return ""