"""Tests routing especialistas Roma: identidad v1 manda, especialistas adoptados enrutan."""

import sys
import unittest
from pathlib import Path
import json
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arnes.loop import RespuestaModelo
from arnes.router_especialistas import (
    CANDIDATO_CODIGO,
    CANDIDATO_GENERAL,
    ESPECIALISTA_MATEMATICO,
    IDENTIDAD,
    RouterEspecialistas,
    cargar_registro,
    clasificar_tarea,
)


class Falso:
    def __init__(self, texto="ok", falla=False):
        self.texto = texto
        self.falla = falla
        self.llamadas = 0

    def enviar(self, mensajes, herramientas):
        self.llamadas += 1
        if self.falla:
            raise RuntimeError("runtime no disponible")
        return RespuestaModelo(texto=self.texto)


def adaptadores(**extra):
    base = {
        IDENTIDAD: Falso("identidad"),
        ESPECIALISTA_MATEMATICO: Falso("resultado #### 42"),
        CANDIDATO_CODIGO: Falso("codigo"),
        CANDIDATO_GENERAL: Falso("general"),
    }
    base.update(extra)
    return base


def msg(texto):
    return [{"rol": "usuario", "contenido": texto}]


class TestRouterEspecialistas(unittest.TestCase):
    def test_clasifica_matematicas_codigo_identidad(self):
        self.assertEqual(
            clasificar_tarea("Un almacen tenia 247 cajas, ¿cuantas quedan?"),
            "matematicas",
        )
        self.assertEqual(clasificar_tarea("Escribe una funcion Python"), "codigo")
        self.assertEqual(clasificar_tarea("¿Quien eres, Roma?"), "identidad")

    def test_peticion_de_codigo_al_capitan_va_a_codigo(self):
        # Mencionar al Capitán no convierte una tarea de código en identidad.
        self.assertEqual(
            clasificar_tarea("Capitán, revisa el bug de este script python"), "codigo"
        )

    def test_identidad_por_palabra_completa_no_subcadena(self):
        self.assertNotEqual(clasificar_tarea("La capitania del puerto abre a las 9"), "identidad")
        self.assertEqual(clasificar_tarea("¿Quién eres?"), "identidad")
        self.assertEqual(clasificar_tarea("Háblame como roma-fractal"), "identidad")

    def test_produccion_especialista_adoptado_e_identidad_v1(self):
        self.assertEqual(IDENTIDAD, "roma-fractal:1")
        ads = adaptadores()
        router = RouterEspecialistas(ads, modo="produccion")
        r = router.enviar(msg("Calcula 17+25, ¿cuanto es?"), [])
        self.assertEqual(r.texto, "resultado #### 42")
        self.assertEqual(ads[ESPECIALISTA_MATEMATICO].llamadas, 1)
        self.assertEqual(router.ultima_decision.elegido, ESPECIALISTA_MATEMATICO)
        r = router.enviar(msg("¿Quien eres, Roma?"), [])
        self.assertEqual(r.texto, "identidad")
        self.assertEqual(router.ultima_decision.elegido, IDENTIDAD)

    def test_registro_v2_identidad_y_adopcion(self):
        registro = cargar_registro(
            Path(__file__).resolve().parent.parent / "modelo" / "especialistas.json"
        )
        self.assertEqual(registro["version"], 2)
        self.assertEqual(registro["identidad_vigente"], IDENTIDAD)
        self.assertTrue(registro["adoptar"])
        self.assertFalse(registro["publicar"])
        self.assertTrue(all(e["adoptado"] for e in registro["especialistas"]))

    def test_cuarentena_matematicas_gsm8k(self):
        router = RouterEspecialistas(adaptadores(), modo="cuarentena")
        r = router.enviar(msg("Tenia 10 cajas y llegaron 32, ¿cuantas quedan?"), [])
        self.assertEqual(r.texto, "resultado #### 42")
        self.assertEqual(router.ultima_decision.elegido, ESPECIALISTA_MATEMATICO)

    def test_cuarentena_codigo_qwen_general_llama(self):
        router = RouterEspecialistas(adaptadores(), modo="cuarentena")
        router.enviar(msg("Escribe una funcion Python"), [])
        self.assertEqual(router.ultima_decision.elegido, CANDIDATO_CODIGO)
        router.enviar(msg("Resume esta idea en una frase"), [])
        self.assertEqual(router.ultima_decision.elegido, CANDIDATO_GENERAL)

    def test_fallback_error_especialista(self):
        ads = adaptadores(**{ESPECIALISTA_MATEMATICO: Falso(falla=True)})
        router = RouterEspecialistas(ads, modo="cuarentena")
        r = router.enviar(msg("Calcula 17+25, ¿cuanto es?"), [])
        self.assertEqual(r.texto, "identidad")
        self.assertTrue(router.ultima_decision.fallback)

    def test_fallback_formato_matematico_invalido(self):
        ads = adaptadores(**{ESPECIALISTA_MATEMATICO: Falso("creo que cuarenta")})
        router = RouterEspecialistas(ads, modo="cuarentena")
        r = router.enviar(msg("Calcula 17+25, ¿cuanto es?"), [])
        self.assertEqual(r.texto, "identidad")
        self.assertTrue(router.ultima_decision.fallback)

    def test_fallback_especialista_no_cargado(self):
        router = RouterEspecialistas({IDENTIDAD: Falso("identidad")}, modo="cuarentena")
        r = router.enviar(msg("Calcula 17+25, ¿cuanto es?"), [])
        self.assertEqual(r.texto, "identidad")
        self.assertTrue(router.ultima_decision.fallback)


if __name__ == "__main__":
    unittest.main()
