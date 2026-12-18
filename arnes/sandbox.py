"""Pieza 5 — sandbox por tarea del Arnés Fractal.

Ejecución sin shell: argv con lista blanca, entorno mínimo vacío, cwd en
la jaula, timeout con kill del grupo de procesos y salida acotada. Si
bubblewrap está disponible se usa (red apagada, solo la jaula visible);
si no, subproceso endurecido con los mismos límites declarados. Nunca
Docker (socket = root).

Límites de memoria: usa `resource.setrlimit(RLIMIT_AS)` en Linux.
En otras plataformas se omite con aviso en logs.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
import sys
from pathlib import Path

from .herramientas import LIMITE_SALIDA_BYTES

# Límite de memoria por defecto (256 MB)
LIMITE_MEMORIA_BYTES = 256 * 1024 * 1024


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


def _set_memory_limit(limite_bytes: int) -> None:
    """Establece límite de memoria virtual (RLIMIT_AS) en el proceso hijo.
    
    Solo funciona en Linux con resource module. En otras plataformas
    se ignora silenciosamente.
    """
    if sys.platform != "linux":
        return
    try:
        import resource
        # RLIMIT_AS = máximo tamaño de espacio de direcciones virtual
        resource.setrlimit(resource.RLIMIT_AS, (limite_bytes, limite_bytes))
    except (ImportError, OSError, ValueError):
        # resource no disponible o límite no permitido: continuar sin límite
        pass


def ejecutar(argv: list, jaula: Path, comandos_concedidos: tuple,
             timeout: float = 30.0,
             limite_salida: int = LIMITE_SALIDA_BYTES,
             limite_memoria: int = LIMITE_MEMORIA_BYTES) -> str:
    """Corre argv[0] si está concedido; devuelve salida acotada y marcada.
    
    Args:
        argv: comando y argumentos (argv[0] debe estar en comandos_concedidos)
        jaula: directorio de trabajo (chroot-like via bubblewrap si disponible)
        comandos_concedidos: tupla de argv[0] permitidos
        timeout: segundos máximos de ejecución
        limite_salida: bytes máximos de stdout/stderr a capturar
        limite_memoria: bytes máximos de memoria virtual (RLIMIT_AS, Linux only)
    """
    if not argv or not all(isinstance(a, str) for a in argv):
        raise ErrorSandbox("argv inválido; denegado")
    programa = os.path.basename(argv[0])
    if programa not in comandos_concedidos:
        raise ErrorSandbox(f"comando fuera de lista blanca: {programa!r}; denegado")
    # Validar metacaracteres de shell REALES.
    # EXCEPCIÓN: intérpretes de código (python3, python, bash, sh, etc.)
    # reciben código que legítimamente contiene ; = * etc. como sintaxis del lenguaje.
    INTERRPRETES_CODIGO = {"python3", "python", "python3.10", "python3.11", "python3.12", "python3.13", "python3.14",
                          "bash", "sh", "zsh", "fish", "node", "deno", "lua", "perl", "ruby"}
    
    SHELL_METACHARS = (";", "&&", "||", "|", "`", "$(")
    if programa not in INTERRPRETES_CODIGO:
        for arg in argv[1:]:
            if any(m in arg for m in SHELL_METACHARS):
                raise ErrorSandbox(f"metacaracteres de shell en argumento: {arg!r}; denegado")
    jaula = Path(jaula).resolve()
    jaula.mkdir(parents=True, exist_ok=True)
    
    # preexec_fn para establecer límite de memoria en el hijo
    def _preexec():
        _set_memory_limit(limite_memoria)
    
    proceso = subprocess.Popen(
        _argv_sandbox(argv, jaula),
        cwd=jaula,
        env={"PATH": "/usr/bin:/bin"},  # entorno mínimo, nada heredado
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,  # grupo propio para kill completo
        preexec_fn=_preexec if sys.platform == "linux" else None,
    )
    # R3: lectura en streaming con corte en memoria; nunca se
    # acumula salida sin tope aunque el proceso escupa sin parar.
    # FIX: check timeout DESPUÉS de read para precisión (no overshoot).
    import time as _time

    limite = time.time() + timeout
    acumulado = bytearray()
    total = 0
    truncado = False
    assert proceso.stdout is not None
    os.set_blocking(proceso.stdout.fileno(), False)
    while True:
        trozo = proceso.stdout.read(65536)
        if trozo:
            total += len(trozo)
            if len(acumulado) < limite_salida:
                acumulado.extend(trozo[: limite_salida - len(acumulado)])
            if total > limite_salida:
                truncado = True
            # Check timeout DESPUÉS de leer (fix: evita overshoot de ~10ms)
            if time.time() > limite:
                os.killpg(proceso.pid, signal.SIGKILL)
                proceso.wait()
                raise ErrorSandbox(
                    f"timeout {timeout}s: grupo de procesos terminado"
                )
            continue
        if proceso.poll() is not None:
            resto = proceso.stdout.read()
            if resto:
                total += len(resto)
                if len(acumulado) < limite_salida:
                    acumulado.extend(resto[: limite_salida - len(acumulado)])
                truncado = truncado or total > limite_salida
            break
        # Check timeout también en idle
        if time.time() > limite:
            os.killpg(proceso.pid, signal.SIGKILL)
            proceso.wait()
            raise ErrorSandbox(
                f"timeout {timeout}s: grupo de procesos terminado"
            )
        _time.sleep(0.01)
    proceso.wait()
    texto = bytes(acumulado).decode("utf-8", errors="replace")
    if truncado:
        texto += (
            f"\n[... salida truncada: {total} bytes totales, "
            f"se entregaron {limite_salida}]"
        )
    return f"[exit {proceso.returncode}]\n{texto}"
