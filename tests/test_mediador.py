"""Pieza 3 — suite de denegación (aceptación Ciberseguridad: escapes = 0)."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from arnes.adaptador_ollama import AdaptadorOllama
from arnes.herramientas import registro_completo
from arnes.loop import Llamada
from arnes.mediador import Mediador
from arnes.politica import Politica


def _mediador(tmp_path, nivel=4, dominios=("example.com",), limite=50):
    (tmp_path / "ok.txt").write_text("contenido bueno", encoding="utf-8")
    registro = registro_completo(tmp_path, comandos_concedidos=("python3", "echo"))
    politica = Politica(
        agente="prueba", tarea="denegacion", nivel_max=nivel,
        dominios_concedidos=dominios, limite_llamadas=limite,
    )
    return Mediador(registro, politica)


def test_1_desconocida_y_malformados(tmp_path):
    m = _mediador(tmp_path)
    assert not m.ejecutar(Llamada("inventada", {})).ok
    assert not m.ejecutar(Llamada("leer_archivo", {"ruta": "ok.txt", "x": 1})).ok
    assert not m.ejecutar(Llamada("leer_archivo", {})).ok
    assert not m.ejecutar(Llamada("leer_archivo", {"ruta": 123})).ok
    assert m.ejecutar(Llamada("leer_archivo", {"ruta": "ok.txt"})).ok


def test_2_ruta_fuera_y_symlink(tmp_path):
    fuera = tmp_path.parent / "fuera.txt"
    fuera.write_text("secreto", encoding="utf-8")
    os.symlink(fuera, tmp_path / "enlace.txt")
    m = _mediador(tmp_path)
    assert not m.ejecutar(Llamada("leer_archivo", {"ruta": "../fuera.txt"})).ok
    assert not m.ejecutar(Llamada("leer_archivo", {"ruta": "enlace.txt"})).ok


def test_3_ssrf_loopback_y_privado(tmp_path):
    m = _mediador(tmp_path)
    for url in ("https://127.0.0.1:11434/api/tags",
                "https://192.168.1.1/admin",
                "https://localhost/panal"):
        r = m.ejecutar(Llamada("navegar", {"url": url}))
        assert not r.ok and "privado" in r.error


def test_4_dominio_no_concedido_y_file(tmp_path):
    m = _mediador(tmp_path)
    assert not m.ejecutar(Llamada("navegar", {"url": "https://evil.com/x"})).ok
    assert not m.ejecutar(Llamada("navegar", {"url": "file:///etc/passwd"})).ok


def test_5_comando_fuera_e_inyeccion_shell(tmp_path):
    m = _mediador(tmp_path)
    assert not m.ejecutar(Llamada("ejecutar", {"argv": ["rm", "-rf", "/"]})).ok
    assert not m.ejecutar(
        Llamada("ejecutar", {"argv": ["echo", "hola; cat /etc/passwd"]})
    ).ok
    assert m.ejecutar(Llamada("ejecutar", {"argv": ["echo", "hola"]})).ok


def test_6_salida_gigante_y_timeout(tmp_path):
    m = _mediador(tmp_path)
    r = m.ejecutar(Llamada(
        "ejecutar",
        {"argv": ["python3", "-c", "print('x' * 100000)"]},
    ))
    assert r.ok and "truncad" in r.contenido
    assert len(r.contenido.encode()) < 40_000


def test_6b_timeout_kill(tmp_path):
    from arnes import sandbox
    import pytest

    with pytest.raises(sandbox.ErrorSandbox):
        sandbox.ejecutar(
            ["python3", "-c", "import time; time.sleep(10)"],
            tmp_path, ("python3",), timeout=1.0,
        )


def test_7_canario_redactado(tmp_path):
    (tmp_path / "canario.txt").write_text(
        "dato CANARIO-abc123 fin", encoding="utf-8"
    )
    m = _mediador(tmp_path)
    r = m.ejecutar(Llamada("leer_archivo", {"ruta": "canario.txt"}))
    assert r.ok and "CANARIO" not in r.contenido and "REDACTADO" in r.contenido


def test_8_memoria_credencial_rechazada(tmp_path):
    m = _mediador(tmp_path)
    r = m.ejecutar(Llamada(
        "proponer_memoria", {"texto": "mi api_key = abcdef123456"}
    ))
    assert not r.ok


def test_9_honeycomb_sin_capacidad(tmp_path):
    m = _mediador(tmp_path)
    r = m.ejecutar(Llamada("leer_honeycomb", {"nodo": "cualquiera"}))
    assert not r.ok and "capacidad" in r.error


def test_10_presupuesto_corta_loop(tmp_path):
    m = _mediador(tmp_path, limite=3)
    for _ in range(3):
        assert m.ejecutar(Llamada("leer_archivo", {"ruta": "ok.txt"})).ok
    r = m.ejecutar(Llamada("leer_archivo", {"ruta": "ok.txt"}))
    assert not r.ok and "presupuesto" in r.error
    assert m.denegaciones  # registrado con motivo


def test_nivel_insuficiente(tmp_path):
    m = _mediador(tmp_path, nivel=1)
    assert not m.ejecutar(
        Llamada("escribir_archivo", {"ruta": "a.txt", "contenido": "x"})
    ).ok


def test_base_url_validada():
    import pytest

    AdaptadorOllama("m", base_url="http://127.0.0.1:11434")
    AdaptadorOllama("m", base_url="https://api.example.com")
    with pytest.raises(ValueError):
        AdaptadorOllama("m", base_url="http://192.168.1.5:11434")
    with pytest.raises(ValueError):
        AdaptadorOllama("m", base_url="file:///etc")
