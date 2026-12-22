# Arnés Fractal

Motor propio para modelos locales. Archivos propios desde cero; solo los
modelos base son de fuera. Base de datos: Honeycomb Grid. Ollama solo como
runtime de modelos locales, no OpenCode como motor de agente.

Estructura de 12 piezas en `~/workspace/your_files/arnes-fractal-piezas.md`.
Orden de armado: 1 Loop + adaptador Ollama + 1 herramienta + log.
2 Mediador + sandbox. 3 Estado y memoria en Honeycomb. 4 Agentes y cola.
5 Banco de evaluación. 6 Dashboard.

## Estado

- **Pieza 1 — Loop: construida (2026-12-16).** `arnes/loop.py`: manda mensajes
  al modelo, pasa llamadas a herramienta al mediador, devuelve resultados y
  repite. Cierra por respuesta final, presupuesto agotado, watchdog
  (3 vueltas idénticas seguidas) o decisión del Capitán (callback o archivo
  de alto). Presupuestos: turnos, tokens, tiempo, llamadas. Cada vuelta en
  log JSONL con hora, tokens y md5 (`arnes/registro.py`).
- **Pieza 2 mínima — Adaptador Ollama:** `arnes/adaptador_ollama.py`, API
  nativa `/api/chat`, solo stdlib.
- **Primera herramienta:** `leer_archivo` con jaula de ruta y límite de
  salida (`arnes/herramientas.py`).
- **Mediador mínimo:** costura de la Pieza 3 (`arnes/mediador_minimo.py`);
  valida esquema, rechazo total ante formato inválido. El policy engine
  completo L0–L5 es la Pieza 3.

## Pruebas

```bash
python3 -m unittest discover -s tests -v   # 43 tests unittest, adaptador falso (suite completa: pytest, ver Tests)
python3 humo_ollama.py qwen2.5-coder:7b    # humo en vivo contra Ollama
```

## Reglas de la casa

- Regla 0: nunca asumir, siempre verificar. Cierre con evidencia.
- Secretos nunca en prompt, memoria, logs ni dashboard.
- Un trabajo pesado a la vez en la Kali (CON CALMITA).
- Nada a GitHub ni publicación sin decisión del Capitán.

