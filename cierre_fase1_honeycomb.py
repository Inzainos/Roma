"""Cierre fase 1 Roma: primera tarea con evidencia en Honeycomb.

Uso:
  .venv-crypto/bin/python cierre_fase1_honeycomb.py escribir
  .venv-crypto/bin/python cierre_fase1_honeycomb.py leer   (proceso nuevo)
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arnes.herramientas import registro_completo
from arnes.honeycomb import HoneycombRoma
from arnes.loop import Llamada
from arnes.mediador import Mediador
from arnes.politica import Politica

CLAVE = "tarea:primera-fase1"


def escribir() -> int:
    raiz = Path(__file__).resolve().parent
    registro = registro_completo(raiz, comandos_concedidos=("echo",))
    politica = Politica(agente="roma", tarea="primera-fase1", nivel_max=3)
    mediador = Mediador(registro, politica)
    resultado = mediador.ejecutar(Llamada("leer_archivo", {"ruta": "README.md"}))
    assert resultado.ok, resultado.error
    estado = {
        "tarea": "primera-fase1",
        "herramienta": "leer_archivo",
        "ok": True,
        "salida_sha256": hashlib.sha256(
            resultado.contenido.encode("utf-8")
        ).hexdigest(),
        "denegaciones": len(mediador.denegaciones),
    }
    panal = HoneycombRoma()
    evidencia = panal.guardar(CLAVE, estado, tipo="estado")
    memoria = panal.guardar(
        "memoria:roma-nace-en-honeycomb",
        {"hecho": "Roma guarda estado y memoria en Honeycomb Grid, "
                  "namespace roma, paquetes DMX1 con hash verificado."},
        tipo="memoria",
    )
    print(json.dumps({"estado": evidencia, "memoria": memoria}, indent=2))
    return 0


def leer() -> int:
    panal = HoneycombRoma()
    estado = panal.leer(CLAVE)
    memoria = panal.leer("memoria:roma-nace-en-honeycomb")
    print(json.dumps({"estado": estado, "memoria": memoria,
                      "claves": panal.claves()}, indent=2, ensure_ascii=False))
    assert estado["ok"] is True
    return 0


if __name__ == "__main__":
    comando = sys.argv[1] if len(sys.argv) > 1 else "escribir"
    raise SystemExit(escribir() if comando == "escribir" else leer())
