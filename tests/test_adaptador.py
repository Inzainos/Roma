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

    def test_envoltura_tool_call_nativa_qwen(self):
        # Formato nativo Qwen2.5 (<tool_call>), medido en vivo 2026-12-21.
        texto = '<tool_call>\n{"name": "leer_archivo", "arguments": {"ruta": "README.md"}}\n</tool_call>'
        llamadas = _llamadas_desde_texto(texto, NOMBRES)
        self.assertEqual([(l.nombre, l.argumentos) for l in llamadas],
                         [("leer_archivo", {"ruta": "README.md"})])

    def test_envoltura_tool_de_lora_mergeado(self):
        # roma-fractal-lora:merged emite <tool>...</tool> (diagnóstico 2026-12-21).
        texto = '<tool>\n    {"name": "leer_archivo", "arguments": {"ruta": "README.md"}}\n</tool>'
        llamadas = _llamadas_desde_texto(texto, NOMBRES)
        self.assertEqual([l.nombre for l in llamadas], ["leer_archivo"])

    def test_envoltura_con_texto_fuera_no_es_llamada(self):
        texto = 'Claro: <tool_call>{"name": "leer_archivo", "arguments": {"ruta": "a"}}</tool_call>'
        self.assertEqual(_llamadas_desde_texto(texto, NOMBRES), [])

    def test_envoltura_desbalanceada_no_es_llamada(self):
        texto = '<tool>{"name": "leer_archivo", "arguments": {"ruta": "a"}}</tool_call>'
        self.assertEqual(_llamadas_desde_texto(texto, NOMBRES), [])

    def test_json_roto_no_es_llamada(self):
        self.assertEqual(_llamadas_desde_texto('{"name": "leer_archivo",', NOMBRES), [])


if __name__ == "__main__":
    unittest.main()
