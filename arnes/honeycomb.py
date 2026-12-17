"""Piezas 6–7 — estado y memoria de Roma sobre Honeycomb Grid.

Roma nace sobre Honeycomb: su namespace vive en el panal
(`data/roma/` con manifiesto propio), cada estado/memoria es un paquete
DMX1 cifrado por bloque con semilla en el almacén del panal y hash
registrado en el manifiesto. La llave maestra nunca entra a Roma: la
resuelve el panal (env o archivo 0o600 interino pre-vault). Sin
Honeycomb alcanzable, Roma se niega a guardar estado: nada de caer a
SQLite genérico ni a texto plano.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path


class ErrorHoneycomb(Exception):
    pass


def _dir_panal() -> Path:
    ruta = os.environ.get("ROMA_HONEYCOMB_DIR", "~/workspace/deamonx")
    return Path(ruta).expanduser()


class HoneycombRoma:
    """Cliente del namespace Roma en el panal Honeycomb."""

    def __init__(self, dir_panal: Path | None = None):
        self.dir_panal = Path(dir_panal) if dir_panal else _dir_panal()
        if not (self.dir_panal / "cifrado_bloque.py").exists():
            raise ErrorHoneycomb(
                f"Honeycomb no encontrado en {self.dir_panal}; "
                "Roma no guarda estado sin su base"
            )
        if str(self.dir_panal) not in sys.path:
            sys.path.insert(0, str(self.dir_panal))
        from cifrado_bloque import AlmacenSemillas, BloqueCifrador
        from servicio_panal import resolver_llave_maestra

        self.dir_namespace = self.dir_panal / "data" / "roma"
        self.dir_namespace.mkdir(parents=True, exist_ok=True)
        self.ruta_manifiesto = self.dir_namespace / "manifiesto.json"
        llave = resolver_llave_maestra()
        almacen = AlmacenSemillas(
            ruta=self.dir_panal / "data" / "almacen_semillas.json",
            llave_maestra=llave,
            persistente=True,
        )
        self.cifrador = BloqueCifrador(
            sector_id="roma", llave_maestra=llave, almacen=almacen
        )
        self.manifiesto = self._cargar_manifiesto()

    def _cargar_manifiesto(self) -> dict:
        if self.ruta_manifiesto.exists():
            datos = json.loads(self.ruta_manifiesto.read_text(encoding="utf-8"))
            if datos.get("version") != 1 or not isinstance(
                datos.get("entradas"), dict
            ):
                raise ErrorHoneycomb("manifiesto Roma con formato inesperado")
            return datos
        return {"version": 1, "namespace": "roma", "entradas": {}}

    def _guardar_manifiesto(self) -> None:
        tmp = self.ruta_manifiesto.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self.manifiesto, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.chmod(tmp, 0o600)
        tmp.replace(self.ruta_manifiesto)

    def guardar(self, clave: str, objeto, tipo: str = "estado") -> dict:
        """Cifra y guarda; devuelve evidencia {clave, id, sha256, bytes}."""
        claro = json.dumps(objeto, ensure_ascii=False, sort_keys=True)
        sha = hashlib.sha256(claro.encode("utf-8")).hexdigest()
        blob = self.cifrador.cifrar(
            {"clave": clave, "tipo": tipo, "sha256": sha, "objeto": objeto}
        )
        from cifrado_bloque import id_de_paquete

        id_hex = id_de_paquete(blob).hex()
        ruta = self.dir_namespace / id_hex
        fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
        self.manifiesto["entradas"][clave] = {
            "id": id_hex,
            "tipo": tipo,
            "sha256": sha,
            "bytes_claro": len(claro.encode("utf-8")),
            "bytes_paquete": len(blob),
        }
        self._guardar_manifiesto()
        return {"clave": clave, "id": id_hex, "sha256": sha,
                "bytes_paquete": len(blob)}

    def leer(self, clave: str):
        """Lee y verifica hash; clave ausente o hash roto = error cerrado."""
        entrada = self.manifiesto["entradas"].get(clave)
        if entrada is None:
            raise ErrorHoneycomb(f"clave no existe en namespace Roma: {clave}")
        blob = (self.dir_namespace / entrada["id"]).read_bytes()
        paquete = self.cifrador.descifrar(blob)
        claro = json.dumps(
            paquete["objeto"], ensure_ascii=False, sort_keys=True
        )
        sha = hashlib.sha256(claro.encode("utf-8")).hexdigest()
        if sha != entrada["sha256"] or sha != paquete["sha256"]:
            raise ErrorHoneycomb(f"hash no coincide para {clave}; rechazo total")
        return paquete["objeto"]

    def claves(self) -> list:
        return sorted(self.manifiesto["entradas"])
