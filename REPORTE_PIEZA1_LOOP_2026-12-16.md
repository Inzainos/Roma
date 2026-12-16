# Arnés Fractal — reporte Pieza 1 (Loop), 2026-12-16

**Orden:** Capitán 11:47 CST (TABLERO l.37144), empezar por la Pieza 1.
**Chat que la lleva:** Programación. **Estructura:** `arnes-fractal-piezas.md`
(42 l. / md5 `f75651ad…`), leída completa. Orden de armado paso 1:
Loop + adaptador Ollama + 1 herramienta + log. **HECHO.**

## Qué se construyó (archivos propios desde cero, solo stdlib)

En `~/workspace/arnes-fractal/` (copia de trabajo en la Kali:
`/home/deamon/arnes-fractal/`):

| Archivo | Líneas | md5 |
|---|---|---|
| `arnes/loop.py` | 283 | `23a68f94…` |
| `arnes/adaptador_ollama.py` | 185 | `79c186a5…` |
| `arnes/herramientas.py` | 70 | `a302811b…` |
| `arnes/mediador_minimo.py` | 60 | `7a4cf6fa…` |
| `arnes/registro.py` | 29 | `e0797564…` |
| `arnes/__init__.py` | 25 | — |
| `tests/test_loop.py` | 206 | `83c5287e…` |
| `tests/test_adaptador.py` | 60 | `28e0578c…` |
| `humo_ollama.py` | 66 | `75c4fbcc…` |
| `README.md` / `CHANGELOG.md` / `AGENTS.md` | 40 / 28 / 18 | — |

- **Loop:** manda mensajes al modelo, pasa llamadas al mediador, devuelve
  resultados y repite. Cierra por respuesta final, presupuesto agotado
  (turnos, tokens, tiempo, llamadas), watchdog (3 vueltas idénticas
  seguidas) o decisión del Capitán (callback o archivo de alto). Cada
  vuelta en log JSONL con hora, tokens y md5.
- **Adaptador Ollama:** API nativa `/api/chat`; Ollama solo runtime.
- **Herramienta:** `leer_archivo`, jaula de ruta, límite de salida 32 KiB,
  registro declarativo con esquema/permisos/timeout.
- **Mediador mínimo:** costura de la Pieza 3; validación de esquema con
  rechazo total ante formato inválido.

## Evidencia

- **Tests: 20/20 en verde** (`logs/tests-pieza1-2026-12-16.log`): cierres
  por respuesta final, presupuesto de turnos y de tokens, watchdog,
  decisión del Capitán, archivo de alto, herramienta desconocida,
  argumentos inválidos, jaula de ruta, log JSONL con md5 por vuelta,
  error de adaptador, y 8 tests del respaldo de formato.
- **Humo en vivo en la Kali** (Ollama 0.32.7), corrida `humo-83151ab3`:
  `qwen2.5-coder:7b` llamó `leer_archivo(README.md)`, el loop devolvió el
  contenido y el modelo respondió **"Arnés Fractal"**, el título correcto.
  2 turnos, 1 llamada, tokens entrada/salida 1035/25, cierre
  respuesta_final. Log completo en `logs/kali/corrida-humo-83151ab3.jsonl`
  (md5 `e3984eef…`).

## Hallazgos medidos (para el registro de modelos y la Pieza 10)

1. **`qwen2.5-coder:7b` emite la llamada como texto JSON**, no como
   `tool_calls` estructurado vía Ollama. Primera corrida cerró en 1 turno
   con el JSON como respuesta final. El adaptador ganó respaldo de formato
   estricto: todo el contenido debe ser el objeto JSON con nombre de
   herramienta declarada y argumentos objeto; si no, es texto final.
2. **`gemma3:4b` no soporta tools en Ollama**: HTTP 400
   `registry.ollama.ai/library/gemma3:4b does not support tools`,
   verificado con curl directo. Sin tool-calling nativo; si se califica,
   será sin herramientas o con formato de texto inducido por prompt.

## Lo que NO trae todavía (por diseño de piezas)

- Mediador completo L0–L5 (Pieza 3), sandbox (Pieza 5), estado y memoria
  en Honeycomb (Piezas 6 y 7), agentes (Pieza 8), banco (Pieza 10).
- Streaming en el adaptador; segundo adaptador (NVIDIA API) de respaldo.

## Siguiente paso del orden de armado

Paso 2: Mediador + sandbox. Espera despacho/orden; Programación listo
para órdenes directas del Capitán en su chat.
