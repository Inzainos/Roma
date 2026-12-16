"""Tests del respaldo de formato del adaptador Ollama (sin red).

Medido en vivo 2026-12-16: qwen2.5-coder:7b emite la llamada como texto
JSON; gemma3:4b no soporta tools en Ollama (HTTP 400).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arnes.adaptador_ollama import _llamadas_desde_texto

NOMBRES = {"leer_archivo"}


class TestLlamadasDesdeTexto(unittest.TestCase):
    def test_json_pelado(self):
        llamadas = _llamadas_desde_texto(
            '{"name": "leer_archivo", "arguments": {"ruta": "README.md"}}', NOMBRES
        )
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(llamadas[0].nombre, "leer_archivo")
        self.assertEqual(llamadas[0].argumentos, {"ruta": "README.md"})

    def test_json_con_cerca(self):
        texto = '```json\n{"name": "leer_archivo", "arguments": {"ruta": "a.txt"}}\n```'
        llamadas = _llamadas_desde_texto(texto, NOMBRES)
        self.assertEqual(len(llamadas), 1)

    def test_lista_de_llamadas(self):
        texto = (
            '[{"name": "leer_archivo", "arguments": {"ruta": "a.txt"}},'
            ' {"name": "leer_archivo", "arguments": {"ruta": "b.txt"}}]'
        )
        llamadas = _llamadas_desde_texto(texto, NOMBRES)
        self.assertEqual(len(llamadas), 2)

    def test_texto_normal_no_es_llamada(self):
        self.assertEqual(_llamadas_desde_texto("El título es Arnés Fractal.", NOMBRES), [])

    def test_json_con_texto_antes_no_es_llamada(self):
        texto = 'Voy a leerlo: {"name": "leer_archivo", "arguments": {"ruta": "a.txt"}}'
        self.assertEqual(_llamadas_desde_texto(texto, NOMBRES), [])

    def test_herramienta_no_declarada_no_es_llamada(self):
        texto = '{"name": "borrar_todo", "arguments": {}}'
        self.assertEqual(_llamadas_desde_texto(texto, NOMBRES), [])

    def test_argumentos_no_objeto_no_es_llamada(self):
        texto = '{"name": "leer_archivo", "arguments": "README.md"}'
        self.assertEqual(_llamadas_desde_texto(texto, NOMBRES), [])

    def test_json_roto_no_es_llamada(self):
        self.assertEqual(_llamadas_desde_texto('{"name": "leer_archivo",', NOMBRES), [])


if __name__ == "__main__":
    unittest.main()
