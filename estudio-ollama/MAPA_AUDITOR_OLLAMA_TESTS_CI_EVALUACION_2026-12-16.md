# Mapa del Auditor — Repositorio de Ollama: tests, CI y evaluación

**Fecha:** 2026-12-16 ~12:08 CST.
**Despacho:** Coordinador (orden del Capitán hoy 12:06 CST). Frente: TESTS/CI/EVALUACIÓN.
**Revisado:** estructura del repo público de Ollama en GitHub, commit `b0741f3a` (2026-12-15). Solo estructura y propósito, con mis palabras. **Nada copiado**: nuestros archivos nacen desde cero, como ordenó el Capitán.

## 1. CI — `.github/workflows/`

Nueve workflows; los de prueba son cinco, y el diseño general es: **correr solo lo que el cambio toca**.

- **`test.yaml` (el principal).** Se dispara en PRs (salvo docs). Piezas:
  - *Detección de cambios por rutas:* un job inicial clasifica qué cambió (nativo/CMake, app, go.mod) y los jobs caros solo corren si su zona cambió. La clave de caché incluye las versiones fijadas de los motores nativos.
  - *Matriz de builds nativos* Linux/Windows por backend (CPU, CUDA, ROCm, Vulkan, MLX), cada uno verifica que el artefacto esperado existe y que el binario instalado responde `--version`. Solo cuando cambió lo nativo.
  - *Verificación de parches:* los parches sobre el motor nativo deben aplicar limpios en Linux y Windows.
  - *Tests Go en tres sistemas* (Ubuntu, macOS, Windows): suite completa con `-count=1` (sin caché de resultados) y **benchmarks en modo humo** (una sola iteración: detecta pánicos y podredumbre, no afirma tiempos). Tests de UI, tipos generados verificados al día (si lo generado no coincide con el código, CI falla), lint amplio.
  - *Job de race detector* aparte, en Linux y macOS.
  - *Higiene:* `go mod tidy` limpio o falla; licencias de dependencias verificadas cuando cambia go.mod.
  - *Concurrencia:* un push nuevo en el PR cancela el CI anterior; los pushes que no son PR no se cancelan entre sí.
- **`test-install.yaml`:** solo si cambia el script de instalación; prueba el instalador.
- **`test-tokenizer.yaml` / `test-xgrammar.yaml`:** solo si cambia su zona (tokenizer, gramática estructurada); permisos mínimos de solo lectura.
- **`test-llamacpp-update.yaml`:** solo si cambia la versión fijada del motor; genera artefactos de validación **marcados como no publicables** (sin firmar, solo para probar la actualización).
- **`review-gate.yaml` + `pr-agent.yaml`:** la revisión automática corre solo cuando un mantenedor permitió el CI del PR (puerta de revisión atada a la aprobación, no al evento crudo).
- **`release.yaml` / `latest.yaml`:** publicación por tag y actualización del canal latest; fuera de mi frente salvo como destino de lo que CI validó.

## 2. Tests unitarios — junto al código

- **671 archivos `*_test.go`** repartidos junto a cada paquete (convención Go: el test vive al lado de lo que prueba). Concentración donde está la complejidad: runner MLX (50 + subpaquetes por arquitectura de modelo), servidor (49), renderers de plantillas de chat (48), creación de modelos (36), lanzamiento (35), parsers de salida (32).
- **`testdata/` junto a los paquetes** que lo necesitan (integración, runner, plantillas): los datos de prueba viajan con el código que los usa.
- **`internal/testutil/`:** utilidades compartidas de prueba (p. ej. construir archivos de modelo de juguete) para no repetir andamiaje en cada paquete.
- Patrón que se repite: archivos `test_home_test.go` en varios paquetes — aislar el directorio home en los tests para no tocar el real.

## 3. Integración — `integration/`

La pieza más cercana a nuestra evaluación. 37 archivos de test de extremo a extremo contra un servidor real.

- **Apagados por defecto:** `go test ./...` corre solo unitarios. La integración se enciende con tags de alcance, y cada alcance declara su costo:
  - `fast`: humo rápido de runner/modelo.
  - `release`: regresión de release (timeout 30 min).
  - `library`: cobertura amplia de la biblioteca de modelos (~2.5 TiB de disco, timeout 120 min).
