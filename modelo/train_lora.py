#!/usr/bin/env python3
"""QLoRA Fine-tune qwen2.5-coder:7b para Roma.

Requisitos:
- GPU con 24GB+ VRAM (recomendado) o 16GB con offload
- bitsandbytes, peft, trl, accelerate, transformers, datasets
- pip install bitsandbytes peft trl accelerate transformers datasets

Uso:
  python train_lora.py --model qwen2.5-coder:7b --data ./finetune_dataset --output ./roma-fractal-lora
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments,
    Trainer,
    DataCollatorForLanguageModeling,
)


def parse_args():
    parser = argparse.ArgumentParser(description="QLoRA fine-tune para Roma")
    parser.add_argument("--model", default="Qwen/Qwen2.5-Coder-7B-Instruct", help="Modelo base (HF Hub o local)")
    parser.add_argument("--data", default="./finetune_dataset", help="Directorio con train.jsonl y val.jsonl")
    parser.add_argument("--output", default="./roma-fractal-lora", help="Directorio salida LoRA")
    parser.add_argument("--epochs", type=int, default=3, help="Épocas de entrenamiento")
    parser.add_argument("--batch", type=int, default=1, help="Batch size por GPU")
    parser.add_argument("--grad_accum", type=int, default=16, help="Gradient accumulation steps")
    parser.add_argument("--lr", type=float, default=2e-4, help="Learning rate")
    parser.add_argument("--max_seq", type=int, default=2048, help="Max sequence length")
    parser.add_argument("--lora_r", type=int, default=64, help="LoRA rank")
    parser.add_argument("--lora_alpha", type=int, default=128, help="LoRA alpha")
    parser.add_argument("--lora_dropout", type=float, default=0.05, help="LoRA dropout")
    parser.add_argument("--bf16", action="store_true", help="Usar bfloat16 (requiere GPU Ampere+)")
    parser.add_argument("--gradient_checkpointing", action="store_true", help="Activar gradient checkpointing")
    parser.add_argument("--logging_steps", type=int, default=10, help="Logging steps")
    parser.add_argument("--save_steps", type=int, default=500, help="Save steps")
    parser.add_argument("--eval_steps", type=int, default=500, help="Eval steps")
    parser.add_argument("--warmup_ratio", type=float, default=0.03, help="Warmup ratio")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    return parser.parse_args()


def setup_model_and_tokenizer(model_name: str, bf16: bool):
    """Carga modelo 4-bit + tokenizer."""
    
    # Config 4-bit quantization
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16 if bf16 else torch.float16,
        bnb_4bit_use_double_quant=True,
    )
    
    print(f"Cargando modelo: {model_name} (4-bit)...")
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
        torch_dtype=torch.bfloat16 if bf16 else torch.float16,
    )
    
    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        trust_remote_code=True,
        padding_side="right",
    )
    tokenizer.pad_token = tokenizer.eos_token
    
    # Preparar para k-bit training
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    
    return model, tokenizer


def setup_lora(model, r: int, alpha: int, dropout: float):
    """Configura LoRA en el modelo."""
    lora_config = LoraConfig(
        r=r,
        lora_alpha=alpha,
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
        lora_dropout=dropout,
        bias="none",
        task_type="CAUSAL_LM",
    )
    
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()
    return model


def load_dataset(data_dir: str, tokenizer, max_seq: int):
    """Carga y tokeniza dataset."""
    
    def tokenize_function(examples):
        # Formato chat: system + user + assistant
        texts = []
        for msgs in examples["messages"]:
            text = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
            texts.append(text)
        
        tokenized = tokenizer(
            texts,
            truncation=True,
            max_length=max_seq,
            padding=False,
            return_tensors=None,
        )
        return tokenized
    
    dataset = load_dataset("json", data_files={
        "train": os.path.join(data_dir, "train.jsonl"),
        "validation": os.path.join(data_dir, "val.jsonl"),
    })
    
    print(f"Dataset: train={len(dataset['train'])}, val={len(dataset['validation'])}")
    
    tokenized = dataset.map(
        tokenize_function,
        batched=True,
        remove_columns=dataset["train"].column_names,
        num_proc=4,
    )
    
    return tokenized


def main():
    args = parse_args()
    
    # Set seed
    torch.manual_seed(args.seed)
    
    # Setup
    model, tokenizer = setup_model_and_tokenizer(args.model, args.bf16)
    model = setup_lora(model, args.lora_r, args.lora_alpha, args.lora_dropout)
    
    # Enable gradient checkpointing if requested
    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable()
    
    # Load data
    dataset = load_dataset(args.data, tokenizer, args.max_seq)
    
    # Data collator
    data_collator = DataCollatorForLanguageModeling(
        tokenizer=tokenizer,
        mlm=False,
    )
    
    # Training args
    training_args = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch,
        per_device_eval_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        weight_decay=0.01,
        warmup_ratio=args.warmup_ratio,
        lr_scheduler_type="cosine",
        logging_steps=args.logging_steps,
        eval_steps=args.eval_steps,
        save_steps=args.save_steps,
        evaluation_strategy="steps",
        save_strategy="steps",
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        bf16=args.bf16,
        fp16=not args.bf16,
        gradient_checkpointing=args.gradient_checkpointing,
        optim="paged_adamw_32bit",
        report_to="none",
        seed=args.seed,
        dataloader_num_workers=4,
        remove_unused_columns=False,
    )
    
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset["train"],
        eval_dataset=dataset["validation"],
        tokenizer=tokenizer,
        data_collator=data_collator,
    )
    
    print("Iniciando entrenamiento...")
    trainer.train()
    
    # Save final model
    print(f"Guardando LoRA en {args.output}...")
    trainer.save_model(args.output)
    tokenizer.save_pretrained(args.output)
    
    # Merge and save as GGUF-ready (optional)
    print("Entrenamiento completado.")


if __name__ == "__main__":
    main()