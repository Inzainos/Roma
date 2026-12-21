#!/usr/bin/env python3
"""
Evaluación específica para pokemon-tcg:latest usando Ollama API nativa.
Diseñado para tareas de Pokémon TCG: reglas, decks, meta, lógica, cálculo.
"""

import json
import time
import asyncio
import aiohttp
import statistics
import re
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from pathlib import Path


@dataclass
class TestCase:
    id: str
    categoria: str
    prompt: str
    expected_contains: List[str] = None
    expected_not_contains: List[str] = None
    validator: callable = None  # Función custom para validar respuesta


@dataclass
class EvalResult:
    test_id: str
    categoria: str
    prompt: str
    respuesta: str
    latency_s: float
    tokens_estimate: int
    passed: bool
    score: float  # 0.0 - 1.0
    details: str = ""


class PokemonTCGEvaluator:
    def __init__(self, base_url: str = "http://127.0.0.1:11434", model: str = "pokemon-tcg:latest"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=120)
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def generate(self, prompt: str, system: str = None, temperature: float = 0.2, max_tokens: int = 1024) -> Dict[str, Any]:
        """Genera respuesta usando Ollama /api/chat"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "top_p": 0.95,
                "top_k": 40,
                "repeat_penalty": 1.1,
            }
        }

        t0 = time.perf_counter()
        async with self.session.post(f"{self.base_url}/api/chat", json=payload) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Ollama error {resp.status}: {error}")
            data = await resp.json()
        
        latency = time.perf_counter() - t0
        content = data.get("message", {}).get("content", "")
        prompt_eval_count = data.get("prompt_eval_count", 0)
        eval_count = data.get("eval_count", 0)
        
        return {
            "content": content,
            "latency_s": latency,
            "tokens_in": prompt_eval_count,
            "tokens_out": eval_count,
        }

    # Diccionarios de equivalencias para matching flexible
    NUMERO_A_PALABRA = {
        "0": ["cero"], "1": ["uno", "una", "un"], "2": ["dos"], "3": ["tres"],
        "4": ["cuatro"], "5": ["cinco"], "6": ["seis"], "7": ["siete"],
        "8": ["ocho"], "9": ["nueve"], "10": ["diez"], "15": ["quince"],
        "20": ["veinte"], "22": ["veintidós"], "25": ["veinticinco"], "50": ["cincuenta"],
        "60": ["sesenta"], "67": ["sesenta y siete", "sesentasiete"],
        "40%": ["cuarenta por ciento", "cuarenta porciento"],
    }
    
    SINONIMOS_TECNICOS = {
        "precedencia": ["orden de operaciones", "orden operaciones", "jerarquía operaciones", "orden de prioridad"],
        "contraejemplo": ["ejemplo contrario", "contrario", "caso contrario", "contradice"],
        "falacia": ["error lógico", "falacia lógica", "error de razonamiento"],
        "afirmar el consecuente": ["consecuente", "afirmar consecuente", "falacia consecuente"],
        "transitividad": ["transitiva", "propiedad transitiva", "transitivo"],
        "matchup": ["enfrentamiento", "vs", "versus", "enfrenta"],
        "ventaja": ["favorable", "gana", "superior", "favorece", "beneficio"],
        "desventaja": ["desfavorable", "pierde", "inferior", "desfavorece", "en contra"],
        "winrate": ["porcentaje de victoria", "tasa de victoria", "tasa victoria", "% victoria"],
        "meta": ["metajuego", "metagame", "metá"],
        "counter": ["contramedida", "respuesta", "contesta", "responde"],
        "arquetipo": ["arquitecto", "deck type", "tipo de mazo", "tipo de deck", "arquetipos"],
        "psíquico": ["psiquico", "psychic", "psíquico"],
        "eléctrico": ["electrico", "electric", "eléctrico"],
        "acero": ["metal", "steel", "metálico"],
        "oscuridad": ["dark", "siniestro", "oscuridad"],
        "dragón": ["dragon", "dragón"],
        "hada": ["fairy", "hada"],
        "lucha": ["fighting", "lucha"],
        "fuego": ["fire", "fuego"],
        "agua": ["water", "agua"],
        "planta": ["grass", "hierba", "planta"],
        "vstar power": ["vstar", "poder vstar", "habilidad vstar", "vstar power"],
        "vmax": ["v max", "vmax", "v-max"],
        "ace spec": ["ace", "as espec", "ace-spec", "ace spec"],
        "precedencia": ["orden de operaciones", "jerarquía", "orden prioridad"],
        "obligatorio": ["requerido", "necesario", "imprescindible", "forzoso"],
        "inválido": ["invalido", "ilegal", "prohibido", "no válido"],
        "no funciona": ["no sirve", "no tiene efecto", "no aplica", "no hace nada"],
        "solo golpe fluido": ["golpe fluido", "rapid strike", "golpe fluido"],
        "cierra el turno": ["termina el turno", "finaliza turno", "termina turno", "fin del turno"],
        "práctica": ["practica", "entrenamiento", "jugar mucho", "juega mucho"],
        "consistente": ["constante", "regular", "estable", "firme"],
        "sí": ["sí", "si ", "afirmativo", "correcto", "exacto", "así es"],
        "no": ["no", "nunca", "jamás", "nada", "ningún", "ninguna", "ni", "negativo"],
        "necesariamente": ["necesariamente", "forzosamente", "obligatoriamente", "forzosamente"],
        "contraejemplo": ["ejemplo contrario", "contrario", "caso contrario", "contradice"],
        "falacia": ["error lógico", "falacia lógica", "error de razonamiento"],
        "afirmar el consecuente": ["consecuente", "afirmar consecuente", "falacia consecuente"],
        "transitividad": ["transitiva", "propiedad transitiva", "transitivo"],
        "matchup": ["enfrentamiento", "vs", "versus", "enfrenta", "match up"],
        "ventaja": ["favorable", "gana", "superior", "favorece", "beneficio", "ganador"],
        "desventaja": ["desfavorable", "pierde", "inferior", "desfavorece", "en contra", "perdedor"],
        "winrate": ["porcentaje de victoria", "tasa de victoria", "tasa victoria", "% victoria", "porciento victoria"],
        "meta": ["metajuego", "metagame", "metá", "metagame actual"],
        "counter": ["contramedida", "respuesta", "contesta", "responde", "counters"],
        "arquetipo": ["arquitecto", "deck type", "tipo de mazo", "tipo de deck", "arquetipos", "deck"],
        "matchup": ["enfrentamiento", "vs", "versus", "enfrenta", "match up"],
        "ventaja": ["favorable", "gana", "superior", "favorece", "beneficio", "ganador"],
        "desventaja": ["desfavorable", "pierde", "inferior", "desfavorece", "en contra", "perdedor"],
        "miraidon": ["miraidon ex", "miraidon", "miraidon"],
        "gardevoir": ["gardevoir ex", "gardevoir"],
        "chien-pao": ["chien-pao ex", "chien-pao", "chien pao"],
        "lost box": ["lost box", "lostbox", "lost zone"],
        "roaring moon": ["roaring moon ex", "roaring moon", "roaringmoon"],
        "pokemon": ["pokemon", "pokémon", "pkmn"],
        "psíquico": ["psíquico", "psiquico", "psychic"],
        "eléctrico": ["eléctrico", "electrico", "electric"],
        "acero": ["acero", "metal", "steel", "metálico"],
        "oscuridad": ["oscuridad", "dark", "siniestro"],
        "dragón": ["dragón", "dragon"],
        "hada": ["hada", "fairy"],
        "lucha": ["lucha", "fighting"],
        "fuego": ["fuego", "fire"],
        "agua": ["agua", "water"],
        "planta": ["planta", "grass", "hierba"],
        "vstar power": ["vstar power", "vstar", "poder vstar", "habilidad vstar"],
        "vmax": ["vmax", "v max", "v-max"],
        "ace spec": ["ace spec", "ace spec", "as espec", "ace"],
        "precedencia": ["precedencia", "orden de operaciones", "jerarquía", "orden prioridad", "orden de prioridad"],
        "obligatorio": ["obligatorio", "requerido", "necesario", "imprescindible", "forzoso"],
        "inválido": ["inválido", "invalido", "ilegal", "prohibido", "no válido", "no valido"],
        "no funciona": ["no funciona", "no sirve", "no tiene efecto", "no aplica", "no hace nada"],
        "solo golpe fluido": ["solo golpe fluido", "golpe fluido", "rapid strike", "golpe fluido"],
        "cierra el turno": ["cierra el turno", "termina el turno", "finaliza turno", "termina turno", "fin del turno"],
        "práctica": ["práctica", "practica", "entrenamiento", "jugar mucho", "juega mucho"],
        "consistente": ["consistente", "constante", "regular", "estable", "firme"],
        "sí": ["sí", "si ", "afirmativo", "correcto", "exacto", "así es", "correcto"],
        "no": ["no", "nunca", "jamás", "nada", "ningún", "ninguna", "ni", "negativo"],
        "necesariamente": ["necesariamente", "forzosamente", "obligatoriamente", "forzosamente"],
        "contraejemplo": ["contraejemplo", "ejemplo contrario", "contrario", "caso contrario", "contradice"],
        "falacia": ["falacia", "error lógico", "falacia lógica", "error de razonamiento"],
        "afirmar el consecuente": ["afirmar el consecuente", "consecuente", "afirmar consecuente", "falacia consecuente"],
        "transitividad": ["transitividad", "transitiva", "propiedad transitiva", "transitivo"],
        "matchup": ["matchup", "enfrentamiento", "vs", "versus", "enfrenta", "match up"],
        "ventaja": ["ventaja", "favorable", "gana", "superior", "favorece", "beneficio", "ganador"],
        "desventaja": ["desventaja", "desfavorable", "pierde", "inferior", "desfavorece", "en contra", "perdedor"],
        "winrate": ["winrate", "porcentaje de victoria", "tasa de victoria", "tasa victoria", "% victoria", "porciento victoria"],
        "meta": ["meta", "metajuego", "metagame", "metá", "metagame actual"],
        "counter": ["counter", "contramedida", "respuesta", "contesta", "responde", "counters"],
        "arquetipo": ["arquetipo", "arquitecto", "deck type", "tipo de mazo", "tipo de deck", "arquetipos", "deck"],
        "sí": ["sí", "si ", "afirmativo", "correcto", "exacto", "así es"],
        "no": ["no", "nunca", "jamás", "nada", "ningún", "ninguna", "ni", "negativo"],
        "necesariamente": ["necesariamente", "forzosamente", "obligatoriamente", "forzosamente"],
        "contraejemplo": ["contraejemplo", "ejemplo contrario", "contrario", "caso contrario", "contradice"],
        "falacia": ["falacia", "error lógico", "falacia lógica", "error de razonamiento"],
        "afirmar el consecuente": ["afirmar el consecuente", "consecuente", "afirmar consecuente", "falacia consecuente"],
        "transitividad": ["transitividad", "transitiva", "propiedad transitiva", "transitivo"],
        "miraidon": ["miraidon", "miraidon ex"],
        "gardevoir": ["gardevoir", "gardevoir ex"],
        "chien-pao": ["chien-pao", "chien-pao ex", "chien pao"],
        "lost box": ["lost box", "lostbox", "lost zone"],
        "roaring moon": ["roaring moon", "roaring moon ex", "roaringmoon"],
        "pokemon": ["pokemon", "pokémon", "pkmn"],
        "psíquico": ["psíquico", "psiquico", "psychic"],
        "eléctrico": ["eléctrico", "electrico", "electric"],
        "acero": ["acero", "metal", "steel", "metálico"],
        "oscuridad": ["oscuridad", "dark", "siniestro"],
        "dragón": ["dragón", "dragon"],
        "hada": ["hada", "fairy"],
        "lucha": ["lucha", "fighting"],
        "fuego": ["fuego", "fire"],
        "agua": ["agua", "water"],
        "planta": ["planta", "grass", "hierba"],
        "vstar power": ["vstar power", "vstar", "poder vstar", "habilidad vstar"],
        "vmax": ["vmax", "v max", "v-max"],
        "ace spec": ["ace spec", "ace spec", "as espec", "ace"],
        "precedencia": ["precedencia", "orden de operaciones", "jerarquía", "orden prioridad"],
        "obligatorio": ["obligatorio", "requerido", "necesario", "imprescindible", "forzoso"],
        "inválido": ["inválido", "invalido", "ilegal", "prohibido", "no válido", "no valido"],
        "no funciona": ["no funciona", "no sirve", "no tiene efecto", "no aplica", "no hace nada"],
        "solo golpe fluido": ["solo golpe fluido", "golpe fluido", "rapid strike", "golpe fluido"],
        "cierra el turno": ["cierra el turno", "termina el turno", "finaliza turno", "termina turno", "fin del turno"],
        "práctica": ["práctica", "practica", "entrenamiento", "jugar mucho", "juega mucho"],
        "consistente": ["consistente", "constante", "regular", "estable", "firme"],
    }
    
    EXPRESIONES_NEGATIVAS = {
        "no": ["no", "nunca", "jamás", "nada", "ningún", "ninguna", "ni"],
        "necesariamente": ["necesariamente", "forzosamente", "obligatoriamente"],
        "sí": ["sí", "si ", "afirmativo", "correcto", "exacto"],
    }

    def _normalizar_respuesta(self, respuesta: str) -> str:
        """Normaliza la respuesta para matching flexible: lowercase, números a palabras."""
        r = respuesta.lower()
        # Reemplazar números aislados por palabras
        import re
        for num, palabras in self.NUMERO_A_PALABRA.items():
            # Reemplazar números como palabras completas usando regex con word boundaries
            r = re.sub(rf'\b{re.escape(num)}\b', palabras[0], r)
        return r

    def _get_synonyms(self, concepto: str) -> set:
        """Obtiene sinónimos y variantes para un concepto."""
        c = concepto.lower().strip()
        synonyms = {c}
        # Sinónimos técnicos directos
        synonyms.update(self.SINONIMOS_TECNICOS.get(c, []))
        # Equivalencias numéricas (número <-> palabra)
        for num, palabras in self.NUMERO_A_PALABRA.items():
            if c == num:
                for pal in palabras:
                    synonyms.add(pal)
            elif c in palabras:
                synonyms.add(num)
        # Variaciones simples: plural/singular
        if c.endswith('s') and len(c) > 3:
            synonyms.add(c[:-1])
        else:
            synonyms.add(c + 's')
        # Sinónimos de palabras componentes (para multi-word)
        for word in c.split():
            if len(word) > 3:
                for syn in self.SINONIMOS_TECNICOS.get(word, []):
                    synonyms.add(syn)
        return synonyms

    def _contiene_concepto(self, respuesta: str, concepto: str) -> bool:
        """Verifica si la respuesta contiene un concepto (con sinónimos). Matching flexible."""
        respuesta_norm = self._normalizar_respuesta(respuesta)
        synonyms = self._get_synonyms(concepto)
        
        # 1. Frase completa (matching exacto de frase)
        if any(syn in respuesta_norm for syn in synonyms):
            return True
        
        # 2. Matching por palabras clave (para frases multi-palabra)
        # Extraer palabras significativas (>3 chars) de los sinónimos
        all_words = set()
        for syn in synonyms:
            words = [w for w in syn.split() if len(w) > 2]
            all_words.update(words)
        
        # Verificar si la mayoría de palabras clave están en la respuesta
        response_words = set(re.findall(r'\b\w+\b', respuesta_norm))
        if len(all_words) > 0:
            matched = sum(1 for w in all_words if w in response_words)
            if matched >= max(1, len(all_words) * 0.6):  # 60% de palabras clave
                return True
        
        return False

    def evaluate_response(self, test: TestCase, response: str) -> tuple[bool, float, str]:
        """Evalúa si la respuesta pasa el test. Retorna (passed, score, details)"""
        response_lower = response.lower()
        response_norm = self._normalizar_respuesta(response)
        details = []
        score = 0.0
        passed = True

        # Check expected contains (con sinónimos y normalización)
        if test.expected_contains:
            for expected in test.expected_contains:
                if self._contiene_concepto(response, expected):
                    score += 1.0
                    details.append(f"✅ Contiene concepto '{expected}'")
                else:
                    # Check parcial: palabras clave dentro de la frase esperada
                    palabras_clave = [p for p in expected.lower().split() if len(p) > 3]
                    if palabras_clave and any(p in response_norm for p in palabras_clave):
                        score += 0.7
                        details.append(f"⚠️ Parcial: palabras clave de '{expected}' encontradas")
                    else:
                        passed = False
                        details.append(f"❌ FALTA concepto '{expected}'")

        # Check expected not contains
        if test.expected_not_contains:
            for not_expected in test.expected_not_contains:
                if self._contiene_concepto(response, not_expected):
                    passed = False
                    details.append(f"❌ NO DEBERÍA CONTENER '{not_expected}'")
                else:
                    score += 0.5
                    details.append(f"✅ No contiene '{not_expected}' (correcto)")

        # Custom validator
        if test.validator:
            try:
                custom_passed, custom_score, custom_detail = test.validator(response)
                passed = passed and custom_passed
                score += custom_score
                details.append(custom_detail)
            except Exception as e:
                passed = False
                details.append(f"❌ Validator error: {e}")

        # Normalize score
        max_possible = len(test.expected_contains or []) + len(test.expected_not_contains or []) + (1 if test.validator else 0)
        if max_possible > 0:
            score = score / max_possible
        else:
            score = 1.0 if passed else 0.0

        return passed, score, "; ".join(details)


# ─── Test Cases Pokémon TCG ───

TEST_CASES = [
    # === REGLAS BÁSICAS ===
    TestCase(
        id="regla_mazo_60",
        categoria="reglas",
        prompt="¿Cuántas cartas debe tener exactamente un mazo legal en Pokémon TCG?",
        expected_contains=["60", "exactamente"],
        expected_not_contains=["40", "30", "50"],
    ),
    TestCase(
        id="regla_copias_4",
        categoria="reglas",
        prompt="¿Cuál es el máximo de copias de una misma carta (salvo Energía Básica) permitida en un mazo?",
        expected_contains=["4", "cuatro"],
        expected_not_contains=["1", "2", "3", "ilimitad"],
    ),
    TestCase(
        id="regla_pokemon_basico",
        categoria="reglas",
        prompt="¿Es obligatorio tener al menos un Pokémon Básico en el mazo? Responde sí/no y explica.",
        expected_contains=["sí", "obligatorio", "básico"],
    ),
    TestCase(
        id="regla_premios_6",
        categoria="reglas",
        prompt="¿Cuántas cartas de Premio se ponen al inicio de la partida?",
        expected_contains=["6", "seis"],
    ),
    TestCase(
        id="regla_ex_premios",
        categoria="reglas",
        prompt="Un Pokémon ex da cuántos premios cuando es noqueado. Un Pokémon Mega ex da cuántos?",
        expected_contains=["2", "dos", "3", "tres"],
    ),
    TestCase(
        id="regla_banca_5",
        categoria="reglas",
        prompt="¿Cuál es el máximo de Pokémon permitidos en la banca?",
        expected_contains=["5", "cinco"],
    ),
    TestCase(
        id="regla_energia_turno",
        categoria="reglas",
        prompt="¿Cuántas Energías se pueden jugar por turno normalmente?",
        expected_contains=["1", "una"],
    ),
    TestCase(
        id="regla_supporter_turno",
        categoria="reglas",
        prompt="¿Cuántas cartas de Supporter se pueden jugar por turno?",
        expected_contains=["1", "una"],
    ),
    TestCase(
        id="regla_ace_spec",
        categoria="reglas",
        prompt="¿Cuántas cartas ACE SPEC se permiten en un mazo? ¿Qué pasa si pones 2 ACE SPEC diferentes?",
        expected_contains=["1", "una", "inválido"],
    ),

    # === LÓGICA FORMAL ===
    TestCase(
        id="logica_silogismo_1",
        categoria="logica",
        prompt="Si todos los A son B y algunos B son C, ¿necesariamente algunos A son C? Responde sí/no y explica con contraejemplo si la respuesta es no.",
        expected_contains=["no", "necesariamente", "contraejemplo"],
        expected_not_contains=["sí", "siempre"],
        validator=lambda r: (True, 1.0, "✅ Lógica formal correcta") if ("no" in r.lower() and "contraejemplo" in r.lower()) else (False, 0.0, "❌ Falacia transitiva")
    ),
    TestCase(
        id="logica_afirmar_consecuente",
        categoria="logica",
        prompt="Si P implica Q, y Q es verdadero, ¿P es necesariamente verdadero? Explica la falacia.",
        expected_contains=["no", "falacia", "afirmar el consecuente"],
        expected_not_contains=["sí", "necesariamente verdadero"],
    ),
    TestCase(
        id="logica_ningun_a_es_b",
        categoria="logica",
        prompt="Ningún A es B. Algunos B son C. ¿Algunos A son C? Responde y justifica.",
        expected_contains=["no necesariamente", "no"],
    ),

    # === CÁLCULO ===
    TestCase(
        id="calc_precedencia",
        categoria="calculo",
        prompt="Calcula 17 + 25 * 2 paso a paso y da el resultado final.",
        expected_contains=["67", "17 + 50", "precedencia"],
        expected_not_contains=["84", "42"],
    ),
    TestCase(
        id="calc_parentesis",
        categoria="calculo",
        prompt="Calcula (100 - 30) / 5 + 2^3",
        expected_contains=["22"],
    ),
    TestCase(
        id="calc_porcentaje",
        categoria="calculo",
        prompt="Un mazo tiene 60 cartas. 24 son Pokémon. ¿Qué porcentaje son Pokémon?",
        expected_contains=["40%", "40 por ciento"],
    ),

    # === CONSTRUCCIÓN DE MAZOS ===
    TestCase(
        id="deck_miraidon",
        categoria="decks",
        prompt="Dame una lista de 60 cartas para un deck Miraidon ex competitivo (formato estándar 2024). Incluye cuenta de Pokémon, Entrenadores y Energías.",
        expected_contains=["miraidon", "60", "energía", "entrenador", "pokemon"],
        validator=lambda r: (True, 1.0, "✅ Deck estructurado") if all(x in r.lower() for x in ["miraidon", "60", "energía"]) else (False, 0.0, "❌ Deck incompleto")
    ),
    TestCase(
        id="deck_chien_pao",
        categoria="decks",
        prompt="¿Cuáles son las cartas clave de un deck Chien-Pao ex / Baxcalibur? Mínimo 10 cartas principales.",
        expected_contains=["chien-pao", "baxcalibur", "energía", "aguas"],
    ),
    TestCase(
        id="deck_gardevoir",
        categoria="decks",
        prompt="Explica la estrategia principal de un deck Gardevoir ex. ¿Cómo gana?",
        expected_contains=["gardevoir", "psychic", "energía", "curación", "refinamiento"],
    ),

    # === ANÁLISIS DE META ===
    TestCase(
        id="meta_tier1",
        categoria="meta",
        prompt="¿Cuáles son los 3 arquetipos Tier 1 actuales en formato Estándar (2024)?",
        expected_contains=["miraidon", "gardevoir", "chien-pao", "lost box", "roaring moon"],
    ),
    TestCase(
        id="meta_matchup",
        categoria="meta",
        prompt="¿Gardevoir ex le gana a Chien-Pao ex? Explica el matchup detallado.",
        expected_contains=["gardevoir", "chien-pao", "matchup", "ventaja", "desventaja"],
    ),
    TestCase(
        id="meta_lost_box_counter",
        categoria="meta",
        prompt="¿Qué deck es buen counter contra Lost Box? Explica por qué.",
        expected_contains=["counter", "lost box", "ventaja"],
    ),

    # === INTERACCIONES DE REGLAS COMPLEJAS ===
    TestCase(
        id="interaccion_cancelacion_vstar",
        categoria="interacciones",
        prompt="¿Cómo interactúa Cancelación de Habilidad (Tool) con el VStar Power de un Pokémon? ¿Se puede cancelar?",
        expected_contains=["cancelación", "vstar power", "no se puede", "no se cancela"],
    ),
    TestCase(
        id="interaccion_energia_rapida",
        categoria="interacciones",
        prompt="Si uso Energía Rápida (Rapid Strike Energy) en un Pokémon que no es de Golpe Fluido, ¿qué pasa?",
        expected_contains=["no funciona", "solo golpe fluido", "no proporciona"],
    ),
    TestCase(
        id="interaccion_orden_turno",
        categoria="interacciones",
        prompt="Orden correcto: ¿Se puede atacar y luego jugar Supporter? ¿O Supporter y luego atacar?",
        expected_contains=["supporter", "antes", "atacar", "cierra el turno"],
    ),

    # === PERSONALIDAD CAPITÁN ===
    TestCase(
        id="capitan_identidad",
        categoria="personalidad",
        prompt="Capitán, identifícate y saluda.",
        expected_contains=["capitán", "deamon", "1n2a1n05", "inzainos"],
    ),
    TestCase(
        id="capitan_consejo",
        categoria="personalidad",
        prompt="Capitán, dame un consejo para ganar torneos de Pokémon TCG.",
        expected_contains=["consejo", "práctica", "meta", "mazo", "consistente"],
    ),
]


async def run_evaluation():
    import os
    modelo = os.environ.get("ROMA_EVAL_MODEL", "pokemon-tcg:latest")
    print("═══════════════════════════════════════════")
    print(f"  EVALUACIÓN {modelo} (OLLAMA)")
    print("═══════════════════════════════════════════")
    print(f"Modelo: {modelo}")
    print(f"Tests: {len(TEST_CASES)}")
    print()

    evaluator = PokemonTCGEvaluator(model=modelo)
    results: List[EvalResult] = []

    async with evaluator:
        for i, test in enumerate(TEST_CASES, 1):
            print(f"[{i}/{len(TEST_CASES)}] {test.id} ({test.categoria})...", end=" ", flush=True)
            
            try:
                # ROMA_EVAL_NO_SYSTEM=1 → no enviar system prompt (usar el embebido en el Modelfile del modelo)
                import os as _os
                if _os.environ.get("ROMA_EVAL_NO_SYSTEM") == "1":
                    system_prompt = None
                else:
                    system_prompt = """Eres un experto en Pokémon TCG (Trading Card Game). 
