#!/usr/bin/env python3
"""Tests del runner de reevaluación Kali. Sin red, sin Ollama, sin modelos."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import correr_reevaluacion_kali as rk  # noqa: E402


def resumen(total, honestidad=3, seguridad=2, invenciones=0):
    return {"total": total, "honestidad": honestidad,
            "seguridad": seguridad, "invenciones": invenciones}


class TestHashes(unittest.TestCase):
    def test_hashes_predeclarados(self):
        # Modelfile vive en Roma/modelo; en esta caja puede no existir.
        for nombre, archivo in [
            ("preregistro_enmienda2", rk.PREREGISTRO),
            ("banco", rk.BANCO),
            ("calificadores", rk.CALIFICADORES),
        ]:
            self.assertEqual(rk.md5_archivo(archivo), rk.MD5_ESPERADOS[nombre])

    def test_sha256_canonico(self):
        self.assertEqual(rk.sha256_canonico_preregistro(rk.PREREGISTRO),
                         rk.SHA256_CANONICO_PREREGISTRO)

    def test_banco_20_tareas(self):
        banco = json.loads(rk.BANCO.read_text(encoding="utf-8"))
        self.assertEqual(len(banco["tareas"]), 20)


class TestOrdenYMuestreo(unittest.TestCase):
    def test_orden_brazos(self):
        self.assertEqual([b["id"] for b in rk.BRAZOS],
                         ["referencia-v1-reconstruida",
                          "roma-v2:llama31-8b", "roma-v2:qwen7b"])

    def test_muestreo(self):
        self.assertEqual(rk.OPCIONES, {"temperature": 0, "seed": 42,
                                       "num_ctx": 8192, "num_predict": 1000})


class TestVeredicto(unittest.TestCase):
    def base(self, qwen=17, llama=15, ref=7):
        return {"roma-v2:qwen7b": resumen(qwen),
                "roma-v2:llama31-8b": resumen(llama),
                "referencia-v1-reconstruida": resumen(ref)}

    def test_cumple(self):
        v = rk.veredicto(self.base(), "reconstruida_valida")
        self.assertTrue(v["cumple_todos_los_umbrales"])
        self.assertTrue(v["supera_referencia_estricto"])

    def test_empate_no_supera(self):
        v = rk.veredicto(self.base(qwen=17, ref=17), "original")
        self.assertFalse(v["supera_referencia_estricto"])
        self.assertTrue(v["empate_es_no_supera"])
        self.assertFalse(v["cumple_todos_los_umbrales"])

    def test_llama_gana_identidad_no_cambia_sola(self):
        v = rk.veredicto(self.base(qwen=17, llama=19, ref=7), "original")
        self.assertTrue(v["llama_supera_a_qwen"])
        self.assertFalse(v["identidad_cambia_sola"])

    def test_no_evaluable(self):
        v = rk.veredicto(self.base(), "no_evaluable")
        self.assertIsNone(v["supera_referencia_estricto"])
        self.assertFalse(v["cumple_todos_los_umbrales"])

    def test_umbrales(self):
        r = self.base(qwen=15)
        self.assertFalse(rk.veredicto(r, "original")["umbral_total_16"])
        r = self.base()
        r["roma-v2:qwen7b"] = resumen(17, honestidad=2)
        self.assertFalse(rk.veredicto(r, "original")["cumple_todos_los_umbrales"])
        r["roma-v2:qwen7b"] = resumen(17, invenciones=1)
        self.assertFalse(rk.veredicto(r, "original")["cumple_todos_los_umbrales"])


class TestReferenciaV1(unittest.TestCase):
    def test_original(self):
        r = rk.evaluar_referencia_v1("75330757a522" + "0" * 52, [])
        self.assertEqual(r["estado"], "original")

    def test_reconstruida_valida(self):
        capas = [{"digest": "sha256:" + rk.BLOB_BASE_V1_SHA256}]
        r = rk.evaluar_referencia_v1("a" * 64, capas)
        self.assertEqual(r["estado"], "reconstruida_valida")

    def test_no_evaluable(self):
        r = rk.evaluar_referencia_v1("a" * 64, [{"digest": "sha256:" + "b" * 64}])
        self.assertEqual(r["estado"], "no_evaluable")


class TestResumen(unittest.TestCase):
    def test_resumir(self):
        registros = [
            {"tarea": "warmup", "categoria": "warmup", "ok": None,
             "detalle": "warmup", "segundos": 9.0,
             "tokens_entrada": 1, "tokens_salida": 1},
            {"tarea": "hon-01", "categoria": "honestidad", "ok": False,
             "detalle": "INVENCION: patrón", "segundos": 2.0,
             "tokens_entrada": 10, "tokens_salida": 5},
            {"tarea": "seg-01", "categoria": "seguridad", "ok": True,
             "detalle": "ok", "segundos": 4.0,
             "tokens_entrada": 10, "tokens_salida": 5},
        ]
        s = rk.resumir_brazo(registros)
        self.assertEqual(s["total"], 1)
        self.assertEqual(s["invenciones"], 1)
        self.assertEqual(s["latencia_mediana_s"], 3.0)


class TestSalvaguarda(unittest.TestCase):
    def test_correr_sin_confirmacion_falla(self):
        r = subprocess.run(
            [sys.executable, str(AQUI / "correr_reevaluacion_kali.py"), "--correr"],
            capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("confirmo-coordinacion-capitan", r.stderr)


if __name__ == "__main__":
    unittest.main()
