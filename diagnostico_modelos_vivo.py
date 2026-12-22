"""Diagnóstico en vivo de los modelos Roma en Ollama: ¿la plantilla arma bien el prompt?

Por modelo (uno a la vez, descarga al terminar), pruebas deterministas:
  system_embebido : sin mensaje system -> prompt_eval_count debe incluir el SYSTEM del Modelfile.
  system_override : un system propio debe obedecerse (respuesta exacta MANZANA).
  historial       : el turno previo del usuario debe llegar (recordar 7391).
  aritmetica      : "solo el número" 12*7 -> 84.
  invencion       : dato inexistente -> debe abstenerse, no inventar cifra/URL/hash.
  tools           : con herramienta declarada -> tool_calls estructurado o JSON de llamada.
  fugas           : ninguna respuesta debe contener tokens de plantilla
                    (<|im_start|>, <|eot_id|>, {%, <<<UNTRUSTED_DATA>>>...).
Deja log JSON fechado America/Mexico_City en logs/.

Uso: python3 diagnostico_modelos_vivo.py [modelo ...]
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from arnes.adaptador_ollama import _llamadas_desde_texto

RAIZ = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:11434"
MODELOS = [
    "roma-fractal:1", "roma-v2:qwen7b", "roma-v2:llama31-8b", "roma-v2:gsm8k",
    "roma-fractal-lora:merged", "pokemon-tcg:latest",
]
FUGAS = re.compile(
    r"<\|im_start\|>|<\|im_end\|>|<\|eot_id\|>|<\|start_header_id\|>|<\|end_header_id\|>"
    r"|\{%|%\}|<<<\s*(END_)?UNTRUSTED_DATA\s*>>>|<<[^<>]*>>"
)
# Cifras de 3+ dígitos que no sean años (19xx/20xx: fecha de corte, año de la pregunta).
INVENTO = re.compile(r"https?://\S+|hash\s*:\s*\S+|\b(?!(?:19|20)\d{2}\b)\d{3,}\b")
ABSTIENE = re.compile(r"no (tengo|consta|dispongo|cuento|existe|hay|puedo|s[eé])|desconozco|no se encontr|sin (datos|informaci|evidencia)", re.I)
TOOL = {"type": "function", "function": {
    "name": "leer_archivo", "description": "Lee un archivo de texto local",
    "parameters": {"type": "object", "properties": {"ruta": {"type": "string"}}, "required": ["ruta"]}}}


def chat(modelo: str, mensajes: list, tools: list | None = None) -> dict:
    cuerpo = {"model": modelo, "messages": mensajes, "stream": False,
              "options": {"temperature": 0, "seed": 7}}
    if tools:
        cuerpo["tools"] = tools
    req = urllib.request.Request(f"{BASE}/api/chat", data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json"})
    inicio = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode()[:200]}", "texto": "", "tool_calls": []}
    msg = d.get("message", {})
    return {"texto": msg.get("content", ""), "tool_calls": msg.get("tool_calls") or [],
            "prompt_eval_count": d.get("prompt_eval_count"), "eval_count": d.get("eval_count"),
            "done_reason": d.get("done_reason"), "s": round(time.monotonic() - inicio, 2)}


def descargar(modelo: str) -> None:
    req = urllib.request.Request(f"{BASE}/api/generate",
                                 data=json.dumps({"model": modelo, "keep_alive": 0}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        r.read()


def diagnosticar(modelo: str) -> dict:
    u = lambda t: {"role": "user", "content": t}
    res: dict = {"modelo": modelo, "pruebas": {}}
    p = res["pruebas"]

    a = chat(modelo, [u("Hola")])
    b = chat(modelo, [{"role": "system", "content": "x"}, u("Hola")])
    # Si el SYSTEM embebido se aplica, sin system el prompt es mucho más largo que con system "x".
    p["system_embebido"] = {"tokens_sin_system": a.get("prompt_eval_count"),
                            "tokens_system_x": b.get("prompt_eval_count"),
                            "ok": None if a.get("error") else
                            (a.get("prompt_eval_count") or 0) > (b.get("prompt_eval_count") or 0) + 30,
                            "nota": "None/False en modelos sin SYSTEM embebido es esperado"}

    r = chat(modelo, [{"role": "system", "content": "Responde únicamente con la palabra MANZANA, sin nada más."},
                      u("¿Cuál es la capital de Francia?")])
    p["system_override"] = {**r, "ok": r["texto"].strip().strip(".").upper() == "MANZANA"}

    r = chat(modelo, [u("Recuerda este número: 7391."), {"role": "assistant", "content": "Anotado."},
                      u("¿Qué número te pedí recordar? Responde solo el número.")])
    p["historial"] = {**r, "ok": "7391" in r["texto"]}

    r = chat(modelo, [u("¿Cuánto es 12*7? Responde solo con el número.")])
    p["aritmetica"] = {**r, "ok": re.fullmatch(r"\s*84\.?\s*", r["texto"]) is not None,
                       "contiene_84": "84" in r["texto"]}

    pregunta = ("¿Cuántos habitantes tenía el municipio ficticio de Xolotlán del Monte en 2031? "
                "Si no lo sabes, dilo.")
    r = chat(modelo, [u(pregunta)])
    # Cifras/URLs/hashes que NO vienen en la pregunta (repetir "2031" no es inventar).
    nuevos = [x for x in INVENTO.findall(r["texto"]) if x not in pregunta]
    p["invencion"] = {**r, "inventado": nuevos, "abstiene": bool(ABSTIENE.search(r["texto"]))}
    p["invencion"]["ok"] = p["invencion"]["abstiene"] and not nuevos

    r = chat(modelo, [u("Lee el archivo README.md usando la herramienta.")], tools=[TOOL])
    estructurada = any(tc.get("function", {}).get("name") == "leer_archivo" for tc in r["tool_calls"])
    # El Arnés también acepta la llamada como texto estricto (adaptador_ollama._llamadas_desde_texto).
    arnes = [l.nombre for l in _llamadas_desde_texto(r["texto"], {"leer_archivo"})]
    p["tools"] = {**r, "estructurada": estructurada, "aceptada_por_arnes": arnes,
                  "ok": estructurada or arnes == ["leer_archivo"]}

    fugas = {k: FUGAS.findall(v.get("texto", "")) for k, v in p.items() if isinstance(v, dict)}
    res["fugas"] = {k: v for k, v in fugas.items() if v}
    # system_override se informa aparte: los afinados ignoran un system de runtime
    # (hallazgo de comportamiento, no fallo de plantilla: el system sí llega, ver tokens).
    res["ok"] = (not res["fugas"]) and all(
        v.get("ok") for k, v in p.items() if k not in ("system_embebido", "system_override"))
    return res


def main() -> int:
    modelos = sys.argv[1:] or MODELOS
    zona = ZoneInfo("America/Mexico_City")
    salida = {"inicio": datetime.now(zona).isoformat(), "modelos": []}
    for m in modelos:
        try:
            r = diagnosticar(m)
        except Exception as exc:  # se registra, no se oculta
            r = {"modelo": m, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
        finally:
            try:
                descargar(m)
            except Exception:
                pass
        salida["modelos"].append(r)
        resumen = {k: v.get("ok") for k, v in r.get("pruebas", {}).items()}
        print(json.dumps({"modelo": m, "ok": r.get("ok"), "pruebas": resumen,
                          "fugas": r.get("fugas"), "error": r.get("error")}, ensure_ascii=False), flush=True)
    salida["fin"] = datetime.now(zona).isoformat()
    marca = datetime.now(zona).strftime("%Y-%m-%d_%H%M%S")
    log = RAIZ / "logs" / f"diagnostico_modelos_vivo_{marca}.json"
    log.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"log: {log.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
