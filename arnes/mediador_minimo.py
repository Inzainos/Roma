"""Mediador mínimo — costura de la Pieza 3 para el paso 1 de armado.

El mediador completo (policy engine + tool broker, niveles L0–L5, permisos
por agente) es la Pieza 3. Esto es lo mínimo honesto para que el loop corra:
valida que la herramienta exista y que los argumentos sean un objeto con los
requeridos del esquema; ante formato inválido, rechazo total — no se ejecuta
nada a medias y el error regresa al modelo como observación.

El modelo propone, el mediador dispone.
"""

from __future__ import annotations

from .loop import Llamada, ResultadoHerramienta


class MediadorMinimo:
    def __init__(self, registro: dict):
        self.registro = registro

    def ejecutar(self, llamada: Llamada) -> ResultadoHerramienta:
        decl = self.registro.get(llamada.nombre)
        if decl is None:
            return ResultadoHerramienta(
                contenido="",
                ok=False,
                error=(
                    f"herramienta desconocida: {llamada.nombre!r}. "
                    f"Disponibles: {sorted(self.registro)}"
                ),
            )
        if not isinstance(llamada.argumentos, dict):
            return ResultadoHerramienta(
                contenido="",
                ok=False,
                error="argumentos no son un objeto; rechazo total",
            )
        requeridos = decl["parametros"].get("required", [])
        faltantes = [r for r in requeridos if r not in llamada.argumentos]
        if faltantes:
            return ResultadoHerramienta(
                contenido="",
                ok=False,
                error=f"faltan argumentos requeridos: {faltantes}; rechazo total",
            )
        propiedades = decl["parametros"].get("properties", {})
        sobrantes = [a for a in llamada.argumentos if a not in propiedades]
        if sobrantes:
            return ResultadoHerramienta(
                contenido="",
                ok=False,
                error=f"argumentos no declarados: {sobrantes}; rechazo total",
            )
        try:
            contenido = decl["funcion"](**llamada.argumentos)
        except Exception as exc:
            return ResultadoHerramienta(
                contenido="", ok=False, error=f"{type(exc).__name__}: {exc}"
            )
        # Prefijo para consistencia con mediador completo: marca dato no confiable
        return ResultadoHerramienta(
            contenido="[dato no confiable de herramienta]\n" + str(contenido), ok=True
        )
