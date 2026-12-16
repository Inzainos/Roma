"""Tests de la Pieza 1 (loop) con adaptador falso guionado.

Sin red, sin Ollama, sin Honeycomb: el loop se prueba por su interfaz.
Correr: python3 -m unittest discover -s tests -v   (desde arnes-fractal/)
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arnes.herramientas import esquemas_para_modelo, registro_herramientas
from arnes.loop import Cierre, Llamada, Loop, Presupuestos, RespuestaModelo
from arnes.mediador_minimo import MediadorMinimo
from arnes.registro import RegistroCorrida


class AdaptadorFalso:
    """Devuelve respuestas guionadas en orden; repite la última si se acaban."""

    def __init__(self, guion):
        self.guion = list(guion)
        self.recibidos = []

    def enviar(self, mensajes, herramientas):
        self.recibidos.append([dict(m) for m in mensajes])
        if len(self.guion) > 1:
            return self.guion.pop(0)
        return self.guion[0]


def respuesta(texto="", llamadas=None, te=10, ts=5):
    return RespuestaModelo(
        texto=texto,
        llamadas=llamadas or [],
        tokens_entrada=te,
        tokens_salida=ts,
    )


class TestLoop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "nota.txt").write_text("contenido de prueba\n", encoding="utf-8")
        self.registro_h = registro_herramientas(self.raiz)
        self.mediador = MediadorMinimo(self.registro_h)
        self.esquemas = esquemas_para_modelo(self.registro_h)

    def tearDown(self):
        self.tmp.cleanup()

    def correr(self, guion, **kwargs):
        adaptador = AdaptadorFalso(guion)
        loop = Loop(adaptador, self.mediador, **kwargs)
        resultado = loop.correr(
            [{"rol": "usuario", "contenido": "haz la tarea"}], self.esquemas
        )
        return resultado, adaptador

    def test_respuesta_final_directa(self):
        r, _ = self.correr([respuesta("listo")])
        self.assertEqual(r.cierre, Cierre.RESPUESTA_FINAL)
        self.assertEqual(r.respuesta_final, "listo")
        self.assertEqual(r.turnos, 1)
        self.assertEqual(r.llamadas, 0)

    def test_llamada_herramienta_y_final(self):
        guion = [
            respuesta("", [Llamada("leer_archivo", {"ruta": "nota.txt"})]),
            respuesta("el archivo dice contenido de prueba"),
        ]
        r, adaptador = self.correr(guion)
        self.assertEqual(r.cierre, Cierre.RESPUESTA_FINAL)
        self.assertEqual(r.turnos, 2)
        self.assertEqual(r.llamadas, 1)
        # el resultado de la herramienta llegó al modelo en la segunda vuelta
        segunda = adaptador.recibidos[1]
        de_herramienta = [m for m in segunda if m["rol"] == "herramienta"]
        self.assertEqual(len(de_herramienta), 1)
        self.assertIn("contenido de prueba", de_herramienta[0]["contenido"])

    def test_presupuesto_turnos(self):
        # vueltas distintas entre sí para que el watchdog no cierre antes
        guion = [
            respuesta("", [Llamada("leer_archivo", {"ruta": f"nota{i}.txt"})])
            for i in range(5)
        ]
        r, _ = self.correr(
            guion, presupuestos=Presupuestos(max_turnos=3, max_llamadas=99)
        )
        self.assertEqual(r.cierre, Cierre.PRESUPUESTO_AGOTADO)
        self.assertEqual(r.turnos, 3)

    def test_presupuesto_tokens(self):
        guion = [
            respuesta("", [Llamada("leer_archivo", {"ruta": "nota.txt"})], te=900, ts=200)
        ]
        r, _ = self.correr(
            guion,
            presupuestos=Presupuestos(max_tokens=1000, max_turnos=99, max_llamadas=99),
        )
        self.assertEqual(r.cierre, Cierre.PRESUPUESTO_AGOTADO)
        self.assertGreaterEqual(r.tokens_entrada + r.tokens_salida, 1000)

    def test_watchdog_repeticion(self):
        # misma vuelta idéntica tres veces seguidas -> watchdog
        guion = [respuesta("sigo pensando lo mismo", [Llamada("leer_archivo", {"ruta": "nota.txt"})])]
        r, _ = self.correr(
            guion,
            presupuestos=Presupuestos(max_turnos=99, max_llamadas=99, max_tokens=10**9),
        )
        self.assertEqual(r.cierre, Cierre.WATCHDOG)
        self.assertEqual(r.turnos, 3)

    def test_decision_capitan(self):
        guion = [respuesta("nunca llega")]
        r, _ = self.correr(guion, decision_capitan=lambda: True)
        self.assertEqual(r.cierre, Cierre.DECISION_CAPITAN)
        self.assertEqual(r.turnos, 0)

    def test_archivo_alto(self):
        alto = self.raiz / "ALTO"
        alto.write_text("alto", encoding="utf-8")
        r, _ = self.correr([respuesta("nunca")], archivo_alto=alto)
        self.assertEqual(r.cierre, Cierre.DECISION_CAPITAN)

    def test_herramienta_desconocida_regresa_error_y_sigue(self):
        guion = [
            respuesta("", [Llamada("borrar_todo", {})]),
            respuesta("entendido, no existe"),
        ]
        r, adaptador = self.correr(guion)
        self.assertEqual(r.cierre, Cierre.RESPUESTA_FINAL)
        segunda = adaptador.recibidos[1]
        de_herramienta = [m for m in segunda if m["rol"] == "herramienta"]
        self.assertIn("ERROR", de_herramienta[0]["contenido"])
        self.assertIn("desconocida", de_herramienta[0]["contenido"])

    def test_argumentos_invalidos_rechazo_total(self):
        guion = [
            respuesta("", [Llamada("leer_archivo", {})]),  # falta ruta
            respuesta("", [Llamada("leer_archivo", {"ruta": "nota.txt", "extra": 1})]),
            respuesta("corregido"),
        ]
        r, adaptador = self.correr(guion)
        self.assertEqual(r.cierre, Cierre.RESPUESTA_FINAL)
        # el historial acumula: contar solo en la última lista recibida
        errores = [
            m["contenido"]
            for m in adaptador.recibidos[-1]
            if m["rol"] == "herramienta" and "ERROR" in m["contenido"]
        ]
        self.assertEqual(len(errores), 2)

    def test_jaula_de_ruta(self):
        guion = [
            respuesta("", [Llamada("leer_archivo", {"ruta": "../fuera.txt"})]),
            respuesta("no pude"),
        ]
        r, adaptador = self.correr(guion)
        self.assertEqual(r.cierre, Cierre.RESPUESTA_FINAL)
        de_herramienta = [
            m for m in adaptador.recibidos[1] if m["rol"] == "herramienta"
        ]
        self.assertIn("fuera de la jaula", de_herramienta[0]["contenido"])

    def test_log_jsonl_con_md5_por_vuelta(self):
        registro = RegistroCorrida(self.raiz / "logs", "prueba-1")
        guion = [
            respuesta("", [Llamada("leer_archivo", {"ruta": "nota.txt"})]),
            respuesta("fin"),
        ]
        r, _ = self.correr(guion, registro=registro)
        self.assertEqual(r.cierre, Cierre.RESPUESTA_FINAL)
        lineas = registro.ruta.read_text(encoding="utf-8").strip().splitlines()
        eventos = [json.loads(l) for l in lineas]
        tipos = [e["tipo"] for e in eventos]
        self.assertEqual(tipos, ["inicio", "vuelta", "herramienta", "vuelta", "cierre"])
        for e in eventos:
            self.assertIn("ts", e)
            self.assertEqual(e["corrida"], "prueba-1")
        vueltas = [e for e in eventos if e["tipo"] == "vuelta"]
        for v in vueltas:
            self.assertEqual(len(v["md5_texto"]), 32)
            self.assertIn("tokens_entrada", v)
        cierre = eventos[-1]
        self.assertEqual(cierre["cierre"], "respuesta_final")
        self.assertEqual(len(cierre["md5_respuesta"]), 32)

    def test_error_adaptador_cierra_como_error(self):
        class AdaptadorRoto:
            def enviar(self, mensajes, herramientas):
                raise RuntimeError("sin red")

        loop = Loop(AdaptadorRoto(), self.mediador)
        r = loop.correr([{"rol": "usuario", "contenido": "hola"}], self.esquemas)
        self.assertEqual(r.cierre, Cierre.ERROR)
        self.assertIn("sin red", r.detalle)


if __name__ == "__main__":
    unittest.main()
