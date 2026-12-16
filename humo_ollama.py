"""Humo en vivo de la Pieza 1 contra Ollama.

Corre el loop completo contra un modelo local real: el modelo debe leer un
archivo con la herramienta leer_archivo y responder con su contenido.
Uso: python3 humo_ollama.py [modelo] [base_url]
Por defecto: qwen2.5-coder:7b en http://127.0.0.1:11434
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arnes.adaptador_ollama import AdaptadorOllama
from arnes.herramientas import esquemas_para_modelo, registro_herramientas
from arnes.loop import Loop, Presupuestos
from arnes.mediador_minimo import MediadorMinimo
from arnes.registro import RegistroCorrida


def main() -> int:
    modelo = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5-coder:7b"
    base_url = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:11434"
    raiz = Path(__file__).resolve().parent
    corrida_id = "humo-" + uuid.uuid4().hex[:8]
    registro = RegistroCorrida(raiz / "logs", corrida_id)
    registro_h = registro_herramientas(raiz)
    loop = Loop(
        AdaptadorOllama(modelo, base_url=base_url),
        MediadorMinimo(registro_h),
        presupuestos=Presupuestos(max_turnos=8, max_llamadas=8, max_segundos=600),
        registro=registro,
    )
    mensajes = [
        {
            "rol": "sistema",
            "contenido": (
                "Eres un agente del Arnés Fractal. Usa la herramienta "
                "leer_archivo cuando necesites el contenido de un archivo. "
                "Responde en español, breve y exacto."
            ),
        },
        {
            "rol": "usuario",
            "contenido": (
                "Lee el archivo README.md con la herramienta y dime, en una "
                "sola línea, cuál es el título del proyecto."
            ),
        },
    ]
    resultado = loop.correr(mensajes, esquemas_para_modelo(registro_h))
    print(f"corrida: {corrida_id}")
    print(f"cierre: {resultado.cierre.value} ({resultado.detalle})")
    print(f"turnos: {resultado.turnos}  llamadas: {resultado.llamadas}")
    print(
        f"tokens: entrada={resultado.tokens_entrada} "
        f"salida={resultado.tokens_salida}"
    )
    print(f"log: {registro.ruta}")
    print(f"respuesta final: {resultado.respuesta_final!r}")
    return 0 if resultado.cierre.value == "respuesta_final" else 1


if __name__ == "__main__":
    raise SystemExit(main())
