# CHANGELOG — Arnés Fractal

## 2026-12-19 — Fine-tune QLoRA mergeado: roma-fractal-lora:merged

- **Colab training**: QLoRA sobre `Qwen/Qwen2.5-Coder-7B-Instruct`
  (r=64, alpha=128, dropout=0.05, 3 epochs, 4500 ejemplos train / 500 val).
  Dataset: código 35%, razonamiento 25%, chat Capitán 20%, tool calling 10%,
  cálculo 10%. ZIP recibido en `modelo/incoming-20261219-lora-colab/`.
- **Diagnóstico adapter-en-runtime**: el adapter Ollama (`ADAPTER` directive)
  degeneraba — regurgitaba fragmentos memorizados del dataset y no emitía EOS.
  Causa: sobre-ajuste (161.5M params LoRA, escala α/r=2.0) aplicado sobre base
  Q4_K_M; el ruido de cuantización + LoRA grande = logits degenerados.
- **Solución: merge permanente** con `llama-export-lora` (compilado desde
  `modelo/llama.cpp/`, build Release CPU-only): base GGUF Q4_K_M (blob Ollama
  `sha256:60e05f21…`) + adapter f16 → merged f16 (13 GB) → `llama-quantize`
  Q4_K_M (4.4 GB) → `ollama create roma-fractal-lora:merged`.
- **Resultado**: sin degeneración. Responde "Máximo cuatro copias por nombre
  (salvo Energía Básica: ilimitadas)" y "Un Pokémon Mega ex da tres premios"
  (terminología en palabras como se entrenó), cierra correctamente.
- `modelo/merge_pipeline.sh`: pipeline reproducible merge→quantize→register→smoke.
- `modelo/Modelfile.roma-fractal-lora-merged`: system prompt Pokémon TCG
  embebido (reglas, meta 2024, terminología, identidad Capitán).
- `arnes/model_router.py`: agregado `roma-fractal-lora:merged` (+250 bonus en
  tareas Pokémon, por encima de `pokemon-tcg:latest` +200). System prompt NO
  se inyecta duplicado (ya viene embebido en el Modelfile).
- `eval_pokemon_tcg.py`: ahora acepta `ROMA_EVAL_MODEL` env para evaluar
  cualquier modelo registrado.

## 2026-12-16 — Pieza 1: Loop (orden del Capitán 11:47 CST)

- `arnes/loop.py`: loop del agente con cierres por respuesta final,
  presupuesto agotado (turnos/tokens/tiempo/llamadas), watchdog de
  repetición (3 vueltas idénticas) y decisión del Capitán (callback o
  archivo de alto). Log por vuelta con hora, tokens y md5.
- `arnes/adaptador_ollama.py`: adaptador mínimo Ollama, API nativa
  `/api/chat`, tool-calls, conteo de tokens. Ollama solo runtime.
- `arnes/herramientas.py`: primera herramienta `leer_archivo`, jaula de
  ruta, límite de salida 32 KiB, registro declarativo.
- `arnes/mediador_minimo.py`: costura de la Pieza 3; validación de esquema
  con rechazo total ante formato inválido.
- `arnes/registro.py`: log JSONL append-only por corrida.
- `tests/test_loop.py`: 12 tests con adaptador falso, en verde.
- `humo_ollama.py`: humo en vivo contra modelo local.
- Solo stdlib de Python. Sin Honeycomb todavía (Piezas 6 y 7), sin
  mediador completo (Pieza 3), sin sandbox (Pieza 5).
- Humo en vivo en la Kali (Ollama 0.32.7), medido:
  - `qwen2.5-coder:7b` emite la llamada como texto JSON, no como
    `tool_calls` estructurado. El adaptador ganó respaldo de formato
    estricto (`_llamadas_desde_texto`) con 8 tests propios.
  - `gemma3:4b` no soporta tools en Ollama: HTTP 400
    "does not support tools". Queda medido para el registro de modelos.
  - Corrida `humo-83151ab3`: 2 turnos, 1 llamada `leer_archivo`,
    tokens 1035/25, cierre respuesta_final "Arnés Fractal" (título
    correcto del README). Log JSONL en `logs/kali/`.

## 2026-12-16 — Pieza 3: mediador + sandbox
- `arnes/politica.py`: niveles L0–L5 por agente/tarea, vencimiento,
  presupuesto de llamadas, validación de URL (https, dominio concedido,
  loopback/privados denegados por defecto anti-SSRF).
- `arnes/mediador.py`: esquema estricto, política, redacción de
  canario/credenciales, salida marcada dato no confiable y acotada,
  denegaciones registradas con motivo.
- `arnes/sandbox.py`: argv lista blanca sin shell, entorno mínimo,
  timeout con kill de grupo, salida acotada; bubblewrap con sonda de
  disponibilidad y respaldo endurecido.
- Herramientas por nivel: leer (L1), escribir (L2), ejecutar (L3),
  navegar (L4), proponer_memoria, leer_honeycomb sin capacidad.
- Correcciones Pieza 1: base_url del adaptador validada (loopback http
  o https) y límite de respuesta del modelo 4 MiB.
- Tests 33/33: suite de denegación 10/10 escapes 0 + regresión Pieza 1.

## 2026-12-17 — Piezas 6–7: estado y memoria en Honeycomb, cierre fase 1
- `arnes/honeycomb.py`: cliente del namespace Roma en el panal
  (`data/roma/`, manifiesto propio), paquetes DMX1 cifrados por bloque,
  hash sha256 verificado al leer, llave maestra nunca en Roma.
  Sin Honeycomb alcanzable, Roma se niega a guardar estado.
- Round-trip verificado entre procesos: escribir estado+memoria,
  proceso nuevo lee con hash. Primera tarea cerrada con evidencia
  leída desde Honeycomb (`cierre_fase1_honeycomb.py`).

## 2026-12-17 — Fase 2: R1/R3 + Piezas 8, 9 y 10
- R1: navegar revalida cada redirect y la IP resuelta (DNS privado denegado).
- R3: sandbox lee salida en streaming con corte en memoria.
- Pieza 8 agentes/cola, Pieza 9 watchdog/presupuestos, Pieza 10 banco
  de evaluación predeclarado con modelo nulo. Tests 42/42.

## 2026-12-17 noche — roma-fractal y herramienta calcular
- roma-fractal:1 a :4 creados y calificados; v3 10/20 y v4 7/20
  contra base 15/20, ninguna adoptada. Ver
  REPORTE_FASE2_Y_ROMA_FRACTAL_2026-12-17.md.
- Herramienta calcular determinista tras el mediador.
