# Auditoría contrato docs↔código — Roma / Arnés Fractal
Fecha: 2026-12-21 21:35 (America/Mexico_City) · Kali · HEAD `7516dcb` (main, ahead 1 de origin, sin push)

## Evidencia ejecutada
| Verificación | Comando | Resultado |
|---|---|---|
| Tests núcleo | `python3 -m pytest tests/ -q -rs` | 48 passed, 2 skipped (Honeycomb: sin `ROMA_TEST_PANAL`, R-M3) |
| Tests reevaluación | `python3 -m pytest eval_reevaluacion_kali/ -q` | 15 passed |
| unittest | `python3 -m unittest discover -s tests` | 28 OK |
| Especialistas | `python3 verificar_especialistas.py` | ok=true (gsm8k, qwen7b, llama31-8b); MD5/tamaño/testzip/chat_template/secretos OK; log `logs/verificacion_especialistas_2026-12-21_213537.json` |
| Ollama | `curl :11434/api/tags` | `roma-fractal:1` digest `75330757a522` = `:1-reeval`; 3× roma-v2, lora:merged, pokemon-tcg presentes |
| Router | `ModelRouter.seleccionar` / `router_especialistas.especialista_para` (sin inferencia) | ver hallazgos |

## Matriz esperado vs observado
| Contrato (docs) | Observado | Estado |
|---|---|---|
| Identidad vigente `roma-fractal:1`, digest 75330757… | router_especialistas, model_router, especialistas.json y Ollama coinciden | OK |
| Especialistas adoptar=true, publicar=false | registro v2 y verificador | OK |
| Ecosistema vivo en Ollama (6 modelos) | presentes; además `roma-fractal:1-reeval` (mismo blob, no listado) | OK (nota) |
| README Pruebas: "20 tests" unittest | 28 | **Drift → corregido** |
| README Tests: "42/42 con panal"; skip si no hay panal | 50 (48+2 skip); skip depende de `ROMA_TEST_PANAL` explícito, no de la presencia del panal | **Drift → corregido** |
| AGENTS/README: "disciplina Roma explícita → v2:qwen7b (+180/+150)" en `model_router` | Cualquier keyword Roma da +300 a identidad, que supera a qwen7b (+180). Barrido 128 combinaciones: qwen7b elegido 2 veces; identidad 70 | **Mismatch — decisión del Capitán** |
| Keyword `"roma"`/`"fractal"` en `_es_tarea_roma` | substring: "historia de Roma antigua" activa bonus Roma → identidad | Riesgo (falso positivo) |
| router_especialistas: código→Qwen v2, general→Llama v2, mate→GSM8K, fallback identidad | coincide | OK |
| Pokémon → lora:merged en model_router | OK; router_especialistas lo clasifica "general" → Llama v2 (no conoce Pokémon) | Nota: dos routers con mapas distintos |
| Nada sin push sin decisión del Capitán | commit `7516dcb` local, no empujado | OK |

## Cambios hechos
- README: conteos de tests y condición real del skip de Honeycomb.
- CHANGELOG: entrada de esta auditoría.

## Riesgos / pendientes (no tocados)
1. `model_router`: definir si qwen7b debe ganar en disciplina Roma explícita (bajar +300 a solo PERSONALIDAD_CAPITAN, o subir bonus v2) o corregir la doc. Arquitectura → Capitán.
2. Keywords por substring en `_es_tarea_roma`.
3. Residuales vivos de RESIDUALES.md (R-M2, Pieza 11, Pieza 12, banco adversarial, clave de cola, template `propia_roma_llama3`).

## Resolución (misma noche, orden del Capitán "revisa y fixea")
| Hallazgo | Estado | Evidencia |
|---|---|---|
| Identidad +300 eclipsa a qwen7b en disciplina Roma | **Corregido** | `tests/test_model_router.py::TestSeleccionContrato`; barrido 128 combos: qwen7b 2→26 |
| `_es_tarea_pokemon` por subcadena (tool/meta/item/regla → Pokémon) | **Corregido** (encontrado en barrido de hermanos) | `TestDeteccionPokemon`; humo `tool_no_pokemon` |
| `_es_tarea_roma` por subcadena / histórico / "fractal" | **Corregido** | `TestDeteccionRoma` |
| `router_especialistas`: "capitan" por subcadena gana a código | **Corregido** | 2 tests nuevos en `test_router_especialistas.py` |
| Docs de router y conteos | **Corregido** | AGENTS, README, CHANGELOG (séptima tanda) |
| `router_especialistas` sin Pokémon | Documentado como alcance (registro v2 = 3 PEFT) | AGENTS |
| `roma-fractal:1-reeval` no listado | Documentado como alias del mismo blob | AGENTS |

Remedición: `pytest tests/` 63 passed + 2 skip; `pytest eval_reevaluacion_kali/` 15/15;
`humo_router_vivo.py` 5/5 en vivo (`logs/humo_router_vivo_2026-12-21_214434.json`).
Evaluaciones de modelo no remedidas: llaman al modelo fijo, no al router; pesos sin cambios
(`verificar_especialistas.py` ok=true esta misma noche).
