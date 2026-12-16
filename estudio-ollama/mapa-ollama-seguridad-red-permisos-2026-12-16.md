# Mapa Ollama (GitHub) — frente seguridad / red / permisos

Fecha: 2026-12-16. Orden del Capitán 12:06 CST vía Coordinador. Método: árbol del repo vía GitHub API (rama `main`, 2,192 entradas, sin truncar; último push 2026-12-16) y lectura de estructura de los archivos de mi frente. **Principio del Capitán cumplido: estudiar estructura, no copiar código ni archivos; los archivos de estudio temporales se borraron al terminar. Lo nuestro nace desde cero.**

## 1. Mapa de carpetas/archivos de mi frente

Raíz: `LICENSE` (MIT), `SECURITY.md` (reporte por GitHub Advisories, no issues públicos), `Dockerfile`, `go.mod`/`go.sum` (Go, dependencias fijadas), `.github/workflows/` (test, release con firma macOS/Windows, permisos acotados por job), `scripts/install.sh` / `install.ps1` (instaladores).

| Carpeta | Qué es en mi frente |
|---|---|
| `auth/` (1 archivo) | Firma del **cliente** hacia el registro de modelos: llave ed25519 local (`id_ed25519` en el home de Ollama). **No es autenticación de la API entrante.** |
| `server/auth.go` | Challenge del registro: obtiene token firmando un nonce; valida que el host del realm coincida con el host original para no filtrar tokens cross-origin. |
| `server/routes.go` | Superficie HTTP completa (API propia + compat OpenAI/Anthropic): CORS, middleware de Hosts permitidos, rutas de inferencia, pull/create/delete de modelos, proxies cloud que **borran el header Authorization** antes de reenviar. |
| `envconfig/` | Toda la configuración por variables de ambiente: `OLLAMA_HOST` (default `127.0.0.1:11434`), `OLLAMA_ORIGINS` (CORS), `OLLAMA_MODELS` (default `~/.ollama/models`), `OLLAMA_AUTH`, `OLLAMA_NO_CLOUD`, límites de cola/paralelismo, etc. |
| `middleware/` | Compatibilidad OpenAI/Anthropic, métricas, web search. No es capa de seguridad. |
| `transfer/` | Descarga/subida de blobs: verificación **sha256 contra el digest del manifiesto** (mismatch = error), validación de esquema y destino en redirects, streams paralelos. |
| `manifest/` | Manifiestos y rutas en disco: validación estricta de digest por regex (`sha256:<64 hex>`), blobs direccionados por contenido, manifiestos versionados. |
| `fs/` | Parsers de formatos de modelo (GGUF, safetensors): superficie de parsing de archivos no confiables. |
| `internal/proxy/`, `server/cloud_proxy.go` | Proxies hacia servicios cloud/escritorio: salida de datos y manejo de credenciales ajenas. |
| `app/` (304 entradas) | App de escritorio: actualizador, diálogos, superficie extra fuera del servidor. |

## 2. Riesgos de estructura (lo que el diseño deja abierto)

1. **Sin autenticación entrante por defecto.** La API local confía en el bind a loopback. Quien alcanza el puerto puede inferir, descargar, crear y **borrar** modelos. La carpeta `auth/` engaña: es firma hacia el registro, no control de acceso al servidor. Existe una variable `OLLAMA_AUTH`, pero el grueso del diseño asume "local = confiable".
2. **Exponer fuera de loopback apaga la protección de Host.** El middleware de hosts permitidos (defensa anti DNS-rebinding) solo actúa si el bind es loopback; con `OLLAMA_HOST=0.0.0.0` pasa todo. Y el `Dockerfile` oficial fija `OLLAMA_HOST=0.0.0.0:11434` sin usuario no-root visible: el contenedor nace expuesto y, sin red acotada, cualquiera en la red manda.
3. **CORS permisivo:** wildcard y extensiones de navegador permitidas, orígenes por defecto localhost/127.0.0.1/0.0.0.0. Una página web puede intentar hablarle a tu Ollama local; la defensa real es el middleware de Host, no CORS.
4. **Descarga de modelos = cadena de suministro.** Lo bueno: blobs verificados por sha256 y redirects validados (esquema/destino, anti-SSRF). Lo abierto: el manifiesto manda; si el registro o el nombre se comprometen, bajas otro modelo con digest válido. No hay firma del publicador verificada por el cliente más allá del TLS y el digest.
5. **Rutas y parsing:** digest validado por regex antes de tocar disco (bien), pero `create` acepta rutas locales y capas; los parsers GGUF/safetensors procesan archivos que pueden venir de terceros (superficie de fuzzing permanente).
6. **Cloud y proxies mezclados con lo local:** passthrough a cloud, proxies de escritorio y web search conviven en el mismo binario; el header Authorization se borra antes de reenviar (bien), pero la frontera local/cloud depende de configuración (`OLLAMA_NO_CLOUD`), no de separación física.
7. **Instaladores y release:** scripts de instalación con privilegios y workflows con secretos de firma; es el patrón normal, pero concentra confianza en el canal de distribución.

## 3. Qué aprender / qué evitar para lo nuestro

**Aprender (estructura, desde cero):**
- Configuración por variables de ambiente en un solo módulo (`envconfig/`): un lugar, defaults seguros (loopback), todo documentado. Encaja con la regla del Capitán: tokens y configuración en variables de ambiente.
- Blobs direccionados por contenido + verificación de digest antes de usar + validación de redirects: el mismo patrón que ya usamos con hashes en respaldos y paquetes.
- Validar identificadores por formato estricto antes de convertirlos en rutas (digest regex): igual que nuestro contrato solo-ID del panal.
- Middleware de Hosts permitidos contra DNS-rebinding cuando un servicio local escucha HTTP.
- Borrar credenciales antes de cualquier reenvío a terceros; validar host destino antes de mandar un token.
- `SECURITY.md` con canal privado de reporte y workflows con permisos mínimos por job y firma de releases.

**Evitar:**
- Confiar en loopback como única autenticación para un servicio que puede borrar/crear: nuestro arnés tendrá auth de transporte aunque escuche local (§12.2 H2 del aporte).
- Que exponer el servicio apague protecciones en silencio: si el bind deja de ser loopback, lo nuestro debe exigir auth y avisar, no abrirse.
- CORS wildcard con extensiones: orígenes explícitos y mínimos.
- Mezclar runtime local con cloud/proxies en el mismo proceso sin frontera dura: Ollama solo runtime local para el arnés; lo remoto (NVIDIA) entra por adaptador separado con redacción.
- Contenedor que nace en 0.0.0.0 y como root: lo nuestro, loopback y usuario mínimo por defecto.
- Parsers de formatos complejos sin sandbox: cualquier archivo de modelo/datos de terceros se parsea en el sandbox L1–L3 del arnés, no en el orquestador.

## 4. Licencias

Repo bajo **MIT** (LICENSE en raíz; licencias menores en subcarpetas de la app y prompts de bench). Estudiar la estructura no nos obliga a nada; si algún día se reutilizara código (no es el caso por orden del Capitán), MIT pediría conservar el aviso. Los modelos que Ollama descarga traen sus propias licencias, ajenas al repo: para el arnés, registrar licencia por modelo en el inventario junto al hash.

## 5. ETA

Mapa entregado hoy 2026-12-16, en el mismo turno del despacho (ETA cumplida). Si el Capitán quiere profundizar en alguna carpeta (p. ej. `transfer/` para el patrón de descarga verificada, o `fs/` para parsing en sandbox), cada una es medio día de mi frente con reporte propio.
