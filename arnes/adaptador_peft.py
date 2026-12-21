"""Adaptador PEFT local para especialistas Roma en cuarentena.

Importa torch/transformers/peft solo al cargar. Sin esas dependencias el
router cae a la identidad vigente (roma-v2:qwen7b desde 2026-12-21).
Tokens gated solo desde entorno HF_TOKEN; nunca se imprimen ni se
registran.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from .loop import RespuestaModelo


class ErrorAdaptadorPEFT(Exception):
    pass


class AdaptadorPEFT:
    def __init__(
        self,
        base: str,
        adapter_dir: Path,
        max_new_tokens: int = 256,
        temperatura: float = 0.0,
        cuantizacion: str | None = None,
        sistema: str = (
            "Eres un especialista en cuarentena dentro de Roma. "
            "No sustituyes la identidad vigente (roma-v2:qwen7b). Responde en "
            "espanol mexicano, con precision y sin inventar datos."
        ),
    ):
        self.base = base
        self.adapter_dir = Path(adapter_dir)
        if cuantizacion not in {None, "nf4", "8bit"}:
            raise ValueError(f"cuantizacion no permitida: {cuantizacion}")
        self.max_new_tokens = max_new_tokens
        self.temperatura = temperatura
        # nf4/8bit via bitsandbytes: necesario en GPU chica (Kali 4 GB
        # con identidad cargada). None = fp16/fp32 segun dispositivo.
        self.cuantizacion = cuantizacion
        self.sistema = sistema
        self._modelo = None
        self._tokenizer = None
        self._torch = None
        self.ultima_latencia_s = 0.0
        self.ultimos_tokens_entrada = 0
        self.ultimos_tokens_salida = 0

    def _cargar(self):
        if self._modelo is not None:
            return
        if not (self.adapter_dir / "adapter_config.json").exists():
            raise ErrorAdaptadorPEFT(f"adapter no encontrado: {self.adapter_dir}")
        try:
            import torch
            from peft import PeftModel
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except Exception as exc:
            raise ErrorAdaptadorPEFT(
                f"runtime PEFT no disponible: {type(exc).__name__}: {exc}"
            ) from exc

        token = os.environ.get("HF_TOKEN") or None
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        kwargs = {"dtype": dtype, "token": token}
        if torch.cuda.is_available():
            kwargs["device_map"] = "auto"
            if self.cuantizacion:
                from transformers import BitsAndBytesConfig

                if self.cuantizacion == "nf4":
                    kwargs["quantization_config"] = BitsAndBytesConfig(
                        load_in_4bit=True,
                        bnb_4bit_quant_type="nf4",
                        bnb_4bit_use_double_quant=True,
                        bnb_4bit_compute_dtype=torch.float16,
                    )
                else:
                    kwargs["quantization_config"] = BitsAndBytesConfig(
                        load_in_8bit=True
                    )
        try:
            tokenizer = AutoTokenizer.from_pretrained(
                str(self.adapter_dir), token=token, trust_remote_code=False
            )
            base = AutoModelForCausalLM.from_pretrained(
                self.base, trust_remote_code=False, **kwargs
            )
            modelo = PeftModel.from_pretrained(
                base, str(self.adapter_dir), token=token
            )
        except Exception as exc:
            raise ErrorAdaptadorPEFT(
                f"no se pudo cargar {self.base} + adapter: "
                f"{type(exc).__name__}: {str(exc)[:300]}"
            ) from exc
        modelo.eval()
        self._torch = torch
        self._tokenizer = tokenizer
        self._modelo = modelo

    def enviar(self, mensajes: list[dict], herramientas: list[dict]) -> RespuestaModelo:
        # Los especialistas no ejecutan herramientas: si el loop pide tools,
        # el router debe usar identidad/mediador. Aqui se rechaza explicito.
        if herramientas:
            raise ErrorAdaptadorPEFT("especialista PEFT no acepta herramientas")
        self._cargar()
        roles = {"sistema": "system", "usuario": "user", "asistente": "assistant"}
        chat = [{"role": "system", "content": self.sistema}]
        for mensaje in mensajes:
            rol = roles.get(mensaje.get("rol", "usuario"), "user")
            if rol == "system":
                continue
            chat.append({"role": rol, "content": str(mensaje.get("contenido", ""))})

        tokenizer = self._tokenizer
        if getattr(tokenizer, "chat_template", None):
            texto = tokenizer.apply_chat_template(
                chat, tokenize=False, add_generation_prompt=True
            )
        else:
            texto = "\n".join(
                f"{m['role']}: {m['content']}" for m in chat
            ) + "\nassistant:"
        entradas = tokenizer(texto, return_tensors="pt")
        dispositivo = next(self._modelo.parameters()).device
        entradas = {k: v.to(dispositivo) for k, v in entradas.items()}
        inicio = time.monotonic()
        with self._torch.no_grad():
            salida = self._modelo.generate(
                **entradas,
                max_new_tokens=self.max_new_tokens,
                do_sample=self.temperatura > 0,
                temperature=self.temperatura if self.temperatura > 0 else None,
                pad_token_id=tokenizer.eos_token_id,
            )
        self.ultima_latencia_s = time.monotonic() - inicio
        nuevos = salida[0][entradas["input_ids"].shape[1]:]
        self.ultimos_tokens_entrada = int(entradas["input_ids"].shape[1])
        self.ultimos_tokens_salida = int(nuevos.shape[0])
        return RespuestaModelo(
            texto=tokenizer.decode(nuevos, skip_special_tokens=True).strip(),
            llamadas=[],
            tokens_entrada=self.ultimos_tokens_entrada,
            tokens_salida=self.ultimos_tokens_salida,
        )
