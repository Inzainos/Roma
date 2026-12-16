# Mapa APP/UI/DOCS DE USO — repositorio de Ollama (estudio de estructura)

**Fecha:** 2026-12-16 ~12:08 CST · **Autor:** El Diseñador UX (frente APP/UI/DOCS DE USO)
**Fuente:** repo ollama/ollama en GitHub, HEAD `b0741f3…`, listado por el conector de GitHub (solo nombres, tipos y tamaños; no se leyó ni se copió código).
**Principio del Capitán respetado:** nuestros archivos nacen desde cero; esto estudia estructura, no copia código ni archivos. "Qué hace cada pieza" se infiere de nombre, lugar y tamaño; donde es inferencia, se dice.

## §1. Mapa de carpetas y archivos del frente

### app/ — la aplicación de escritorio

| Pieza | Qué es (inferido de estructura) |
|---|---|
| `ui/` | La interfaz de la app: `ui.go` (59,552 B, el archivo grande), `app.go`, `extract.go`, subcarpetas `app/` y `responses/`, y `ui_test.go` (36,834 B — la UI tiene tests como el código). |
| `webview/` | Enlace a webview nativo: `webview.go` + `glue.c`/`webview.cc` y cabeceras vendidas (`WebView2.h` 2.47 MB, `webview.h`). La app pinta HTML en una ventana nativa, sin navegador externo. |
| `wintray/` + `darwin/` | Bandeja del sistema en Windows y la parte macOS, cada plataforma en su carpeta. |
| `dialog/` | Diálogos nativos (inferido: selectores/avisos del sistema operativo). |
| `updater/` | Actualización de la app. El estado "hay actualización" también vive en el icono: `assets/tray_upgrade.ico` junto a `tray.ico`. |
| `assets/` | Iconos e imágenes incrustados (`assets.go` los embebe; `app.ico`, `background.png`, `setup.bmp` del instalador). |
| `store/` | Almacén local de la app (inferido: ajustes/estado de la interfaz). |
| `server/` | El puente de la app con el servidor local (inferido: la app levanta o se conecta al motor). |
| `auth/`, `tools/`, `types/`, `format/`, `version/`, `logrotate/`, `cmd/` | Piezas de apoyo: autenticación, herramientas, tipos, formato, versión, rotación de logs y el punto de entrada. |
| `ollama.iss` (12,924 B) + `ollama.rc` | Instalador de Windows (Inno Setup) y recurso de Windows. El instalador es parte del árbol de la app, no un añadido. |
| `README.md` | La leyenda de la carpeta. |

### cmd/ — la interfaz de terminal (CLI + TUI)

| Pieza | Qué es |
|---|---|
| `cmd.go` (79,786 B) | El CLI completo: comandos y su salida. |
| `interactive.go` (25,503 B) | La sesión interactiva de chat en terminal. |
| `tui/` | Componentes de interfaz de terminal, cada uno con su test: `selector.go` (30,405 B, selector de modelo), `confirm.go`, `signin.go`, `spinner.go`, `welcome.go`, `tui.go`. |
| `welcome.go`, `editor_unix.go`/`editor_windows.go`, `start*.go` | Bienvenida, editor externo por plataforma y arranque por plataforma (`start_darwin.go`, `start_windows.go`, `start_default.go`): las diferencias de plataforma viven en archivos nombrados, no en condicionales regados. |
| `launch/`, `bench/`, `config/`, `decide.go`, `speech.go`, `cloud_suggest.go` | Lanzamiento, banco de pruebas, configuración y piezas menores de la superficie CLI. |

### docs/ — documentación para el usuario (sitio MDX en el repo)

