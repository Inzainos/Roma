"""Reempaqueta adapters Roma con chat_template persistido.

Conserva el ZIP original y crea una version ``*-chat-template.zip`` junto a
el. Solo sustituye ``tokenizer_config.json`` y agrega/sustituye
``chat_template.jinja`` dentro del directorio del adapter; los pesos y el
resto de entradas se copian sin recomprimir con Info-ZIP (``zip``).

Fuentes de template:
- GSM8K/Qwen: ChatML Qwen ya presente en el ZIP GSM8K (se incrusta tambien
  en tokenizer_config.json; en Qwen7B es reconstruccion estandar Qwen).
- Llama: template Roma/Llama-3 reconstruido desde el formato de
  entrenamiento documentado (headers + <|eot_id|>); NO afirma ser el
  template Colab original ``propia_roma_llama3``, que sigue sin recuperarse.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

LLAMA_TEMPLATE = """{%- if messages[0]['role'] == 'system' %}
{{- '<|begin_of_text|><|start_header_id|>system<|end_header_id|>\\n\\n' + messages[0]['content'] + '<|eot_id|>' }}
{%- else %}
{{- '<|begin_of_text|>' }}
{%- endif %}
{%- for message in messages %}
{%- if message['role'] != 'system' %}
{{- '<|start_header_id|>' + message['role'] + '<|end_header_id|>\\n\\n' + message['content'] + '<|eot_id|>' }}
{%- endif %}
{%- endfor %}
{%- if add_generation_prompt %}
{{- '<|start_header_id|>assistant<|end_header_id|>\\n\\n' }}
{%- endif %}
"""

PAQUETES = [
    {
        "id": "gsm8k-qwen25-15b",
        "zip": "modelo/cuarentena/gsm8k-qwen25-15b-2026-12-20/proyectox-gsm8k-adapter.zip",
        "adapter_dir": "adapter-gsm8k/final",
        "template": "qwen",
        "fuente": "chat_template.jinja ya presente en el ZIP original GSM8K; incrustado tambien en tokenizer_config.json",
    },
    {
        "id": "roma-v2-qwen7b",
        "zip": "modelo/cuarentena/roma-v2-qwen7b-2026-12-20/roma-v2-qwen7b-adapter.zip",
        "adapter_dir": "adapter",
        "template": "qwen",
        "fuente": "ChatML estandar Qwen (mismo template del paquete GSM8K/Qwen2.5); reconstruido, no recuperado del ZIP original",
    },
    {
        "id": "roma-v2-llama31-8b",
        "zip": "modelo/cuarentena/roma-v2-llama31-8b-2026-12-20/roma-v2-llama31-8b-adapter.zip",
        "adapter_dir": "adapter",
        "template": "llama",
        "fuente": "reconstruido Roma/Llama-3 desde formato de entrenamiento documentado; no es el template Colab original propia_roma_llama3",
    },
]


def md5(ruta: Path) -> str:
    h = hashlib.md5()
    with ruta.open("rb") as fh:
        for bloque in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def template_qwen() -> str:
    origen = RAIZ / PAQUETES[0]["zip"]
    with zipfile.ZipFile(origen) as z:
        return z.read("adapter-gsm8k/final/chat_template.jinja").decode("utf-8")


def reempaquetar(paquete: dict, qwen_template: str) -> dict:
    original = RAIZ / paquete["zip"]
    destino = original.with_name(original.stem + "-chat-template.zip")
    template = qwen_template if paquete["template"] == "qwen" else LLAMA_TEMPLATE
    adapter_dir = paquete["adapter_dir"].rstrip("/")

    with zipfile.ZipFile(original) as z:
        config = json.loads(z.read(f"{adapter_dir}/tokenizer_config.json"))
    config["chat_template"] = template

    shutil.copyfile(original, destino)
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp) / adapter_dir
        staging.mkdir(parents=True)
        (staging / "tokenizer_config.json").write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (staging / "chat_template.jinja").write_text(template, encoding="utf-8")
        subprocess.run(
            [
                "zip", "-q", "-X", str(destino),
                f"{adapter_dir}/tokenizer_config.json",
                f"{adapter_dir}/chat_template.jinja",
            ],
            cwd=tmp,
            check=True,
        )

    with zipfile.ZipFile(destino) as z:
        malo = z.testzip()
        config_nuevo = json.loads(z.read(f"{adapter_dir}/tokenizer_config.json"))
        jinja = z.read(f"{adapter_dir}/chat_template.jinja").decode("utf-8")
    if malo is not None or config_nuevo.get("chat_template") != template or jinja != template:
        raise RuntimeError(f"reempaquetado invalido: {destino} testzip={malo}")

    return {
        "id": paquete["id"],
        "zip_original": paquete["zip"],
        "zip_original_bytes": original.stat().st_size,
        "zip_original_md5": md5(original),
        "zip": str(destino.relative_to(RAIZ)),
        "zip_bytes": destino.stat().st_size,
        "zip_md5": md5(destino),
        "chat_template_fuente": paquete["fuente"],
        "chat_template_md5": hashlib.md5(template.encode("utf-8")).hexdigest(),
        "chat_template_sha256": hashlib.sha256(template.encode("utf-8")).hexdigest(),
    }


def main() -> int:
    qwen = template_qwen()
    resultados = [reempaquetar(p, qwen) for p in PAQUETES]
    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
