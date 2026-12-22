#!/usr/bin/env python3
"""QLoRA fine-tune para especialistas Roma (Task 1 del plan de entrenamiento).

Corregido 2026-12-21 (docs/superpowers/plans/2026-12-22-plan-entrenamiento-roma.md):
- Pérdida SOLO sobre la respuesta del asistente (system/user/prompt = -100);
  antes se entrenaba sobre todo el texto, incluido el system y lo inyectado.
- El relleno se enmascara por posición, no por id: con pad = eos el colador
  anterior (DataCollatorForLanguageModeling) borraba el EOS de las etiquetas
  y el modelo no aprendía a parar (síntoma medido 2026-12-19).
- Ya no redefine `load_dataset` (se llamaba a sí misma y tronaba).
- `eval_strategy` (transformers >= 4.41) en vez de `evaluation_strategy`.
- Defaults del plan: r=32, alpha=64, lr=1e-4, 2 épocas (r=64/alpha=128
  sobreajustó en v1). `--seeds 13,42,1234` entrena una corrida por semilla
  en `<output>/seed-<n>`; la semilla se elige por dev_v3, nunca por el banco.
- torch/transformers/peft/datasets se importan dentro de main: las piezas
  puras se prueban sin GPU (tests/test_train_lora.py).

Requisitos (Colab T4 / Kaggle): pip install bitsandbytes peft accelerate transformers datasets

Uso:
  python train_lora.py --model Qwen/Qwen2.5-Coder-7B-Instruct \\
      --data ./finetune_dataset_v5 --output ./roma-v3-qwen7b --seeds 13,42,1234
"""

from __future__ import annotations

import argparse
import os

IGNORAR = -100


def _lista_semillas(texto: str) -> list[int]:
    try:
        semillas = [int(s) for s in texto.split(",") if s.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"semillas inválidas: {texto!r}") from exc
    if not semillas:
        raise argparse.ArgumentTypeError("se requiere al menos una semilla")
    return semillas


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="QLoRA fine-tune para Roma")
    p.add_argument("--model", default="Qwen/Qwen2.5-Coder-7B-Instruct", help="Modelo base (HF Hub o local)")
    p.add_argument("--data", default="./finetune_dataset_v5", help="Directorio con train.jsonl y val.jsonl")
    p.add_argument("--output", default="./roma-v3-lora", help="Directorio base de salida")
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--batch", type=int, default=1, help="Batch size por GPU")
    p.add_argument("--grad_accum", type=int, default=16)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--max_seq", type=int, default=2048)
    p.add_argument("--lora_r", type=int, default=32)
    p.add_argument("--lora_alpha", type=int, default=64)
    p.add_argument("--lora_dropout", type=float, default=0.05)
    p.add_argument("--bf16", action="store_true", help="bfloat16 (GPU Ampere+); T4 usa fp16")
    p.add_argument("--gradient_checkpointing", action="store_true")
    p.add_argument("--logging_steps", type=int, default=10)
    p.add_argument("--save_steps", type=int, default=200)
    p.add_argument("--eval_steps", type=int, default=200)
    p.add_argument("--warmup_ratio", type=float, default=0.03)
    p.add_argument("--seeds", type=_lista_semillas, default=[42], help="p. ej. 13,42,1234")
    return p.parse_args(argv)


def salida_por_semilla(output: str, seed: int) -> str:
    return os.path.join(output, f"seed-{seed}")


def etiquetas_solo_respuesta(ids: list[int], inicio_respuesta: int) -> list[int]:
    """Copia de ids con IGNORAR antes de `inicio_respuesta` (prompt sin pérdida)."""
    corte = max(0, min(inicio_respuesta, len(ids)))
    return [IGNORAR] * corte + list(ids[corte:])


