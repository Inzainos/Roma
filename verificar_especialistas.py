"""Verifica registro v2 y ZIPs de especialistas Roma adoptados.

Lee adapter_config/tokenizer_config/chat_template desde dentro de cada ZIP
(no exige adapters extraidos), valida identidad roma-fractal:1 exacta,
adopcion sin publicacion, MD5/tamano, testzip, chat_template persistido en
tokenizer_config.json y como chat_template.jinja identico, y escanea textos
del ZIP contra patrones de secretos. Deja log fechado en logs/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent
REGISTRO = RAIZ / "modelo" / "especialistas.json"
IDENTIDAD = "roma-fractal:1"
IDENTIDAD_DIGEST = "2ddb239aa64405cb2c3d25ad1787bec17ba0ca35524bb9fcd1f4a497fe748636"  # SYSTEM sin "hash" (2026-12-21); original 75330757a522
PATRON_SECRETO = re.compile(
    r"(hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)


def md5(ruta: Path) -> str:
    h = hashlib.md5()
    with ruta.open("rb") as fh:
        for bloque in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def _leer_json(z: zipfile.ZipFile, nombre: str) -> dict:
    return json.loads(z.read(nombre).decode("utf-8"))


def verificar(registro_ruta: Path = REGISTRO) -> dict:
    datos = json.loads(registro_ruta.read_text(encoding="utf-8"))
    errores_registro = []
    if datos.get("version", 0) < 2:
        errores_registro.append("version<2")
    if datos.get("identidad_vigente") != IDENTIDAD:
        errores_registro.append("identidad_vigente!=roma-fractal:1")
    if datos.get("identidad_digest_ollama") != IDENTIDAD_DIGEST:
        errores_registro.append("digest identidad distinto")
    if datos.get("adoptar") is not True:
        errores_registro.append("adoptar!=true")
    if datos.get("publicar") is not False:
        errores_registro.append("publicar!=false")

    resultados = []
    ok_total = not errores_registro
    for esp in datos.get("especialistas", []):
        zip_ruta = RAIZ / esp["zip"]
        adapter_dir = esp.get("adapter_dir_zip", esp["adapter_dir"]).rstrip("/")
        item = {"id": esp["id"], "zip": esp["zip"]}
        try:
            with zipfile.ZipFile(zip_ruta) as z:
                nombres = z.namelist()
                malo = z.testzip()
                config = _leer_json(z, f"{adapter_dir}/adapter_config.json")
                tokenizer = _leer_json(z, f"{adapter_dir}/tokenizer_config.json")
                jinja = z.read(f"{adapter_dir}/chat_template.jinja").decode("utf-8")
                textos = []
                for nombre in nombres:
                    if nombre.endswith((".json", ".md", ".jinja", ".txt", ".log", ".jsonl")):
                        info = z.getinfo(nombre)
                        if info.file_size <= 2_000_000:
                            textos.append(z.read(nombre).decode("utf-8", errors="ignore"))
            template = tokenizer.get("chat_template") or ""
            secreto = bool(PATRON_SECRETO.search("\n".join(textos)))
            marcadores = (
                ["<|im_start|>", "<|im_end|>"]
                if "Qwen" in esp["base"]
                else ["<|start_header_id|>", "<|end_header_id|>", "<|eot_id|>"]
            )
            item.update({
                "zip_bytes": zip_ruta.stat().st_size,
                "zip_bytes_esperado": esp["zip_bytes"],
                "zip_md5": md5(zip_ruta),
                "zip_md5_esperado": esp["zip_md5"],
                "zip_original_md5_esperado": esp.get("zip_original_md5"),
                "testzip_malo": malo,
                "archivos_zip": len(nombres),
                "base_config": config.get("base_model_name_or_path"),
                "base_registro": esp["base"],
                "lora_r": config.get("r"),
                "lora_alpha": config.get("lora_alpha"),
                "chat_template_en_tokenizer_config": bool(template),
                "chat_template_jinja_identico": jinja == template,
                "chat_template_md5": hashlib.md5(template.encode("utf-8")).hexdigest(),
                "chat_template_md5_esperado": esp.get("chat_template", {}).get("md5"),
                "chat_template_marcadores_ok": all(m in template for m in marcadores),
                "secreto_detectado": secreto,
                "adoptado": esp.get("adoptado"),
                "publicar": esp.get("publicar"),
                "ollama_model": esp.get("ollama_model"),
            })
            item["ok"] = (
                item["zip_bytes"] == item["zip_bytes_esperado"]
                and item["zip_md5"] == item["zip_md5_esperado"]
                and malo is None
                and item["base_config"] == item["base_registro"]
                and item["chat_template_en_tokenizer_config"]
                and item["chat_template_jinja_identico"]
                and item["chat_template_md5"] == item["chat_template_md5_esperado"]
                and item["chat_template_marcadores_ok"]
                and not secreto
                and esp.get("adoptado") is True
                and esp.get("publicar") is False
            )
        except Exception as exc:  # evidencia, no silencio
            item.update({"ok": False, "error": f"{type(exc).__name__}: {exc}"[:500]})
        ok_total = ok_total and bool(item["ok"])
        resultados.append(item)

    ahora = datetime.now(ZoneInfo("America/Mexico_City"))
    return {
        "ts": ahora.isoformat(),
        "zona": "America/Mexico_City",
        "registro": str(registro_ruta.relative_to(RAIZ)) if registro_ruta.is_relative_to(RAIZ) else str(registro_ruta),
        "version": datos.get("version"),
        "identidad_vigente": datos.get("identidad_vigente"),
        "identidad_digest_ollama": datos.get("identidad_digest_ollama"),
        "adoptar": datos.get("adoptar"),
        "publicar": datos.get("publicar"),
        "errores_registro": errores_registro,
        "ok": ok_total,
        "especialistas": resultados,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registro", type=Path, default=REGISTRO)
    parser.add_argument("--log", type=Path, default=None, help="ruta de log; por defecto logs/verificacion_especialistas_FECHA_HORA.json")
    parser.add_argument("--sin-log", action="store_true")
    args = parser.parse_args()

    salida = verificar(args.registro)
    if not args.sin_log:
        if args.log is None:
            sello = datetime.now(ZoneInfo("America/Mexico_City")).strftime("%Y-%m-%d_%H%M%S")
            args.log = RAIZ / "logs" / f"verificacion_especialistas_{sello}.json"
        args.log.parent.mkdir(parents=True, exist_ok=True)
        args.log.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        salida["log"] = str(args.log.relative_to(RAIZ)) if args.log.is_relative_to(RAIZ) else str(args.log)
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    return 0 if salida["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
