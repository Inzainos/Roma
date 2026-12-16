# Estudio Ollama — mapa NÚCLEO / SERVIDOR / API / CLI (Programación)

**Orden del Capitán 2026-12-16 12:06 CST.** Estudiar la estructura del
repositorio de Ollama en GitHub para aprender; nuestros archivos nacen desde
cero, no se copia código ni archivos. Esto es el mapa de mi frente.

**Método:** árbol completo del repo vía API de GitHub hoy (rama main,
2,192 rutas, sin truncar; guardado en `estudio-ollama/arbol.json`), más
lecturas de arquitectura de terceros para el rol de cada pieza. Solo
estructura y tamaños; no se leyó ni se copió código fuente.

## La idea en una frase

Ollama es **un solo binario que son dos programas**: una CLI delgada que le
habla por HTTP a su propio servidor, y un servidor que supervisa la
inferencia en **subprocesos** que nunca viven en su espacio de memoria.
Todo lo demás cuelga de esas dos decisiones.

## Mapa de mi frente

### `main.go` (180 B) — la puerta
Cuatro líneas: entrega el control al paquete `cmd`. Nada más. Lección de
higiene: el punto de entrada no decide nada.

### `cmd/` (122 rutas; 794 KB de código, 1,500 KB de tests) — la CLI
- `cmd.go` (80 KB): define todos los comandos (run, serve, pull, push, list,
  ps, show, cp, rm, stop…) con la librería cobra. Cada comando es un cliente
  HTTP del servidor; la CLI no carga modelos.
- `start.go` + variantes por sistema: arrancar el servidor como servicio.
- `interactive.go` (26 KB): el REPL de `ollama run`.
- `launch/` (63 archivos) y `tui/` (11): integraciones con editores/agentes
  ajenos y la interfaz de terminal. **Es la mayor parte del peso de `cmd/` y
  es exactamente lo que no necesitamos**: alcance de producto, no de motor.
- Comandos ocultos: `runner` (el subproceso de inferencia se re-ejecuta a sí
  mismo) y `gpu-discover`.

### `api/` (19 rutas; 70 KB código, 55 KB tests) — el contrato
- `client.go` (18 KB): cliente HTTP cuyos métodos calcan la API REST 1:1.
  La propia CLI lo usa; cualquier lenguaje puede hacer lo mismo (nuestro
  adaptador ya lo hace en Python).
- `types.go` (48 KB): **un solo archivo de tipos** compartido por cliente y
  servidor. El contrato vive en un lugar y nadie inventa formatos locales.

### `server/` (80 rutas; 444 KB código, 934 KB tests) — el cerebro
- `routes.go` (112 KB): la tabla de rutas HTTP (`/api/chat`, `/api/generate`,
  `/api/embed`, `/api/pull`, `/api/tags`, `/api/ps`…) y los handlers.
  Archivo monolito: funciona, pero es el que más duele mantener.
- `sched.go` (62 KB): **el scheduler**, la pieza más valiosa del servidor.
  Decide qué modelo queda cargado en VRAM, estima cuánto cabe en cada GPU,
  desaloja, aplica keep-alive (descargar tras inactividad), cola de
  peticiones con canales. Es, en el fondo, su cola con prioridad y su
  gestión de memoria de GPU.
- `model.go`, `images.go`, `download.go`, `create.go`: modelos como
  manifiestos y capas tipo contenedor, descarga del registro con
  verificación. `prompt.go`: armado del prompt con plantilla.
- Tests que pesan **el doble que el código** (934 KB vs 444 KB). Cultura,
  no accidente.

### `llm/` (32 rutas; 155 KB código) — el supervisor de subprocesos
- `llama_server.go` (96 KB): lanza el motor de inferencia como **subproceso**
  (`llama-server` de llama.cpp para GGUF) y le habla por HTTP loopback en un
  puerto privado: completar, chat, embeddings, tokenizar, esperar a que
  esté listo, cerrar. Interfaz única hacia el scheduler.
- Archivos por sistema operativo (`llm_linux.go`, `llm_windows.go`,
  `llm_darwin.go`) y por GPU: el desorden de plataformas queda encerrado
  aquí, no regado por el repo.

