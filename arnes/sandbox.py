"""Pieza 5 — sandbox por tarea del Arnés Fractal.

Ejecución sin shell: argv con lista blanca, entorno mínimo vacío, cwd en
la jaula, timeout con kill del grupo de procesos y salida acotada. Si
bubblewrap está disponible se usa (red apagada, solo la jaula visible);
si no, subproceso endurecido con los mismos límites declarados. Nunca
Docker (socket = root).
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

LIMITE_SALIDA_BYTES = 32_768


class ErrorSandbox(Exception):
    pass


_BWRAP_OK = None


def _bwrap_funciona() -> bool:
    """bubblewrap puede existir y no poder montar (contenedor): probar una vez."""
    global _BWRAP_OK
    if _BWRAP_OK is None:
        bwrap = shutil.which("bwrap")
        if not bwrap:
            _BWRAP_OK = False
        else:
            prueba = subprocess.run(
                [bwrap, "--unshare-all", "--ro-bind", "/usr", "/usr",
                 "--proc", "/proc", "--", "/usr/bin/true"],
                capture_output=True, timeout=10,
            )
            _BWRAP_OK = prueba.returncode == 0
    return _BWRAP_OK


def _argv_sandbox(argv: list, jaula: Path) -> list:
    bwrap = shutil.which("bwrap")
    if not bwrap or not _bwrap_funciona():
        return list(argv)
    return [
        bwrap,
        "--unshare-all",          # red, pid, ipc, uts, cgroup apagados
        "--die-with-parent",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/lib64", "/lib64",
        "--ro-bind", "/bin", "/bin",
        "--proc", "/proc",
        "--dev", "/dev",
        "--bind", str(jaula), str(jaula),
        "--chdir", str(jaula),
        "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--",
    ] + list(argv)


def ejecutar(argv: list, jaula: Path, comandos_concedidos: tuple,
             timeout: float = 30.0,
             limite_salida: int = LIMITE_SALIDA_BYTES) -> str:
    """Corre argv[0] si está concedido; devuelve salida acotada y marcada."""
    if not argv or not all(isinstance(a, str) for a in argv):
        raise ErrorSandbox("argv inválido; denegado")
    programa = os.path.basename(argv[0])
    if programa not in comandos_concedidos:
        raise ErrorSandbox(f"comando fuera de lista blanca: {programa!r}; denegado")
    if any(c in " ".join(argv) for c in (";", "&&", "||", "|", "`", "$(")):
        raise ErrorSandbox("metacaracteres de shell en argumento; denegado")
    jaula = Path(jaula).resolve()
    jaula.mkdir(parents=True, exist_ok=True)
    proceso = subprocess.Popen(
        _argv_sandbox(argv, jaula),
        cwd=jaula,
        env={"PATH": "/usr/bin:/bin"},  # entorno mínimo, nada heredado
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,  # grupo propio para kill completo
    )
    # R3: lectura en streaming con corte en memoria; nunca se
    # acumula salida sin tope aunque el proceso escupa sin parar.
    import time as _time

    limite = time.time() + timeout
    acumulado = bytearray()
    total = 0
    truncado = False
    assert proceso.stdout is not None
    os.set_blocking(proceso.stdout.fileno(), False)
    while True:
        if time.time() > limite:
            os.killpg(proceso.pid, signal.SIGKILL)
            proceso.wait()
            raise ErrorSandbox(
                f"timeout {timeout}s: grupo de procesos terminado"
            )
        trozo = proceso.stdout.read(65536)
        if trozo:
            total += len(trozo)
            if len(acumulado) < limite_salida:
                acumulado.extend(trozo[: limite_salida - len(acumulado)])
            if total > limite_salida:
                truncado = True
            continue
        if proceso.poll() is not None:
            resto = proceso.stdout.read()
            if resto:
                total += len(resto)
                if len(acumulado) < limite_salida:
                    acumulado.extend(resto[: limite_salida - len(acumulado)])
                truncado = truncado or total > limite_salida
            break
        _time.sleep(0.01)
    proceso.wait()
    texto = bytes(acumulado).decode("utf-8", errors="replace")
    if truncado:
        texto += (
            f"\n[... salida truncada: {total} bytes totales, "
            f"se entregaron {limite_salida}]"
        )
    return f"[exit {proceso.returncode}]\n{texto}"
