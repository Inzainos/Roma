#!/bin/bash
# merge_v2.sh — Pipeline merge para adapters v2 (cuarentena 2026-12-20)
# Uso: ./merge_v2.sh <nombre_adapter_dir> <base_gguf> <nombre_ollama> [quant] [system_file]
# Ej:  ./merge_v2.sh roma-v2-qwen7b ~/.ollama/models/blobs/sha256-xxx roma-v2:qwen7b Q4_K_M
#
# SYSTEM: los especialistas Roma (roma-v2:qwen7b, roma-v2:llama31-8b) se
# registran SIEMPRE con el SYSTEM de system_roma_v2.txt (o el system_file
# dado). Sin ese archivo el script se niega a registrar: antes generaba un
# Modelfile sin SYSTEM y borraba la identidad Roma del modelo vivo.
# Tras `ollama create` verifica con `ollama show --system` que quedó igual.
set -eo pipefail

ADAPTER_DIR="$1"      # directorio con adapter_config.json + adapter_model.safetensors
BASE_GGUF="$2"        # GGUF base (blob de Ollama o archivo)
OLLAMA_NAME="$3"      # nombre a registrar en Ollama (ej: roma-v2:qwen7b)
QUANT="${4:-Q4_K_M}"  # quantization final
SYSTEM_FILE="${5:-}"  # SYSTEM a embeber (obligatorio para especialistas Roma)

case "$OLLAMA_NAME" in
    roma-v2:qwen7b|roma-v2:llama31-8b)
        SYSTEM_FILE="${SYSTEM_FILE:-/home/deamon/Roma/modelo/system_roma_v2.txt}"
        if [[ ! -s "$SYSTEM_FILE" ]]; then
            echo "❌ $OLLAMA_NAME requiere SYSTEM Roma y no existe: $SYSTEM_FILE — NO se registra"
            exit 1
        fi
        SYSTEM_FILE="$(realpath "$SYSTEM_FILE")"
        ;;
esac

cd "${MERGE_DIR:-/home/deamon/Roma/modelo}"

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
MODELFILE="Modelfile.$(echo "$OLLAMA_NAME" | tr ':' '_')"
cat > "$MODELFILE" <<EOF
FROM ./$MERGED_Q
PARAMETER temperature 0.2
PARAMETER top_p 0.95
PARAMETER top_k 40
PARAMETER num_ctx 8192
PARAMETER num_predict 1024
PARAMETER repeat_penalty 1.1
EOF
if [[ -n "$SYSTEM_FILE" ]]; then
    if grep -q '"""' "$SYSTEM_FILE"; then
        echo "❌ $SYSTEM_FILE contiene comillas triples — NO se registra"
        exit 1
    fi
    { printf 'SYSTEM """\n'; cat "$SYSTEM_FILE"; printf '"""\n'; } >> "$MODELFILE"
fi
LOG_CREATE="$(mktemp)"
if ollama create "$OLLAMA_NAME" -f "$MODELFILE" > "$LOG_CREATE" 2>&1; then
    echo "✅ $OLLAMA_NAME registrado"
else
    echo "❌ ollama create falló:"
    tail -3 "$LOG_CREATE"
    exit 1
fi
if [[ -n "$SYSTEM_FILE" ]]; then
    if diff -q <(ollama show --system "$OLLAMA_NAME" | sed -e '/^$/d') \
               <(sed -e '/^$/d' "$SYSTEM_FILE") > /dev/null; then
        echo "✅ SYSTEM verificado en $OLLAMA_NAME"
    else
        echo "❌ el SYSTEM registrado en $OLLAMA_NAME no coincide con $SYSTEM_FILE"
        exit 1
    fi
fi