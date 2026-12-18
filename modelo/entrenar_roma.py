import json
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import LoraConfig, get_peft_model

BASE = "unsloth/Llama-3.2-3B-Instruct"
datos = [json.loads(l) for l in Path("dataset_roma.jsonl").read_text().splitlines() if l.strip()]
tok = AutoTokenizer.from_pretrained(BASE)
tok.pad_token = tok.eos_token
cfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_compute_dtype=torch.float16)
modelo = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=cfg, device_map="auto")
modelo = get_peft_model(modelo, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
                        target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
modelo.print_trainable_parameters()
opt = torch.optim.AdamW(modelo.parameters(), lr=2e-4)
modelo.train()
for epoca in range(30):
    total = 0.0
    for d in datos:
        texto = f"<|begin_of_text|><|start_header_id|>user<|end_header_id|>\n\n{d['instruction']}<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n{d['response']}<|eot_id|>"
        ids = tok(texto, return_tensors="pt").input_ids.cuda()
        salida = modelo(input_ids=ids, labels=ids)
        salida.loss.backward()
        opt.step(); opt.zero_grad()
        total += salida.loss.item()
    print(f"epoca {epoca} loss {total/len(datos):.4f}", flush=True)
modelo.save_pretrained("adapter-roma-fractal-v4")
tok.save_pretrained("adapter-roma-fractal-v4")
print("ADAPTADOR GUARDADO", flush=True)