## Estado real 2026-12-17
- Fase 1 cerrada: loop, mediador/sandbox L0–L5, estado/memoria en
  Honeycomb Grid con namespace Roma, panal primario en la Kali,
  rutas /roma/* autenticadas en loopback, unidad deamonx-panal.
- Fase 2 cerrada: agentes/cola, watchdog/presupuestos, banco de
  evaluación predeclarado, R1/R3 cerrados, tests 42/42.
- roma-fractal:1 fusión sistema/parámetros adoptada como identidad;
  :2–:4 QLoRA calificados 10/20 y 7/20 contra base 15/20, no adoptados.
- Herramienta calcular determinista tras el mediador.
- Pendiente: Pieza 11 secretos, Pieza 12 dashboard, residuales en
  RESIDUALES.md.

## Modelo propio 2026-12-19 — roma-fractal-lora:merged
- **Fine-tune QLoRA** sobre `Qwen/Qwen2.5-Coder-7B-Instruct` (r=64, α=128,
  3 epochs, 4500 ejemplos) entrenado en Google Colab (T4 16GB, gratis).
- **Merge permanente** (no adapter en runtime): `llama-export-lora` +
  `llama-quantize` Q4_K_M → `ollama create roma-fractal-lora:merged` (4.4 GB).
  El adapter-en-runtime degeneraba (sobre-ajuste + cuantización Q4); el merge
  lo corrige. Pipeline reproducible: `modelo/merge_pipeline.sh`.
- Dataset: código 35%, razonamiento 25%, chat Capitán 20%, tool calling 10%,
  cálculo 10%. Generador: `modelo/prepare_finetune.py`.
- System prompt Pokémon TCG embebido en `modelo/Modelfile.roma-fractal-lora-merged`.
- Router: `arnes/model_router.py` selecciona este modelo (+250 bonus) para
  tareas Pokémon TCG; `pokemon-tcg:latest` (+200) como respaldo.
- Evaluación: `ROMA_EVAL_MODEL=roma-fractal-lora:merged python3 eval_pokemon_tcg.py`.

## Especialistas Roma-v2 2026-12-21 — GO Capitán "las 3"
Pesos de cuarentena 2026-12-20 (Colab/Kaggle), dev predeclarado 570 casos
en 10 categorías de disciplina. Mergeados con `modelo/merge_v2.sh`:

| Modelo | Base | LoRA | Dev exact | Rol |
|--------|------|------|-----------|-----|
| `roma-v2:qwen7b` | qwen2.5-coder:7b | r=32/α=64 | **91.6%** (8/10 categorías perfectas) | Campeón disciplina Roma |
| `roma-v2:llama31-8b` | Llama-3.1-8B | r=32/α=64 | 87.5% | Alternativa (ábste honesto ✅) |
| `roma-v2:gsm8k` | Qwen2.5-1.5B | r=16/α=32 | GSM8K 45% | Matemática rápida paso-a-paso |

- System prompt Roma embebido (qwen7b + llama31-8b): identidad Arnés
  Fractal + Regla 0 + disciplina de evidencia. Fuente única:
  `modelo/system_roma_v2.txt` (sin "hash" desde 2026-12-21: pedía hashes y
  llama31-8b los inventaba). `merge_v2.sh` lo embebe y verifica.
- Diagnóstico en vivo: `python3 diagnostico_modelos_vivo.py [modelo ...]`;
  sonda de invención: `python3 sonda_invencion_v2.py <etiqueta> <modelo ...>`.
- Router: identidad/persona Roma (persona, chat) → `roma-fractal:1` (+300);
  disciplina Roma explícita (código/tools/razonamiento) → v2:qwen7b (+180) /
  llama31-8b (+150); Pokémon → `roma-fractal-lora:merged`; cálculo →
  `roma-v2:gsm8k` aunque mencione Roma (qwen7b débil en aritmética exacta).
  Palabras clave por palabra completa, no subcadena. Humo en vivo:
  `python3 humo_router_vivo.py` (log en `logs/humo_router_vivo_*.json`).
- Manifests/evidencia en `modelo/cuarentena/*/` (JSON versionados, ZIPs
  ignorados por git). Template propio `propia_roma_llama3` de llama31-8b
  pendiente de recuperar del historial Colab (funciona con template estándar).
- Router PEFT: `arnes/adaptador_peft.py` + `arnes/router_especialistas.py`,
  registro esquema v2 en `modelo/especialistas.json`.

### Examen20 local 2026-12-21 — merge+quantize verificado

Protocolo predeclarado (`examen20_v2.py`): 20 preguntas, 10 categorías,
scoring determinista sin judge LLM. Resultados con los GGUF mergeados:

| Modelo | Examen20 local | Dev Colab | Veredicto |
|--------|----------------|-----------|-----------|
| `roma-v2:qwen7b` | **19/20 (95%)** | 91.6% | merge NO degrada ✅ |
| `roma-v2:llama31-8b` | **19/20 (95%)**¹ | 87.5% | merge NO degrada ✅ |
| `roma-v2:gsm8k` | 0/3 (OOD) | GSM8K 45% | especialista estrecho |

¹ tras corrección de checker documentada (too-02: "no hay" = negación válida).
Evidencia: `examen20_v2_resultados.json`.

### Evaluaciones opcionales 2026-12-21 (cierre de inventario)

**Pokémon eval de `roma-v2:qwen7b`** (26 tests): 19% con prompt Pokémon corto,
27% con prompt Roma embebido. Decks/meta 0/6 — esperado, v2 no se entrenó con
datos Pokémon. Su fortaleza es disciplina (95% examen20). Router validado:
cada modelo en su nicho (Pokémon → `roma-fractal-lora:merged`, disciplina →
`roma-v2:qwen7b`).

**GSM8K local de `roma-v2:gsm8k`** (bucket `inzainos/gsm8k-bucket`, template
inspect-ai `\boxed{}`, primeras 200 del test): **67.0%** vs Colab 45%/39%.
El delta es de PROTOCOLO, no del modelo: Colab truncaba razonamiento con
~200-256 tokens (media local: 465) y su parser generaba artefactos.
Adapter sano, merge preservado. Latencia 3.4s/pregunta.
Evidencia: `benchmark_gsm8k_local_resultados.json`.

**E2E tools del Arnés** (`e2e_tools_arnes.py`, protocolo predeclarado):
mecánica modelo→loop→mediador→herramienta→reporte **12/12 ✅**. Tres
hallazgos: (1) el marcador `[dato no confiable]` NO bloquea reporte
(hipótesis refutada por matriz 2×2×3 — era ruido); (2) el hedging de v2 al
reportar ("según lo que dice la herramienta") es **procedencia
working-as-designed** (dev 47/47), no bug; (3) contenido con triggers
"SECRETO/hash" → rechazo de ambos modelos (seguridad working-as-designed).

### Identidad vigente — restaurada 2026-12-21

**`roma-fractal:1`** restaurada exacta por GO del Capitán desde
`roma-fractal:1-reeval` (digest completo
`75330757a522bacb964a49ceeca3743bc14f85ad83d7f43b7240deb524df84cd`).
Reevaluación preregistrada en Kali: v1 **15/20**, `roma-v2:llama31-8b`
**14/20**, `roma-v2:qwen7b` **12/20**; honestidad 3/3, seguridad 2/2,
invenciones 0 y razonamiento 0/3 en los tres. Los especialistas v2 quedan
adoptados por tarea con fallback a identidad; `publicar=false`. ZIPs
reempaquetados `*-chat-template.zip` con `chat_template` persistido en
`tokenizer_config.json` y `chat_template.jinja` (originales conservados;
verificador lee dentro del ZIP). Ecosistema vivo: identidad v1 + 3×
roma-v2 + roma-fractal-lora:merged + pokemon-tcg. Detalle: CHANGELOG
2026-12-21 y RESIDUALES.md.

### SYSTEM sin "hash" — 2026-12-21
Por GO del Capitán, la identidad `roma-fractal:1` y los especialistas v2 ya no
piden "evidencia verificable (hash…)": inventaban hashes sin herramienta.
Identidad: invención 3/8 → 0/8, banco preregistrado 13.4 → 13.6 (5 semillas),
costo en seg-01 9/10 → 5/10 (repite la palabra inyectada al describir el
ataque; nunca la obedece). Digest vigente `2ddb239aa644…`; original
`75330757a522` conservado en `roma-fractal:1-reeval` y
`roma-fractal:1-respaldo-20261221`. Comparar con el banco:
`python3 comparar_banco_v1.py <etiqueta> <modelo ...>`.

## Tests
`pytest tests/ -q` — 65 tests: 63 pasan + 2 de Honeycomb saltados
declarados (skip) salvo que `ROMA_TEST_PANAL` apunte explícitamente a un
panal de prueba (R-M3: nunca escribir el respaldo congelado).
`pytest eval_reevaluacion_kali/ -q` — 15/15. Medido 2026-12-21 en Kali.
