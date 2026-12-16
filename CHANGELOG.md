# CHANGELOG — Roma (Arnés Fractal)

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

## 2026-12-16 — Nace Roma (orden directa del Capitán 12:09 CST)

- Repositorio git local nuevo en la Kali: `/home/deamon/Roma`.
- Sembrado con la Pieza 1 vigente (loop + adaptador Ollama + primera
  herramienta + log), copiada desde `/home/deamon/arnes-fractal/`
  (original intacto). README/AGENTS/CHANGELOG actualizados a Roma.
- Nada a GitHub sin decisión del Capitán; secretos fuera del repo.

## 2026-12-16 — Estudio de Ollama entra a Roma (orden del Capitán 12:11 CST)

- Segundo commit: `estudio-ollama/` con 5 mapas por frente (núcleo,
  tests/CI, seguridad, docs/integraciones, app/UI) + `INDICE.md`.
  Hashes verificados contra los originales de esta caja; originales
  intactos. Estudiar la estructura, no copiar código: nuestros
  archivos nacen desde cero.
- PENDIENTE: mapa de Datos (modelo/almacenamiento), entra en commit
  posterior cuando llegue.
