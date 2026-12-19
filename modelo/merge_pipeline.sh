#!/bin/bash
# Pipeline: merge LoRA → quantize Q4_K_M → registrar en Ollama
# Uso: ./merge_pipeline.sh
set -e

cd /home/deamon/Roma/modelo

BASE_BLOB="$HOME/.ollama/models/blobs/sha256-60e05f2100071479f596b964f89f510f057ce397ea22f2833a0cfe029bfc2463"
ADAPTER="roma-fractal-lora-adapter-f16.gguf"
MERGED_F16="roma-fractal-lora-merged-f16.gguf"
MERGED_Q4="roma-fractal-lora-merged-q4_k_m.gguf"
EXPORT_LORA="llama.cpp/build/bin/llama-export-lora"
QUANTIZE="llama.cpp/build/bin/llama-quantize"

echo "═══ PASO 1: Merge LoRA → GGUF f16 ═══"
if [[ ! -f "$MERGED_F16" ]]; then
    "$EXPORT_LORA" -m "$BASE_BLOB" --lora "$ADAPTER" -o "$MERGED_F16"
else
    echo "  (ya existe $MERGED_F16, saltando)"
fi
ls -lh "$MERGED_F16"

echo ""
echo "═══ PASO 2: Quantize f16 → Q4_K_M ═══"
if [[ ! -f "$MERGED_Q4" ]]; then
    "$QUANTIZE" "$MERGED_F16" "$MERGED_Q4" Q4_K_M
else
    echo "  (ya existe $MERGED_Q4, saltando)"
fi
ls -lh "$MERGED_Q4"

echo ""
echo "═══ PASO 3: Registrar en Ollama ═══"
ollama create roma-fractal-lora:merged -f Modelfile.roma-fractal-lora-merged

echo ""
echo "═══ PASO 4: Smoke test ═══"
timeout 120 ollama run roma-fractal-lora:merged "¿Cuántas copias de una carta puedo tener en un mazo? Una sola línea."

echo ""
echo "✅ Pipeline completado"