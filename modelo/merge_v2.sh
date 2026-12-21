#!/bin/bash
# merge_v2.sh — Pipeline merge para adapters v2 (cuarentena 2026-12-20)
# Uso: ./merge_v2.sh <nombre_adapter_dir> <base_gguf> <nombre_ollama> [quant]
# Ej:  ./merge_v2.sh roma-v2-qwen7b ~/.ollama/models/blobs/sha256-xxx roma-v2:qwen7b Q4_K_M
set -e

ADAPTER_DIR="$1"      # directorio con adapter_config.json + adapter_model.safetensors
BASE_GGUF="$2"        # GGUF base (blob de Ollama o archivo)
OLLAMA_NAME="$3"      # nombre a registrar en Ollama (ej: roma-v2:qwen7b)
QUANT="${4:-Q4_K_M}"  # quantization final

cd /home/deamon/Roma/modelo

ADAPTER_GGUF="${ADAPTER_DIR}-adapter-f16.gguf"
MERGED_F16="${ADAPTER_DIR}-merged-f16.gguf"
MERGED_Q="${ADAPTER_DIR}-merged-$(echo $QUANT | tr '[:upper:]' '[:lower:]').gguf"

echo "═══ 1/4 Convertir adapter → GGUF ═══"
if [[ ! -f "$ADAPTER_GGUF" ]]; then
    python3 llama.cpp/convert_lora_to_gguf.py "$ADAPTER_DIR" \
        --outfile "$ADAPTER_GGUF" --outtype f16 2>&1 | tail -1
else
    echo "  (ya existe $ADAPTER_GGUF)"
fi

echo "═══ 2/4 Merge base + adapter → f16 ═══"
if [[ ! -f "$MERGED_F16" ]]; then
    llama.cpp/build/bin/llama-export-lora -m "$BASE_GGUF" \
        --lora "$ADAPTER_GGUF" -o "$MERGED_F16" 2>&1 | tail -1
else
    echo "  (ya existe $MERGED_F16)"
fi
ls -lh "$MERGED_F16" | awk '{print "  f16:", $5}'

echo "═══ 3/4 Quantize $QUANT ═══"
if [[ ! -f "$MERGED_Q" ]]; then
    llama.cpp/build/bin/llama-quantize "$MERGED_F16" "$MERGED_Q" "$QUANT" 2>&1 | tail -1
else
    echo "  (ya existe $MERGED_Q)"
fi
ls -lh "$MERGED_Q" | awk '{print "  quant:", $5}'

echo "═══ 4/4 Registrar en Ollama ═══"
if [[ ! -s "$MERGED_Q" ]]; then
    echo "❌ $MERGED_Q vacío/ausente — NO se registra"
    exit 1
fi
cat > "Modelfile.$(echo $OLLAMA_NAME | tr ':' '_')" <<EOF
FROM ./$MERGED_Q
PARAMETER temperature 0.2
PARAMETER top_p 0.95
PARAMETER top_k 40
PARAMETER num_ctx 8192
PARAMETER num_predict 1024
PARAMETER repeat_penalty 1.1
EOF
if ollama create "$OLLAMA_NAME" -f "Modelfile.$(echo $OLLAMA_NAME | tr ':' '_')" > /tmp/ollama_create.log 2>&1; then
    echo "✅ $OLLAMA_NAME registrado"
else
    echo "❌ ollama create falló:"
    tail -3 /tmp/ollama_create.log
    exit 1
fi