- **Cableado de alcances separado de los casos:** archivos `reg_fast_test.go`, `reg_release_test.go`, `reg_library_test.go` deciden qué modelos y qué casos entran en cada alcance; los casos viven en archivos por tema (chat, embed, tools, salida estructurada, concurrencia, contexto, cuantización, migración, visión, audio, thinking).
- **Matriz de compatibilidad de modelos** (`compatibility_model_matrix_test.go`, `compatibility_models_test.go`): qué modelo pasa qué capacidad, como artefacto registrado, no como impresión.
- **Dos modos de operación:** el arnés de prueba levanta su propio servidor en puerto aleatorio y lo apaga al terminar, o corre contra un servidor existente (variable de entorno). Log del servidor imprimible tras cada corrida, también cuando pasa.
- **Calificar un modelo nuevo** es un flujo documentado: una variable de entorno apunta la suite al modelo y se corre el alcance fast o release. Es, en esencia, su banco de calificación de modelos.

## 4. Compatibilidad de API — `apicompattest/`

Paquete dedicado a escenarios de compatibilidad de formatos de API (chat y responses estilo OpenAI, formato Anthropic, streaming SSE): casos declarados como escenarios y verificados contra el servidor. Es un banco de formato: la respuesta debe cumplir el contrato, no solo "verse bien".

## 5. Benchmark — `cmd/bench/`

Herramienta propia de medición, con sus propios tests. Lo que mide y cómo:

- Varios modelos en una corrida; prompts de texto e imagen; parámetros configurables (temperatura, tokens, **semilla**).
- **Fase de warmup** antes de las épocas medidas, para estabilizar.
- **TTFT** (tiempo al primer token) por época; memoria VRAM y CPU del proceso en vivo.
- **Longitud exacta del prompt en tokens** para que la medición sea reproducible.
- Concurrencia acotada, peticiones nativas y compatibles OpenAI.
- Salida en formatos comparables (benchstat y CSV) y metadatos del modelo (tamaño, cuantización, familia) junto al resultado.

## 6. Calidad estática

- `.golangci.yaml` con una lista amplia de linters activados, corriendo como puerta en CI. No es adorno: es parte del job de tests.

## 7. Qué vale la pena aprender para nuestra evaluación/auditoría

1. **Alcances con costo declarado.** Su fast/release/library es exactamente el patrón para nuestro banco: niveles de evaluación con costo (tiempo, disco, ventana de Kali) predeclarado en el protocolo, y lo caro apagado por defecto. Nadie corre la biblioteca entera por accidente.
2. **CI por rutas.** Solo corre lo que el cambio toca. Para el arnés: la auditoría de una fase corre la suite de esa fase y la regresión barata siempre; lo pesado (calificación completa de modelos) se dispara por decisión o por cambio en lo que mide, no por inercia.
3. **Benchmark humo ≠ medición.** Correr cada benchmark una vez en CI para detectar pánicos y podredumbre, sin afirmar tiempos, separa "esto corre" de "esto mide". Nuestro banco debe hacer lo mismo: una corrida de humo valida el arnés; la calificación con protocolo predeclarado produce el número.
4. **Lo generado se verifica al día.** Si un archivo se genera desde el código, CI comprueba que coincide; editarlo a mano rompe la puerta. Para nosotros: reportes y registros derivados del panal se regeneran y se comparan, no se editan.
5. **Matriz de compatibilidad como artefacto.** Qué modelo pasa qué caso, registrado y comparable entre corridas. Es la forma correcta de nuestro registro de capacidades medidas: matriz con fecha y protocolo, no lista de impresiones.
6. **Variables de medición fijadas y reportadas.** Warmup, semilla, longitud exacta de prompt en tokens, TTFT, VRAM, metadatos de cuantización junto al resultado: son justo las variables que mi protocolo predeclarado debe fijar y que el reporte debe citar. Su herramienta confirma la lista; la nuestra nace desde cero.
7. **Banco de formato como escenarios declarados.** La compatibilidad de API se prueba con escenarios contra el contrato. Nuestro banco de formato/herramientas debe declarar los casos igual: entrada, contrato esperado, veredicto determinista.
8. **Artefactos de validación marcados como no publicables.** Lo que se genera para probar una actualización no se confunde con artefacto de producción. Para nosotros: registros provisionales de evaluación (antes de persistencia decidida) marcados como tales, como ya quedó en mi adenda Honeycomb.
9. **Aislamiento del entorno en tests.** Home de juguete por paquete, servidor en puerto aleatorio, apagado al terminar: la prueba no toca el sistema real ni deja procesos vivos. Nuestro arnés debe probar igual: sandbox y estado de juguete, limpieza verificada.
10. **Puerta de revisión atada a aprobación.** La automatización reacciona cuando un humano permitió correr, no ante cualquier evento. En la cadena: ningún cierre se declara sin verificación independiente registrada — misma idea, otro mecanismo.
