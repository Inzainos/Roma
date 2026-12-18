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
    """Valida si un host (IP o nombre) es privado/loopback.
    
    NOTA: Esta función SOLO valida IPs literales y nombres reservados
    (.local, sin punto). Para hostnames normales (ej: db.internal),
    el DNS check DEBE hacerse en la capa de herramienta (_ip_privada
    en herramientas.py) que resuelve y verifica las IPs reales.
    
    Arquitectura: policy = reglas declarativas (dominios concedidos);
    herramienta = validación dinámica (DNS + IP).
    """
    if host in ("localhost",):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # No es IP literal: podría ser hostname. Política conservadora:
        # .local y nombres sin punto (single-label) se tratan como privados.
        # Hostnames normales (con punto) se dejan pasar; validación real en herramienta.
        return host.endswith(".local") or "." not in host
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved


def validar_url(url: str, politica: Politica) -> tuple[bool, str]:
    """Regla dura de red: https, dominio concedido, nada privado/loopback.
    
    Validación estática: esquema + dominio concedido + IP literal privada.
    Validación dinámica (DNS): delegada a herramienta _ip_privada().
    """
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


def validar_url_con_dns(url: str, politica: Politica, timeout: float = 5.0) -> tuple[bool, str]:
    """Valida URL + resuelve DNS y verifica que NO sea IP privada/loopback.
    
    Combina validar_url() + _ip_privada() de herramientas.py.
    Útil para validación completa en un solo paso (ej: antes de navegar).
    """
    ok, motivo = validar_url(url, politica)
    if not ok:
        return False, motivo
    # Importar aquí para evitar ciclo
    from .herramientas import _ip_privada
    host = (urlparse(url).hostname or "").lower()
    if _ip_privada(host, timeout=timeout):
        return False, f"host resuelve a IP privada/loopback: {host}"
    return True, "ok"
