"""Pieza 3 — política de permisos L0–L5 del Arnés Fractal.

Especificación de Ciberseguridad 2026-12-16: permisos por agente y por
tarea, con vencimiento. El modelo propone, el mediador dispone; ninguna
política se negocia por prompt.
"""

from __future__ import annotations

import ipaddress
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse

# Niveles: L0 texto, L1 lectura jaula, L2 escritura efímera,
# L3 ejecución lista blanca, L4 red lista blanca, L5 acción externa (GO).
NIVEL_TEXTO = 0
NIVEL_LECTURA = 1
NIVEL_ESCRITURA = 2
NIVEL_EJECUCION = 3
NIVEL_RED = 4
NIVEL_EXTERNO = 5


@dataclass
class Politica:
    agente: str
    tarea: str
    nivel_max: int = NIVEL_LECTURA
    dominios_concedidos: tuple = ()
    comandos_concedidos: tuple = ()  # argv[0] permitidos en L3
    vence_en: float = 0.0  # epoch; 0 = sin vencimiento en esta corrida
    limite_llamadas: int = 50
    limite_salida_bytes: int = 32_768
    _llamadas: int = field(default=0, repr=False)

    def vigente(self) -> bool:
        return self.vence_en == 0.0 or time.time() < self.vence_en

    def registrar_llamada(self) -> bool:
        """True si aún hay presupuesto de llamadas; consume una."""
        if self._llamadas >= self.limite_llamadas:
            return False
        self._llamadas += 1
        return True


def _es_privado(host: str) -> bool:
    if host in ("localhost",):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host.endswith(".local") or "." not in host
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved


def validar_url(url: str, politica: Politica) -> tuple[bool, str]:
    """Regla dura de red: https, dominio concedido, nada privado/loopback."""
    try:
        partes = urlparse(url)
    except ValueError:
        return False, "URL malformada; denegado"
    if partes.scheme != "https":
        return False, f"esquema no permitido: {partes.scheme!r}; solo https"
    host = (partes.hostname or "").lower()
    if not host:
        return False, "URL sin host; denegado"
    if _es_privado(host):
        return False, f"host privado/loopback denegado por defecto: {host}"
    concedidos = {d.lower() for d in politica.dominios_concedidos}
    if host not in concedidos and not any(
        host.endswith("." + d) for d in concedidos
    ):
        return False, f"dominio no concedido para esta tarea: {host}"
    return True, "ok"