### `runner/` ya no existe — la lección del recambio
La carpeta `runner/` de versiones anteriores desapareció de la raíz. Hoy la
inferencia GGUF va al subproceso llama.cpp vía `llm/`, y el motor nativo
nuevo vive en `mlxrunner/` (519 archivos, Apple Silicon). **Pudieron cambiar
el motor entero sin tocar servidor ni API porque la frontera era un
subproceso con HTTP.** Es la validación más fuerte de nuestro diseño de
subproceso por corrida.

### Piezas vecinas que tocan mi frente
- `openai/` (136 KB), `anthropic/` (49 KB), `middleware/` (16 archivos):
  compatibilidad como **traductores** sobre los handlers nativos. No
  duplican el motor; traducen dialectos en la puerta.
- `tools/` (4 archivos), `thinking/` (4), `template/` (104 plantillas),
  `model/parsers` + `model/renderers` (169 archivos): **el dialecto de cada
  familia de modelo es donde vive el peso real** — cómo pide herramientas,
  cómo marca pensamiento, qué plantilla de chat usa. Valida nuestro
  adaptador por familia y el respaldo de formato que medimos hoy con qwen.
- `discover/` (116 KB): descubrir GPU y memoria, separado en un solo lugar.
  La verdad del hardware no se asume, se mide.
- `envconfig/` (18 KB): toda la configuración por variables de ambiente con
  valores por defecto, en un solo paquete.
- `manifest/` (5 archivos): modelos direccionados por contenido, como
  contenedores. Idea prestada de Docker, aplicada a pesos.

## Qué vale la pena aprender para nuestra estructura

1. **CLI delgada sobre servidor propio.** Cuando el Arnés Fractal tenga CLI,
   que sea cliente HTTP del motor, no un segundo motor. Un solo lugar decide.
2. **Inferencia/ejecución en subproceso supervisado, nunca en el proceso
   principal.** Ya lo traíamos (sandbox Pieza 5); Ollama prueba que además
   permite recambiar el motor sin tocar lo demás.
3. **Un solo contrato de tipos.** Nuestro formato interno de mensajes del
   loop es ese contrato; que ningún adaptador invente el suyo.
4. **Traductores en la puerta, motor único adentro.** Ellos traducen
   dialectos que entran (OpenAI/Anthropic); nosotros traducimos dialectos
   que salen (cada familia de modelo). Misma idea, dirección contraria.
5. **El dialecto por familia es trabajo real y permanente** (template +
   parsers + tools + thinking ≈ 280 archivos). Nuestro adaptador por
   familia debe esperar crecer ahí, con tests por familia.
6. **Configuración en un solo lugar** (envconfig) y **verdad del hardware
   medida en un solo lugar** (discover). Nuestro registro de capacidades
   medidas va en esa línea.
7. **Tests que pesan más que el código** en las piezas críticas. Ya vamos
   en esa cultura; mantenerla por pieza.

## Qué haríamos distinto / más eficiente

1. **No reconstruir el scheduler de VRAM.** Ollama ya lo hace y es su razón
   de ser como runtime. Nuestra cola agrupa tareas por modelo para no pagar
   el swap; el resto lo delegamos. Ellos gastan 62 KB + discover entero en
   eso; nosotros cero.
2. **Archivos chicos por pieza, no monolitos.** `routes.go` de 112 KB y
   `cmd.go` de 80 KB son el costo de crecer sin partir. Nuestras 12 piezas
   con archivos propios evitan ese dolor desde el diseño.
3. **Sin alcance de producto.** Nada de app de escritorio, TUI, nube ni
   integraciones `launch/`: eso es la mitad de su `cmd/`. Nuestro motor es
   para el enjambre, no para el mercado.
4. **Estado y memoria fuera del proceso, en Honeycomb.** Ollama guarda
   modelos en disco y estado en memoria del servidor; si el servidor muere,
   la conversación muere. Nuestro estado vive en el panal y sobrevive al
   proceso: ahí sí podemos ser más eficientes que ellos, porque nacemos
   con base propia.
5. **Evidencia como ciudadano de primera clase.** Ollama loguea para
   depurar; nosotros logueamos para verificar (md5 por vuelta, cierre solo
   con evidencia). Su API no devuelve procedencia; la nuestra nace con ella.

## Cierre

El estudio confirma el diseño del Arnés Fractal en lo esencial — motor
propio, subprocesos, adaptadores por familia, contrato único — y marca
dónde no gastar: scheduler de GPU, producto de escritorio, monolitos.
Nada copiado; mapa de estructura con tamaños medidos hoy.