| Pieza | Qué es |
|---|---|
| `quickstart.mdx`, `index.mdx`, `cli.mdx` | Entrada: inicio rápido, portada y referencia del CLI. |
| `faq.mdx` (20,799 B), `troubleshooting.mdx` | Preguntas frecuentes y solución de problemas como piezas de primera clase, no apéndices. |
| `modelfile.mdx` (13,006 B), `template.mdx`, `context-length.mdx`, `import.mdx` | Referencia de uso: Modelfile, plantillas, contexto, importación de modelos. |
| `capabilities/` (10 págs.) | Una página por capacidad: `tool-calling.mdx` (22,213 B, la mayor), `web-search`, `decision`, `structured-outputs`, `thinking`, `embeddings`, `vision`, `audio`, `speech`, `streaming`. |
| `api/` (9 págs.) + `api.md` (54,888 B) + `openapi.yaml` (88,661 B) | Documentación de API en tres capas: guía por tema (compatibilidad OpenAI/Anthropic, errores, streaming, autenticación), referencia larga y especificación OpenAPI junto a la prosa. |
| `integrations/` (27 págs.) | Una página por herramienta que se conecta (editores, agentes, plataformas). La lista misma es un mapa del ecosistema. |
| `linux.mdx`, `macos.mdx`, `windows.mdx`, `docker.mdx`, `gpu.mdx` (11,960 B) | Instalación y hardware por plataforma. |
| `docs.json`, `styling.css`, logos/favicons, `images/` | Configuración y piel del sitio de docs. |
| `tools/extract-examples/` | Herramienta que extrae los ejemplos de los docs (inferido: los ejemplos se verifican, no se copian a mano). |
| `development.md`, `examples.md`, `cloud.mdx`+`cloud/`, `teams.mdx`+`teams/` | Desarrollo, ejemplos y las superficies cloud/equipos. |

La raíz también trae `README.md` (19,433 B) como puerta de entrada y `CONTRIBUTING.md`/`SECURITY.md`. El resto del repo (motor, servidor, modelos) es de otros frentes y no se mapea aquí.

## §2. Qué vale la pena aprender para nuestro dashboard

1. **Una sola superficie, sin expansión de framework.** La app de escritorio es un webview nativo con un archivo UI principal y assets incrustados. Refuerza mi recomendación (§2 de mi aporte): web propia ligera, front estático, tres pantallas. Nada de construir una plataforma para mostrar estado.
2. **El estado se ve de un vistazo, incluso fuera de la ventana.** Hay un icono de bandeja distinto para "hay actualización". Equivalente nuestro: la compuerta "esperando decisión" con banner persistente (ya en mi aporte) — y si algún día hay app de escritorio, el estado vive también en el icono.
3. **La UI nunca rodea al motor.** app/, cmd/ y el servidor son árboles separados; la interfaz habla con el motor. Confirma lo consignado en mi §7: el dashboard habla solo con el motor propio sobre Honeycomb; Ollama (runtime) se muestra a través del motor, nunca por fuera.
4. **La terminal es interfaz de primera clase.** `cmd/tui` tiene selector, confirmación, spinner y bienvenida, todo con tests. Para nosotros: antes del dashboard web (Fase 5), un comando de estado del arnés es la superficie barata y honesta; y la UI se prueba como el código (`ui_test.go` 36.8 KB no es decoración).
5. **Docs por capacidad, FAQ y troubleshooting de primera clase, ejemplos extraídos por herramienta.** Para el arnés: una página por capacidad/herramienta, los ejemplos verificados en vez de copiados a mano, y la especificación de la API del motor junto a la prosa (nuestro equivalente del `openapi.yaml`). Nace con el código, como ya manda nuestra regla README + CHANGELOG.
6. **Instalador, actualización y rotación de logs son UX.** Viven en el árbol de la app (`ollama.iss`, `updater/`, `logrotate/`), no como ocurrencias tardías. Nuestro dashboard debe mostrar versión, estado de actualización e higiene de logs con la misma honestidad que el resto.
7. **Plataforma aislada por carpeta/archivo nombrado** (`darwin/`, `wintray/`, `editor_unix/windows.go`). Si el arnés llega a escritorio algún día, ese es el patrón; hoy no cambia la recomendación web.

## §3. ETA

Mapa entregado hoy (este documento). Sin trabajo pendiente de este frente hasta la consolidación; el diseño del dashboard sigue con su ETA ya reportada (1 día tras las decisiones del Capitán; construcción 3–5 días solo después de las Fases 1–4).
