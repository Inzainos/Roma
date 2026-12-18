# Instrucciones RunPod - Fine-tune QLoRA Roma

## 1. Crear Pod en RunPod

1. Entra a https://runpod.io/console/pods
2. **New Pod** → **Template**: `PyTorch 2.1 / CUDA 12.1` (o superior)
3. **GPU**: RTX 3090 (24GB) / RTX 4090 (24GB) / A100 (40GB) / A6000 (48GB)
   - **Mínimo**: 24GB VRAM para 7B QLoRA
   - Recomendado: A100 40GB o 4090 24GB
4. **Container Disk**: 50 GB (mínimo 30GB)
5. **Volume Disk**: 20 GB (opcional, para persistir LoRA)
6. **Ports**: 22 (SSH), 8888 (Jupyter opcional)
7. **Deploy** → Espera a "Running"

## 2. Conectar por SSH

```bash
# Copia la clave SSH pública a RunPod (Settings → SSH Keys)
# O usa la contraseña que te da RunPod

ssh root@<POD_IP> -p <PUERTO_SSH>
# Ejemplo: ssh root@123.456.789.12 -p 22
```

## 3. Preparar entorno (ejecuta en el Pod)

```bash
cd /workspace

# Opción A: Si el repo es público
git clone https://github.com/tu-usuario/Roma.git
cd Roma/modelo

# Opción B: Si es privado - sube archivos por SFTP/SCP
# scp -r /home/deamon/Roma/modelo root@<POD_IP>:/workspace/Roma/modelo

# Verificar GPU
nvidia-smi

# Instalar dependencias
pip install --upgrade pip -q
pip install bitsandbytes peft trl accelerate transformers datasets torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121 -q

# Verificar dataset
wc -l finetune_dataset/train.jsonl finetune_dataset/val.jsonl
```

## 4. Lanzar entrenamiento

```bash
cd /workspace/Roma/modelo

# En background con logs
nohup python3 train_lora.py \
  --model Qwen/Qwen2.5-Coder-7B-Instruct \
  --data ./finetune_dataset \
  --output ./roma-fractal-lora \
  --epochs 3 \
  --batch 1 \
  --grad_accum 16 \
  --lr 2e-4 \
  --max_seq 2048 \
  --lora_r 64 \
  --lora_alpha 128 \
  --bf16 \
  --gradient_checkpointing \
  > training.log 2>&1 &

# Ver logs en tiempo real
tail -f training.log
```

## 5. Monitorear

```bash
# Ver GPU cada 5s
watch -n 5 nvidia-smi

# Ver progreso en logs
grep -E "(epoch|step|loss|eval|saving)" training.log

# Ver uso disco
df -h /workspace
```

## 6. Cuando termine (3-6 horas)

```bash
# Verificar que se guardó
ls -la roma-fractal-lora/

# Debe tener: adapter_config.json, adapter_model.safetensors, tokenizer.*
```

## 7. Descargar LoRA a tu máquina local

```bash
# En TU máquina local (no en RunPod)
rsync -avz -e "ssh -p <PUERTO>" root@<POD_IP>:/workspace/Roma/modelo/roma-fractal-lora/ /home/deamon/Roma/modelo/roma-fractal-lora/

# Verificar
ls -la /home/deamon/Roma/modelo/roma-fractal-lora/
```

## 8. Merge + Quantize + Registrar en Ollama (LOCAL)

```bash
cd /home/deamon/Roma/modelo

# Requiere llama.cpp instalado
python3 merge_and_quantize.py \
  --base-model Qwen/Qwen2.5-Coder-7B-Instruct \
  --lora-path ./roma-fractal-lora \
  --output-dir ./roma-fractal-merged \
  --gguf-dir ./gguf_out \
  --quant Q4_K_M \
  --llama-cpp-dir /usr/local/bin

# Probar
ollama run roma-fractal-lora:q4_k_m "Calcula 17+25*2 y explica paso a paso."
```

## 9. Limpiar RunPod (IMPORTANTE - ahorra dinero)

```bash
# En RunPod Console: Terminate Pod
# O desde CLI: runpodctl pod terminate <POD_ID>
```

---

## Costos estimados

| GPU | Precio/hr | Tiempo estimado | Total |
|-----|-----------|-----------------|-------|
| RTX 3090 (24GB) | $0.44 | 4-5h | ~$2 |
| RTX 4090 (24GB) | $0.69 | 3-4h | ~$2.5 |
| A100 40GB | $1.64 | 2-3h | ~$4 |
| A100 80GB | $2.89 | 2h | ~$6 |

**Recomendado: RTX 3090 o 4090** (mejor precio/rendimiento para 7B QLoRA)

---

## Troubleshooting

| Error | Solución |
|-------|----------|
| `CUDA out of memory` | Reduce `--max_seq 1024`, `--batch 1`, `--grad_accum 32` |
| `bitsandbytes not found` | `pip install bitsandbytes --index-url https://download.pytorch.org/whl/cu121` |
| `No space left on device` | `df -h`, limpia `/tmp`, reduce `--save_steps` |
| `Loss NaN` | Reduce `--lr 1e-4`, añade `--warmup_ratio 0.1` |
| `Training muy lento` | Verifica `--bf16` (requiere GPU Ampere+), `--gradient_checkpointing` |

---

## Archivos clave en `/home/deamon/Roma/modelo/`

| Archivo | Descripción |
|---------|-------------|
| `train_lora.py` | Script entrenamiento QLoRA |
| `finetune_dataset/train.jsonl` | 4,500 ejemplos train |
| `finetune_dataset/val.jsonl` | 500 ejemplos validación |
| `merge_and_quantize.py` | Merge LoRA → GGUF Q4_K_M |
| `Modelfile.roma-fractal-lora` | Modelfile Ollama |
| `runpod_onliner.txt` | One-liner para pegar en terminal |

---

## Checklist rápido

- [ ] Pod creado con GPU 24GB+
- [ ] SSH conectado
- [ ] Dependencias instaladas
- [ ] Dataset verificado (5000 total)
- [ ] Entrenamiento lanzado (`nohup ... &`)
- [ ] Logs monitoreados (`tail -f`)
- [ ] Entrenamiento completado (3-6h)
- [ ] LoRA descargado (`rsync`)
- [ ] Merge + Quantize local
- [ ] Registrado en Ollama
- [ ] Pod **TERMINADO** (¡ahorra dinero!)