def tokenizar_ejemplo(tokenizer, msgs: list[dict], max_seq: int) -> dict:
    """input_ids/attention_mask/labels de un ejemplo de chat.

    El prefijo (todo menos la respuesta, con el arranque de turno del asistente)
    debe ser prefijo exacto del texto completo tokenizado; si la plantilla no lo
    garantiza se falla en voz alta en vez de enmascarar mal.
    """
    if not msgs or msgs[-1].get("role") != "assistant":
        raise ValueError("el último mensaje debe ser del asistente")
    texto_prefijo = tokenizer.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    texto_completo = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
    prefijo = tokenizer(texto_prefijo, add_special_tokens=False)["input_ids"]
    completo = tokenizer(texto_completo, add_special_tokens=False)["input_ids"]
    if completo[:len(prefijo)] != prefijo:
        raise ValueError("la plantilla de chat no produce el prompt como prefijo del ejemplo completo")
    ids = completo[:max_seq]
    return {"input_ids": ids, "attention_mask": [1] * len(ids),
            "labels": etiquetas_solo_respuesta(ids, len(prefijo))}


def rellenar(lote: list[dict], pad_id: int) -> dict:
    """Rellena a la derecha; el relleno se ignora por POSICIÓN (no por id),
    así un EOS real con el mismo id que pad conserva su pérdida."""
    largo = max(len(e["input_ids"]) for e in lote)
    salida = {"input_ids": [], "attention_mask": [], "labels": []}
    for e in lote:
        falta = largo - len(e["input_ids"])
        salida["input_ids"].append(list(e["input_ids"]) + [pad_id] * falta)
        salida["attention_mask"].append(list(e["attention_mask"]) + [0] * falta)
        salida["labels"].append(list(e["labels"]) + [IGNORAR] * falta)
    return salida


def entrenar_semilla(args: argparse.Namespace, seed: int) -> str:
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                              Trainer, TrainingArguments, set_seed)

    set_seed(seed)
    dtype = torch.bfloat16 if args.bf16 else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(args.model, padding_side="right")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model, device_map="auto", torch_dtype=dtype,
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True))
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=args.gradient_checkpointing)
    model = get_peft_model(model, LoraConfig(
        r=args.lora_r, lora_alpha=args.lora_alpha, lora_dropout=args.lora_dropout,
        bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    model.print_trainable_parameters()

    crudo = load_dataset("json", data_files={"train": os.path.join(args.data, "train.jsonl"),
                                             "validation": os.path.join(args.data, "val.jsonl")})
    datos = crudo.map(lambda ej: tokenizar_ejemplo(tokenizer, ej["messages"], args.max_seq),
                      remove_columns=crudo["train"].column_names)
    antes = {k: len(v) for k, v in datos.items()}
    datos = datos.filter(lambda ej: any(t != IGNORAR for t in ej["labels"]))
    descartados = {k: antes[k] - len(datos[k]) for k in antes}
    print(f"[seed {seed}] ejemplos: {dict((k, len(v)) for k, v in datos.items())}; "
          f"descartados por truncado sin respuesta: {descartados}", flush=True)

    def colador(lote):
        return {k: torch.tensor(v) for k, v in rellenar(lote, tokenizer.pad_token_id).items()}

    salida = salida_por_semilla(args.output, seed)
    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=salida, num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
            gradient_accumulation_steps=args.grad_accum, learning_rate=args.lr,
            weight_decay=0.01, warmup_ratio=args.warmup_ratio, lr_scheduler_type="cosine",
            logging_steps=args.logging_steps, eval_strategy="steps", eval_steps=args.eval_steps,
            save_strategy="steps", save_steps=args.save_steps, load_best_model_at_end=True,
            metric_for_best_model="eval_loss", greater_is_better=False,
            bf16=args.bf16, fp16=not args.bf16, gradient_checkpointing=args.gradient_checkpointing,
            optim="paged_adamw_32bit", report_to="none", seed=seed, data_seed=seed,
            remove_unused_columns=False),
        train_dataset=datos["train"], eval_dataset=datos["validation"], data_collator=colador)
    trainer.train()
    trainer.save_model(salida)
    tokenizer.save_pretrained(salida)
    print(f"[seed {seed}] LoRA guardado en {salida}", flush=True)
    return salida


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    for seed in args.seeds:
        entrenar_semilla(args, seed)
    print("Entrenamiento completado:", [salida_por_semilla(args.output, s) for s in args.seeds])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
