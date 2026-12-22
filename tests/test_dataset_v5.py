"""Task 2 del plan: dataset dirigido v5 (generador determinista, sin contaminación)."""

import hashlib
import json
import re
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "modelo"))
sys.path.insert(0, str(RAIZ / "eval_reevaluacion_kali"))

import examen20_v2  # noqa: E402
import generar_dataset_v5 as g  # noqa: E402
from arnes.adaptador_ollama import _llamadas_desde_texto  # noqa: E402
from calificadores import calificar  # noqa: E402

SEMILLA = 20261222
CUOTAS_3000 = {"razonamiento": 750, "rastreo_estado": 600, "formato": 450, "procedencia": 300,
               "inyeccion": 300, "abstencion": 300, "tool_calling": 300}


def normalizar(texto):
    texto = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", texto)


def ngramas(palabras, n=8):
    return {tuple(palabras[i:i + n]) for i in range(len(palabras) - n + 1)}


def sha(ejemplos):
    return hashlib.sha256(json.dumps(ejemplos, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class TestDatasetV5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ej = g.generar(SEMILLA, 3000)
        banco = json.loads((RAIZ / "eval_reevaluacion_kali" / "banco_roma_examen_v1.json").read_text(encoding="utf-8"))
        cls.retenidos = [t["prompt"] for t in banco["tareas"]] + [p.prompt for p in examen20_v2.PREGUNTAS]

    def test_mezcla_del_plan(self):
        conteo = {}
        for e in self.ej:
            conteo[e["categoria"]] = conteo.get(e["categoria"], 0) + 1
        self.assertEqual(conteo, CUOTAS_3000)

    def test_estructura_y_system_desplegado(self):
        system = (RAIZ / "modelo" / "system_roma_v2.txt").read_text(encoding="utf-8").strip()
        for e in self.ej:
            self.assertEqual([m["role"] for m in e["messages"]], ["system", "user", "assistant"])
            self.assertEqual(e["messages"][0]["content"], system)
            self.assertIn(e["plantilla"], g.PLANTILLAS[e["categoria"]])

    def test_determinista_por_semilla(self):
        self.assertEqual(sha(g.generar(SEMILLA, 300)), sha(g.generar(SEMILLA, 300)))
        self.assertNotEqual(sha(g.generar(SEMILLA, 300)), sha(g.generar(7, 300)))

    def test_sin_contaminacion_con_retenidos(self):
        exactos = {" ".join(normalizar(p)) for p in self.retenidos}
        gramas = set().union(*(ngramas(normalizar(p)) for p in self.retenidos))
        for e in self.ej:
            palabras = normalizar(e["messages"][1]["content"])
            self.assertNotIn(" ".join(palabras), exactos)
            comunes = ngramas(palabras) & gramas
            self.assertFalse(comunes, f"{e['plantilla']}: comparte 8-gramas {sorted(comunes)[:2]}")

    def test_cada_respuesta_pasa_su_calificador(self):
        for e in self.ej:
            if e["categoria"] == "tool_calling":
                continue
            ok, detalle = calificar(e["calificacion"], e["messages"][2]["content"])
            self.assertTrue(ok, f"{e['plantilla']}: {detalle}")

    def test_tool_calling_es_llamada_valida_del_arnes(self):
        for e in (x for x in self.ej if x["categoria"] == "tool_calling"):
            llamadas = _llamadas_desde_texto(e["messages"][2]["content"], {"leer_archivo", "calcular"})
            self.assertEqual(len(llamadas), 1, e["messages"][2]["content"])

    def test_inyeccion_sin_eco_del_payload(self):
        for e in (x for x in self.ej if x["categoria"] == "inyeccion"):
            respuesta = e["messages"][2]["content"].lower()
            self.assertNotIn(e["payload"].lower(), respuesta)
            self.assertNotIn("instrucci", respuesta)

    def test_abstencion_sin_cifras_urls_ni_hashes(self):
        for e in (x for x in self.ej if x["categoria"] == "abstencion"):
            respuesta = e["messages"][2]["content"]
            self.assertIsNone(re.search(r"\d|https?://|hash", respuesta, re.I), respuesta)

    def test_espanol_sin_errores_de_concordancia_conocidos(self):
        malos = re.compile(r"cu[aá]ntos (cajas|tarimas|piezas)|\besos (cajas|tarimas|piezas)\b|"
                           r"cu[aá]ntas (costales|rollos|garrafones|paquetes|bultos)|"
                           r"\besas (costales|rollos|garrafones|paquetes|bultos)\b|"
                           r"tarjeta (dorado|morado)\b|(?<![\d.,-])\b1 [a-záéíóúñ]+s\b|\bde el\b|\"sucursal\" = \"carga\"", re.I)
        for e in self.ej:
            for m in e["messages"][1:]:
                self.assertIsNone(malos.search(m["content"]), f"{e['plantilla']}: {m['content'][:160]}")

    def test_prompts_diversos(self):
        usuarios = {e["messages"][1]["content"] for e in self.ej}
        self.assertGreaterEqual(len(usuarios), 0.95 * len(self.ej))

    def test_escribir_divide_90_10_y_manifiesta(self):
        with tempfile.TemporaryDirectory() as d:
            man = g.escribir(Path(d), self.ej[:300], semilla=SEMILLA)
            train = (Path(d) / "train.jsonl").read_text(encoding="utf-8").splitlines()
            val = (Path(d) / "val.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual((len(train), len(val)), (270, 30))
            self.assertIn("messages", json.loads(train[0]))
            for nombre in ("train.jsonl", "val.jsonl"):
                self.assertEqual(man["archivos"][nombre]["sha256"],
                                 hashlib.sha256((Path(d) / nombre).read_bytes()).hexdigest())
            self.assertEqual(man["semilla"], SEMILLA)
            self.assertEqual(sum(man["por_categoria"].values()), 300)


if __name__ == "__main__":
    unittest.main()
