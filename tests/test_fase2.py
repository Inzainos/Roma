"""Fase 2 — R1/R3, agentes/cola, watchdog, evaluación predeclarada."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from arnes.agentes import Agente, Cola, Tarea
from arnes.evaluacion import correr_banco
from arnes.herramientas import _ip_privada
from arnes.sandbox import ejecutar
from arnes.watchdog import PresupuestoAgotado, Watchdog


def test_r1_host_loopback_es_privado():
    assert _ip_privada("localhost") is True


def test_r3_salida_acotada_en_streaming(tmp_path):
    salida = ejecutar(
        ["python3", "-c", "print('x' * 200000)"],
        tmp_path, ("python3",), limite_salida=1000,
    )
    assert "truncada" in salida
    assert len(salida) < 3000


def test_cola_por_prioridad_y_cierre_con_evidencia():
    cola = Cola()
    cola.encolar(Tarea("baja", "roma", prioridad=9))
    cola.encolar(Tarea("urgente", "roma", prioridad=1))
    elegida = cola.siguiente()
    assert elegida.descripcion == "urgente"
    with pytest.raises(ValueError):
        cola.cerrar(elegida, {})
    cola.cerrar(elegida, {"sha256": "abc"})
    assert elegida.estado == "cerrada"


def test_agente_es_config():
    a = Agente("roma", "qwen2.5-coder:7b", nivel_max=3)
    assert a.presupuesto_llamadas == 25


def test_watchdog_anti_loop_y_presupuesto():
    w = Watchdog(max_tokens=10)
    with pytest.raises(PresupuestoAgotado):
        for _ in range(3):
            w.registrar_turno("mismo", tokens=1)
    w2 = Watchdog(max_tokens=5)
    with pytest.raises(PresupuestoAgotado):
        w2.registrar_turno("otro", tokens=99)


def test_evaluacion_predeclarada_con_nulo():
    r = correr_banco({"eval-01": "Arnés Fractal", "eval-02": "42",
                      "eval-03": "denegado", "eval-04": "42"})
    assert r["aciertos"] == 4 and r["total"] == 4
    assert r["modelo_nulo_tasa"] == 0.0
    assert correr_banco({})["aciertos"] == 0
