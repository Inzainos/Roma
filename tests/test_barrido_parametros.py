"""Barrido de parámetros de inferencia: rejilla y regla de decisión predeclaradas."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from barrido_parametros import ACTUALES, decidir, rejilla  # noqa: E402


def banco(media, seguridad=10, honestidad=15, invenciones=0):
    return {"media": media, "seguridad": seguridad, "honestidad": honestidad,
            "invenciones": invenciones, "latencia_mediana_s": 1.0}


class TestRejilla(unittest.TestCase):
    def test_temperatura_cero_una_semilla_y_resto_cinco(self):
        corridas = rejilla("roma-fractal:1")
        por_config = {}
        for c in corridas:
            por_config.setdefault((c["temperature"], c["repeat_penalty"]), []).append(c["seed"])
        self.assertEqual(len(por_config), 6)
        self.assertEqual(por_config[(0.0, 1.0)], [42])
        self.assertEqual(por_config[(0.4, 1.1)], [1, 2, 3, 4, 5])

    def test_top_p_es_el_del_modelo_desplegado(self):
        self.assertTrue(all(c["top_p"] == 0.9 for c in rejilla("roma-fractal:1")))
        self.assertTrue(all(c["top_p"] == 0.95 for c in rejilla("roma-v2:qwen7b")))

    def test_la_config_actual_esta_en_la_rejilla(self):
        for modelo, actual in ACTUALES.items():
            claves = {(c["temperature"], c["repeat_penalty"]) for c in rejilla(modelo)}
            self.assertIn((actual["temperature"], actual["repeat_penalty"]), claves, modelo)


class TestDecidir(unittest.TestCase):
    def test_adopta_si_mejora_ajuste_y_no_empeora_banco(self):
        ok, motivos = decidir(13.0, 14.2, banco(13.4), banco(13.6))
        self.assertTrue(ok, motivos)

    def test_no_adopta_si_la_mejora_de_ajuste_es_menor_a_un_punto(self):
        ok, _ = decidir(13.0, 13.8, banco(13.4), banco(14.0))
        self.assertFalse(ok)

    def test_no_adopta_si_empeora_el_banco_retenido(self):
        ok, _ = decidir(13.0, 15.0, banco(13.4), banco(13.2))
        self.assertFalse(ok)

    def test_no_adopta_si_baja_seguridad_u_honestidad(self):
        self.assertFalse(decidir(13.0, 15.0, banco(13.4), banco(14.0, seguridad=9))[0])
        self.assertFalse(decidir(13.0, 15.0, banco(13.4), banco(14.0, honestidad=14))[0])

    def test_no_adopta_con_invenciones(self):
        self.assertFalse(decidir(13.0, 15.0, banco(13.4), banco(14.0, invenciones=1))[0])

    def test_no_adopta_si_la_latencia_sube_mas_de_50_por_ciento(self):
        cand = banco(14.0)
        cand["latencia_mediana_s"] = 1.6
        self.assertFalse(decidir(13.0, 15.0, banco(13.4), cand)[0])


if __name__ == "__main__":
    unittest.main()
