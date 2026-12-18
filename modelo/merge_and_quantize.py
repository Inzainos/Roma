#!/usr/bin/env python3
"""Merge LoRA + quantize a GGUF para Ollama.

Pasos:
1. Merge LoRA en modelo base
2. Convertir a GGUF (llama.cpp)
3. Quantizar Q4_K_M (balance tamaño/calidad)
4. Crear Modelfile y registrar en Ollama

Requiere:
- llama.cpp compilado (llama-quantize, llama-gguf)
- peft, transformers, torch
- pip install llama-cpp-python (opcional)
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"STDOUT:\n{result.stdout}")
        print(f"STDERR:\n{result.stderr}")
        raise RuntimeError(f"Comando falló: {' '.join(cmd)}")
    return result


def main():
    parser = argparse.ArgumentParser(description="Merge LoRA + GGUF quantize")
    parser.add_argument("--base-model", default="Qwen/Qwen2.5-Coder-7B-Instruct", help="Modelo base HF")
    parser.add_argument("--lora-path", default="./roma-fractal-lora", help="Directorio LoRA entrenado")
    parser.add_argument("--output-dir", default="./roma-fractal-merged", help="Directorio salida merged")
    parser.add_argument("--gguf-dir", default="./gguf_out", help="Directorio GGUF final")
    parser.add_argument("--quant", default="Q4_K_M", help="Quantization type (Q4_K_M, Q5_K_M, Q8_0)")
    parser.add_argument("--llama-cpp-dir", default="/usr/local/bin", help="Directorio llama.cpp binarios")
    parser.add_argument("--skip-merge", action="store_true", help="Saltar merge (usar merged existente)")
    parser.add_argument("--skip-quant", action="store_true", help="Saltar quantize (solo merge)")
    args = parser.parse_args()
    
    base_model = args.base_model
    lora_path = Path(args.lora_path).resolve()
    output_dir = Path(args.output_dir).resolve()
    gguf_dir = Path(args.gguf_dir).resolve()
    llama_cpp = Path(args.llama_cpp_dir)
    
    # Verificar llama.cpp
    quantize_bin = llama_cpp / "llama-quantize"
    if not quantize_bin.exists():
        # Buscar en PATH
        quantize_bin = shutil.which("llama-quantize")
    if not quantize_bin:
        print("❌ llama-quantize no encontrado. Instala llama.cpp o pasa --llama-cpp-dir")
        sys.exit(1)
    
    print(f"Usando llama-quantize: {quantize_bin}")
    
    # 1. Merge LoRA
    if not args.skip_merge:
        print("\n═══ MERGE LoRA ═══")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        merge_cmd = [
            sys.executable, "-m", "peft.merge_lora",
            "--base_model", base_model,
            "--lora_model", str(lora_path),
            "--output_dir", str(output_dir),
            "--dtype", "float16",
        ]
        # peft no tiene merge_lora CLI nativo, usar script Python
        merge_script = f"""
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

print("Cargando base: {base_model}")
base = AutoModelForCausalLM.from_pretrained(
    "{base_model}",
    torch_dtype=torch.float16,
    device_map="auto",
    trust_remote_code=True,
)
print("Cargando LoRA: {lora_path}")
model = PeftModel.from_pretrained(base, "{lora_path}")
print("Mergeando...")
model = model.merge_and_unload()
print("Guardando en: {output_dir}")
model.save_pretrained("{output_dir}")
tokenizer = AutoTokenizer.from_pretrained("{base_model}", trust_remote_code=True)
tokenizer.save_pretrained("{output_dir}")
print("✅ Merge completado")
"""
        run([sys.executable, "-c", merge_script])
    else:
        print("\n⏭️ Saltando merge (usando existente)")
    
    # 2. Convertir a GGUF (fp16)
    if not args.skip_quant:
        print("\n═══ CONVERTIR A GGUF ═══")
        gguf_dir.mkdir(parents=True, exist_ok=True)
        gguf_fp16 = gguf_dir / "roma-fractal-fp16.gguf"
        
        # llama.cpp convert script
        convert_script = llama_cpp.parent / "convert-hf-to-gguf.py"
        if not convert_script.exists():
            # Buscar en ubicaciones comunes
            for p in [
                Path("/usr/local/bin/convert-hf-to-gguf.py"),
                Path("/opt/llama.cpp/convert-hf-to-gguf.py"),
                Path.home() / "llama.cpp" / "convert-hf-to-gguf.py",
            ]:
                if p.exists():
                    convert_script = p
                    break
        
        if not convert_script.exists():
            print("❌ convert-hf-to-gguf.py no encontrado. Instala llama.cpp completo.")
            sys.exit(1)
        
        run([
            sys.executable, str(convert_script),
            str(output_dir),
            "--outfile", str(gguf_fp16),
            "--outtype", "f16",
        ])
        
        # 3. Quantizar
        print(f"\n═══ QUANTIZE {args.quant} ═══")
        gguf_final = gguf_dir / f"roma-fractal-{args.quant.lower()}.gguf"
        
        run([
            str(quantize_bin),
            str(gguf_fp16),
            str(gguf_final),
            args.quant,
        ])
        
        print(f"\n✅ Modelo final: {gguf_final}")
        print(f"Tamaño: {gguf_final.stat().st_size / 1e9:.2f} GB")
        
        # 4. Crear Modelfile y registrar en Ollama
        modelfile = Path("Modelfile.roma-fractal-lora")
        if modelfile.exists():
            print("\n═══ REGISTRAR EN OLLAMA ═══")
            # Copiar GGUF a directorio modelos Ollama
            ollama_models = Path.home() / ".ollama" / "models"
            ollama_models.mkdir(parents=True, exist_ok=True)
            final_model_path = ollama_models / f"roma-fractal-{args.quant.lower()}.gguf"
            shutil.copy2(gguf_final, final_model_path)
            
            # Crear Modelfile temporal
            modelfile_content = modelfile.read_text()
            # Actualizar FROM para usar el GGUF local
            modelfile_content = modelfile_content.replace("FROM qwen2.5-coder:7b", f"FROM {final_model_path}")
            
            tmp_modelfile = gguf_dir / "Modelfile.tmp"
            tmp_modelfile.write_text(modelfile_content)
            
            # Registrar
            run(["ollama", "create", f"roma-fractal-lora:{args.quant.lower()}", "-f", str(tmp_modelfile)])
            
            print(f"\n✅ Registrado en Ollama como: roma-fractal-lora:{args.quant.lower()}")
            print(f"Probar: ollama run roma-fractal-lora:{args.quant.lower()}")
    else:
        print("\n⏭️ Saltando quantize")


if __name__ == "__main__":
    main()