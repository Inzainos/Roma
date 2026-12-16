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
    try:
        salida, _ = proceso.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proceso.pid, signal.SIGKILL)
        proceso.wait()
        raise ErrorSandbox(
            f"timeout {timeout}s: grupo de procesos terminado"
        ) from None
    truncado = len(salida) > limite_salida
    texto = salida[:limite_salida].decode("utf-8", errors="replace")
    if truncado:
        texto += (
            f"\n[... salida truncada: {len(salida)} bytes totales, "
            f"se entregaron {limite_salida}]"
        )
    return f"[exit {proceso.returncode}]\n{texto}"
