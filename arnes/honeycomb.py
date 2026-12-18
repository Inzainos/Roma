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
import importlib.util
import json
import os
from pathlib import Path


class ErrorHoneycomb(Exception):
    pass


def _dir_panal() -> Path:
    ruta = os.environ.get("ROMA_HONEYCOMB_DIR", "~/workspace/deamonx")
    return Path(ruta).expanduser()


def _cargar_modulo_honeycomb(ruta_modulo: Path, nombre: str):
    """Carga un módulo desde ruta sin modificar sys.path."""
    spec = importlib.util.spec_from_file_location(nombre, ruta_modulo)
    if spec is None or spec.loader is None:
        raise ErrorHoneycomb(f"No se pudo cargar {nombre} desde {ruta_modulo}")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class HoneycombRoma:
    """Cliente del namespace Roma en el panal Honeycomb."""

    def __init__(self, dir_panal: Path | None = None):
        self.dir_panal = Path(dir_panal) if dir_panal else _dir_panal()
        # Verificar estructura mínima de Honeycomb
        if not (self.dir_panal / "cifrado_bloque.py").exists() or \
           not (self.dir_panal / "servicio_panal.py").exists():
            raise ErrorHoneycomb(
                f"Honeycomb incompleto en {self.dir_panal}; "
                "Roma no guarda estado sin su base (falta cifrado_bloque.py o servicio_panal.py)"
            )
        # Cargar módulos sin modificar sys.path
        cf = _cargar_modulo_honeycomb(self.dir_panal / "cifrado_bloque.py", "cifrado_bloque")
        sp = _cargar_modulo_honeycomb(self.dir_panal / "servicio_panal.py", "servicio_panal")
        AlmacenSemillas = cf.AlmacenSemillas
        BloqueCifrador = cf.BloqueCifrador
        resolver_llave_maestra = sp.resolver_llave_maestra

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


class HoneycombHTTP:
    """Cliente Roma por contrato HTTP /roma/* con auth del llamante.

    Token en archivo 0600 (ROMA_TOKEN_FILE, por defecto el del panal
    en la Kali); viaja solo en el header X-Roma-Token por loopback,
    nunca en logs ni en el contenido depositado.
    
    Cachea token y usa keep-alive HTTP para eficiencia.
    """

    _token_cache: str | None = None
    _token_path_cache: str | None = None

    def __init__(self, base: str = "http://127.0.0.1:8765",
                 ruta_token: str | None = None):
        self.base = base.rstrip("/")
        ruta = ruta_token or os.environ.get(
            "ROMA_TOKEN_FILE", "/home/deamon/.config/deamonx/roma-token"
        )
        # Cachear token a nivel clase para evitar lecturas repetidas
        if HoneycombHTTP._token_cache is None or HoneycombHTTP._token_path_cache != ruta:
            HoneycombHTTP._token_cache = Path(ruta).read_text(encoding="utf-8").strip()
            HoneycombHTTP._token_path_cache = ruta
        self._token = HoneycombHTTP._token_cache
        if not self._token:
            raise ErrorHoneycomb("token Roma vacío; no se llama sin auth")
        # Opener con keep-alive para reutilizar conexiones
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPHandler(),
            urllib.request.HTTPSHandler(),
        )

    def _post(self, ruta: str, cuerpo: dict) -> tuple:
        import urllib.request
        import urllib.error

        req = urllib.request.Request(
            self.base + ruta,
            data=json.dumps(cuerpo).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "X-Roma-Token": self._token},
        )
        try:
            with self._opener.open(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def depositar(self, clave: str, objeto, tipo: str = "estado") -> dict:
        contenido = json.dumps(objeto, ensure_ascii=False, sort_keys=True)
        codigo, cuerpo = self._post(
            "/roma/depositar",
            {"contenido": contenido, "tipo": tipo, "clave": clave},
        )
        if codigo != 201:
            raise ErrorHoneycomb(f"depositar {clave}: HTTP {codigo} {cuerpo}")
        return cuerpo

    def servir(self, id_hex: str):
        codigo, cuerpo = self._post("/roma/servir", {"id": id_hex})
        if codigo != 200:
            raise ErrorHoneycomb(f"servir {id_hex}: HTTP {codigo} {cuerpo}")
        return json.loads(cuerpo["contenido"])
