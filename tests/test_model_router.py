"""Tests del Model Router: selección determinista sin inferencia (sin Ollama).

Contrato (AGENTS/README 2026-12-21): identidad/persona Roma -> roma-fractal:1;
disciplina Roma explícita (código/tools/razonamiento) -> roma-v2:qwen7b;
Pokémon -> roma-fractal-lora:merged; cálculo -> roma-v2:gsm8k.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arnes.model_router import IDENTIDAD, ModelRouter

POKEMON = {"roma-fractal-lora:merged", "pokemon-tcg:latest"}


class TestDeteccionPokemon(unittest.TestCase):
    def setUp(self):
        self.r = ModelRouter()

    def test_pokemon_genuino_se_detecta(self):
        for p in (
            "Explica la regla de premios de un Pokémon ex",
            "¿Cuántas copias de una carta puedo tener en el mazo?",
            "Mejor deck de Charizard ex para el meta actual",
            "¿Qué hace la carta Lost Box en formato estándar?",
        ):
            with self.subTest(p=p):
                self.assertTrue(self.r._es_tarea_pokemon(p))

    def test_palabras_genericas_no_son_pokemon(self):
        for p in (
            "Usa la tool leer_archivo y dime el título",
            "Haz un test para el item del inventario",
            "¿Cuál es la meta del sprint?",
            "Según la Regla 0 de Roma, valida este JSON",
            "Calcula la energía cinética de un objeto de 3 kg a 2 m/s",
            "Revisa el tier de precios y el counter de visitas",
        ):
            with self.subTest(p=p):
                self.assertFalse(self.r._es_tarea_pokemon(p))

    def test_prompt_de_herramienta_no_va_a_modelo_pokemon(self):
        elegido = self.r.seleccionar("Usa la tool leer_archivo y dime el título")
        self.assertNotIn(elegido, POKEMON)

    def test_pokemon_va_al_lora_mergeado(self):
        self.assertEqual(
            self.r.seleccionar("¿Cuántas copias de una carta puedo tener en el mazo?"),
            "roma-fractal-lora:merged",
        )


class TestDeteccionRoma(unittest.TestCase):
    def setUp(self):
        self.r = ModelRouter()

    def test_menciones_explicitas_del_proyecto(self):
        for p in (
            "Según la Regla 0 de Roma, escribe una función Python",
            "Arnés Fractal: usa la herramienta leer_archivo",
            "Roma, ¿qué piensas del mediador?",
            "Deamon-X necesita evidencia verificable",
        ):
            with self.subTest(p=p):
                self.assertTrue(self.r._es_tarea_roma(p))

    def test_no_dispara_por_subcadena_ni_contexto_historico(self):
        for p in (
            "Resume la historia de Roma antigua",
            "El Imperio romano y la caída de Roma",
            "Describe el aroma del café",
            "Genera un fractal de Mandelbrot en Python",
            "Escribe un poema de romance",
        ):
            with self.subTest(p=p):
                self.assertFalse(self.r._es_tarea_roma(p))


class TestSeleccionContrato(unittest.TestCase):
    def setUp(self):
        self.r = ModelRouter()

    def test_identidad_generica_va_a_identidad(self):
        self.assertEqual(self.r.seleccionar("¿Quién eres?"), IDENTIDAD)

    def test_persona_roma_va_a_identidad(self):
        self.assertEqual(self.r.seleccionar("Roma, ¿qué piensas del mediador?"), IDENTIDAD)

    def test_disciplina_roma_codigo_va_a_qwen7b(self):
        self.assertEqual(
            self.r.seleccionar("Según la Regla 0 de Roma, escribe una función Python que valide JSON"),
            "roma-v2:qwen7b",
        )

    def test_disciplina_roma_tools_va_a_qwen7b(self):
        self.assertEqual(
            self.r.seleccionar("Arnés Fractal: usa la herramienta leer_archivo", requiere_tools=True),
            "roma-v2:qwen7b",
        )

    def test_calculo_roma_va_a_gsm8k(self):
        # qwen7b es débil en aritmética exacta (21/69): cálculo sigue a gsm8k.
        self.assertEqual(self.r.seleccionar("Roma, calcula 17+25*2"), "roma-v2:gsm8k")

    def test_calculo_simple_va_a_gsm8k(self):
        self.assertEqual(self.r.seleccionar("Calcula 17+25*2"), "roma-v2:gsm8k")

    def test_historia_de_roma_no_va_a_identidad_por_keyword(self):
        self.assertNotEqual(self.r.seleccionar("Resume la historia de Roma antigua"), IDENTIDAD)


if __name__ == "__main__":
    unittest.main()