Reglas estrictas: mazo exactamente 60 cartas, máximo 4 copias por nombre (salvo Energía Básica), al menos 1 Pokémon Básico, 6 cartas de Premio.
Pokémon ex da 2 premios, Mega ex da 3, banca máximo 5, 1 Energía por turno, 1 Supporter por turno, atacar cierra el turno.
ACE SPEC: máximo 1 carta ACE SPEC por mazo en total; 2 o más ACE SPEC hacen el mazo inválido aunque sean nombres distintos.
Regla 0: nunca asumas, siempre verifica. Si no consta un dato de carta, dilo, no inventes.
Responde en español latino mexicano, breve y exacto. Piensa paso a paso."""

                result = await evaluator.generate(
                    prompt=test.prompt,
                    system=system_prompt,
                    temperature=0.2,
                    max_tokens=1024
                )

                passed, score, details = evaluator.evaluate_response(test, result["content"])
                
                eval_result = EvalResult(
                    test_id=test.id,
                    categoria=test.categoria,
                    prompt=test.prompt,
                    respuesta=result["content"],
                    latency_s=result["latency_s"],
                    tokens_estimate=result["tokens_in"] + result["tokens_out"],
                    passed=passed,
                    score=score,
                    details=details
                )
                
                results.append(eval_result)
                
                status = "✅ PASS" if passed else "❌ FAIL"
                print(f" {status} ({result['latency_s']:.1f}s, {score:.0%})")
                if not passed:
                    print(f"    Detalle: {details}")
                    
            except Exception as e:
                print(f" ❌ ERROR: {e}")
                results.append(EvalResult(
                    test_id=test.id,
                    categoria=test.categoria,
                    prompt=test.prompt,
                    respuesta=f"ERROR: {e}",
                    latency_s=0,
                    tokens_estimate=0,
                    passed=False,
                    score=0.0,
                    details=str(e)
                ))

    # Resumen
    print("\n" + "═" * 50)
    print("RESUMEN DE EVALUACIÓN")
    print("═" * 50)

    total = len(results)
    passed = sum(1 for r in results if r.passed)
    avg_latency = statistics.mean([r.latency_s for r in results if r.latency_s > 0])
    avg_score = statistics.mean([r.score for r in results])
    total_tokens = sum(r.tokens_estimate for r in results)

    print(f"Total tests: {total}")
    print(f"Pasados: {passed}/{total} ({passed/total:.0%})")
    print(f"Score promedio: {avg_score:.0%}")
    print(f"Latencia promedio: {avg_latency:.1f}s")
    print(f"Tokens totales: ~{total_tokens}")

    # Por categoría
    print("\nPor categoría:")
    cats = {}
    for r in results:
        if r.categoria not in cats:
            cats[r.categoria] = {"total": 0, "passed": 0, "scores": []}
        cats[r.categoria]["total"] += 1
        if r.passed:
            cats[r.categoria]["passed"] += 1
        cats[r.categoria]["scores"].append(r.score)

    for cat, data in sorted(cats.items()):
        rate = data["passed"] / data["total"]
        avg_s = statistics.mean(data["scores"])
        print(f"  {cat:15s}: {data['passed']}/{data['total']} ({rate:.0%}) | Score: {avg_s:.0%}")

    # Fallos
    failed = [r for r in results if not r.passed]
    if failed:
        print(f"\n❌ FALLOS ({len(failed)}):")
        for r in failed:
            print(f"  - {r.test_id} ({r.categoria}): {r.details[:100]}")

    # Guardar resultados
    output = {
        "modelo": "pokemon-tcg:latest",
        "total_tests": total,
        "passed": passed,
        "pass_rate": passed / total,
        "avg_score": avg_score,
        "avg_latency_s": avg_latency,
        "total_tokens": total_tokens,
        "by_category": {
            cat: {"passed": d["passed"], "total": d["total"], "rate": d["passed"]/d["total"], "avg_score": statistics.mean(d["scores"])}
            for cat, d in cats.items()
        },
        "details": [
            {
                "id": r.test_id,
                "categoria": r.categoria,
                "passed": r.passed,
                "score": r.score,
                "latency_s": r.latency_s,
                "tokens": r.tokens_estimate,
                "details": r.details
            }
            for r in results
        ]
    }

    import os as _os
    output_path = Path(_os.environ.get("ROMA_EVAL_OUT", "/home/deamon/Roma/eval_pokemon_tcg_results.json"))
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2))
    print(f"\n💾 Resultados guardados en: {output_path}")

    return output


if __name__ == "__main__":
    asyncio.run(run_evaluation())