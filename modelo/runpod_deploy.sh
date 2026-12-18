#!/bin/bash
# RunPod Deploy Script para Fine-tune QLoRA Roma
# Uso: ./runpod_deploy.sh [runpod_ip] [ssh_port]

set -e

RUNPOD_IP="${1:-}"
SSH_PORT="${2:-22}"
LOCAL_DIR="/home/deamon/Roma/modelo"
REMOTE_DIR="/workspace/Roma/modelo"

if [[ -z "$RUNPOD_IP" ]]; then
    echo "Uso: $0 <runpod_ip> [ssh_port]"
    echo "Ejemplo: $0 123.456.789.12 22"
    exit 1
fi

echo "═══════════════════════════════════════════"
echo "  DEPLOY RUNPOD - FINE-TUNE ROMA"
echo "═══════════════════════════════════════════"
echo "IP: $RUNPOD_IP:$SSH_PORT"
echo "Directorio local: $LOCAL_DIR"
echo "Directorio remoto: $REMOTE_DIR"
echo ""

# 1. Verificar archivos locales
echo "📦 Verificando archivos locales..."
required_files=(
    "train_lora.py"
    "prepare_finetune.py"
    "finetune_dataset/train.jsonl"
    "finetune_dataset/val.jsonl"
    "Modelfile.roma-fractal-lora"
)
for f in "${required_files[@]}"; do
    if [[ ! -f "$LOCAL_DIR/$f" ]]; then
        echo "❌ Falta: $f"
        exit 1
    fi
done
echo "✅ Todos los archivos presentes"

# 2. Copiar a RunPod
echo ""
echo "📤 Copiando a RunPod (rsync)..."
rsync -avz -e "ssh -p $SSH_PORT" \
    --exclude='.git' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.venv*' \
    --exclude='adapter-*' \
    --exclude='llama.cpp' \
    "$LOCAL_DIR/" "root@$RUNPOD_IP:$REMOTE_DIR/"

# 3. Ejecutar setup remoto
echo ""
echo "🔧 Configurando entorno en RunPod..."
ssh -p "$SSH_PORT" "root@$RUNPOD_IP" << 'REMOTE_EOF'
set -e

cd /workspace/Roma/modelo

echo "📋 Verificando GPU..."
nvidia-smi --query-gpu=name,memory.total --format=csv

echo "🐍 Python version:"
python3 --version

echo "📦 Instalando dependencias..."
pip install --upgrade pip -q
pip install bitsandbytes peft trl accelerate transformers datasets torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121 -q

echo "✅ Dependencias instaladas"
python3 -c "
import torch
print(f'CUDA: {torch.cuda.is_available()}')
if torch.cuda.is_available():
    print(f'GPU: {torch.cuda.get_device_name(0)}')
    print(f'VRAM: {torch.cuda.get_device_properties(0).total_memory/1e9:.1f}GB')
    print(f'PyTorch: {torch.__version__}')
"

echo "📊 Verificando dataset..."
wc -l finetune_dataset/train.jsonl finetune_dataset/val.jsonl

echo ""
echo "═══════════════════════════════════════════"
echo "  LISTO PARA ENTRENAR"
echo "═══════════════════════════════════════════"
echo ""
echo "Ejecuta en RunPod:"
echo "  cd /workspace/Roma/modelo"
echo "  nohup python3 train_lora.py \\"
echo "    --model Qwen/Qwen2.5-Coder-7B-Instruct \\"
echo "    --data ./finetune_dataset \\"
echo "    --output ./roma-fractal-lora \\"
echo "    --epochs 3 \\"
echo "    --batch 1 \\"
echo "    --grad_accum 16 \\"
echo "    --lr 2e-4 \\"
echo "    --max_seq 2048 \\"
echo "    --lora_r 64 \\"
echo "    --lora_alpha 128 \\"
echo "    --bf16 \\"
echo "    --gradient_checkpointing \\"
echo "    > training.log 2>&1 &"
echo ""
echo "Ver logs: tail -f training.log"
echo "Ver GPU: watch -n 5 nvidia-smi"
REMOTE_EOF

echo ""
echo "═══════════════════════════════════════════"
echo "  DEPLOY COMPLETADO"
echo "═══════════════════════════════════════════"
echo ""
echo "Ahora conecta a RunPod y lanza el entrenamiento:"
echo "  ssh -p $SSH_PORT root@$RUNPOD_IP"
echo "  cd /workspace/Roma/modelo"
echo "  nohup python3 train_lora.py ... > training.log 2>&1 &"
echo "  tail -f training.log"
echo ""
echo "Cuando termine (3-6h), descarga el LoRA:"
echo "  rsync -avz -e \"ssh -p $SSH_PORT\" root@$RUNPOD_IP:$REMOTE_DIR/roma-fractal-lora/ $LOCAL_DIR/roma-fractal-lora/"
echo ""
echo "Luego merge + quantize localmente:"
echo "  cd $LOCAL_DIR"
echo "  python3 merge_and_quantize.py --lora-path ./roma-fractal-lora --quant Q4_K_M"