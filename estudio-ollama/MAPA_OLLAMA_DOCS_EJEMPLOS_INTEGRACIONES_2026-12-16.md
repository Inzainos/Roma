# Mapa Ollama — docs / ejemplos / integraciones (2026-12-16)

Frente del Sabueso en el estudio de estructura ordenado por el Capitán
(2026-12-16 12:06 CST). Método: árbol real del repo oficial ollama/ollama en
GitHub vía conector (solo nombres, tipos y tamaños) e índices leídos en la
web. Commit observado en `main`: `b0741f3afda6eb4416849462805206a3937a5589`,
revisado 2026-12-16 ~12:09 CST. Principio respetado: no se copió código,
texto ni archivos; solo estructura, nombres, tamaños y URLs verificadas.
Nuestros archivos nacen desde cero.

## 1. Mapa de mi frente

### Raíz (60 entradas; solo lo de mi frente)

| Pieza | Tamaño | Qué hace | Para quién |
|---|---|---|---|
| `README.md` | 19,433 B | Puerta principal: descarga por plataforma, arranque rápido, biblioteca de modelos, personalización, referencia CLI resumida, API REST, integraciones de comunidad por categoría y backends. Landing, manual mínimo y directorio del ecosistema a la vez. | Usuario nuevo e integrador |
| `CONTRIBUTING.md` | 3,678 B | Cómo contribuir; gobierno de entrada al repo. | Desarrollador |
| `SECURITY.md` | 1,075 B | Canal y política de seguridad (detalle: frente Ciberseguridad). | Integrador / auditor |
| `LICENSE` | 1,058 B | Licencia del proyecto (nosotros: solo estudiar, no reutilizar). | Todos |
| `AGENTS.md` / `CLAUDE.md` | 358 B / 84 B | Instrucciones cortas para agentes de código. Pequeños a propósito: apuntan, no duplican. | Agentes / desarrollador |
| `.github/ISSUE_TEMPLATE/` | 4 archivos | Plantillas: bug (1,622 B, formulario YAML), feature request (84 B), model request (110 B), `config.yml` (313 B) que enruta a otros canales. | Usuario que reporta |
| `.pr_agent.toml` | 1,360 B | Configuración de revisión automática de PRs. | Mantenedores |

No hay carpeta `examples/` en la raíz en este commit: los ejemplos viven
repartidos (ver §3), dato importante contra la memoria de versiones viejas.

### `docs/` (35 entradas en el primer nivel)

Fuente de un sitio de documentación: archivos `.mdx`, `docs.json` (6,931 B)
como manifiesto de navegación/tema, `styling.css`, favicons y logos.
Conviven dos generaciones: páginas `.mdx` del sitio y referencias grandes en
Markdown plano (`api.md` 54,888 B, `development.md` 5,836 B) más
`openapi.yaml` (88,661 B) como especificación máquina-legible junto a la prosa.

Páginas sueltas por audiencia:

- **Arranque y plataformas (usuario):** `index.mdx` (1,468 B, portada),
  `quickstart.mdx` (7,674 B), `macos.mdx`, `linux.mdx`, `windows.mdx`,
  `docker.mdx`, `gpu.mdx` (11,960 B), `context-length.mdx`.
- **Referencia (usuario avanzado / integrador):** `cli.mdx`, `modelfile.mdx`
  (13,006 B), `import.mdx`, `template.mdx`, `api.md` + `openapi.yaml`.
- **Ayuda (usuario con problema):** `faq.mdx` (20,799 B, la página suelta más
  grande) y `troubleshooting.mdx` (7,837 B). Que FAQ pese más que quickstart
  dice dónde duele de verdad.
- **Producto/servicio:** `cloud.mdx`, `teams.mdx`.
- **Índice del repo:** `docs/README.md` (815 B) agrupa enlaces en tres bloques
  —empezar, referencia, recursos— y manda casi todo al sitio publicado
  docs.ollama.com (verificado en la web en el commit citado).
- **Ejemplos:** `examples.md` (467 B), página índice mínima.
- **Activos:** `images/` con 51 entradas, casi todas capturas de integraciones
  (varias de 0.5–3.7 MB; la mayor 3,743,227 B) y `images/launch-icons/` con
  8 iconos SVG de integraciones lanzables.

Subcarpetas:

| Carpeta | Contenido | Lectura estructural |
|---|---|---|
| `docs/api/` | 9 páginas: introducción, autenticación, streaming, errores, uso, balance, uso en nube, compatibilidades OpenAI (27,187 B) y Anthropic (10,887 B). | Referencia por tema, no un muro; compatibilidades con APIs ajenas como ciudadanas de primera clase. |
| `docs/capabilities/` | 10 páginas por capacidad: tool-calling (22,213 B, la mayor), búsqueda web, decisión, salidas estructuradas, embeddings, visión, audio, voz, streaming, thinking. | Documentar por capacidad observable, no por módulo interno. |
| `docs/integrations/` | 27 páginas: índice + 26 integraciones, mayoría de 0.9–2.6 KB. | Una página corta y uniforme por integración, capturas en `docs/images/`. |
| `docs/cloud/` | 5 páginas: modelos, API, uso, ciclo de vida, FAQ. | Nube documentada aparte del runtime local. |
| `docs/teams/` | 4 páginas: miembros, llaves API, ajustes, uso. | Administración como sección propia. |
| `docs/tools/extract-examples/` | README (1,120 B) + programa (3,268 B). | Herramienta interna para extraer ejemplos de la docs: se mantienen con programa, no a mano. |

### Ejemplos ejecutables

- `api/examples/` (compartido con Programación, una línea): README de 380 B y
  5 carpetas de un archivo cada una (`chat`, `generate`,
  `generate-streaming`, `multimodal`, `pull-progress`), programas mínimos de
  518–874 B. Ejemplo = una carpeta, un archivo, una idea.
- En el README, ejemplos incrustados en el flujo (arranque, personalizar,
  API) que derivan a ejemplos y a librerías cliente oficiales en repos
  separados (Python y JavaScript).

### Integraciones y ecosistema: tres capas

1. **Documentadas en el repo** (`docs/integrations/`, 26 páginas): camino
   soportado, página corta uniforme con capturas, mismo ciclo de revisión que
   el código.
2. **Listadas en el README** (comunidad por categoría: interfaces
   web/escritorio, terminal, editores, librerías, frameworks, bases de datos,
   móvil, plugins): directorio de enlaces externos; viven fuera.
3. **Librerías cliente oficiales fuera del repo** (Python y JavaScript, repos
   propios): el núcleo no carga con SDKs; cada lenguaje, su casa y versión.

La carpeta `integration/` de la raíz no es ecosistema: son pruebas de
integración del propio sistema (frente Auditor); la nombro y sigo.

## 2. Cómo está organizada la documentación

- **Entrada en embudo:** README (19 KB, todo en uno) → sitio de docs
  (`index.mdx` + manifiesto `docs.json`) → páginas por audiencia:
  arranque/plataformas, capacidades, referencia, integraciones, ayuda.
  Nadie necesita el repo para usar el producto ni el sitio para contribuir
  (CONTRIBUTING + `development.md`).
- **Una página por pregunta:** capacidad, integración, plataforma o problema
  con archivo propio y nombre predecible; la navegación la declara un
  manifiesto, no el orden alfabético.
- **Prosa + especificación juntas:** páginas temáticas, referencia larga en
  Markdown y `openapi.yaml` máquina-legible en la misma carpeta: tres
  lectores servidos sin salir de `docs/`.
- **Mantenimiento:** docs en el mismo repo y commit que el código; un cambio
  de comportamiento y su página viajan en el mismo PR. La herramienta
  `extract-examples` sugiere ejemplos comprobados con programa.
- **Gobierno ligero:** plantillas que separan bug/feature/modelo y desvían lo
  que no es issue; instrucciones para agentes mínimas que apuntan a la guía.

## 3. Ejemplos e integraciones: tipos y curaduría

- **Tipos de ejemplo:** incrustados en README/quickstart para el primer éxito;
  programas mínimos de un archivo por operación; páginas de capacidad con
  ejemplos por característica; página por integración con capturas.
- **Dónde viven:** lo oficial y verificable, dentro; lo comunitario, fuera y
  solo enlazado por categorías; los SDKs, en repos propios.
- **Curaduría:** lo que entra a `docs/integrations/` pasa revisión y queda
  con formato uniforme; lo comunitario del README es lista categorizada sin
  garantía equivalente. La frontera soportado/listado se ve por dónde vive
  cada cosa, no por una nota al pie.

## 4. Lecciones para nuestra estructura/documentación (arnés Fractal)

Adoptar:

1. **README como embudo, no enciclopedia.** Una puerta que en una pantalla
   lleva a arrancar, referencia, ejemplos, integraciones y ayuda.
2. **Docs por capacidad observable.** Una página por capacidad del arnés
   (loop, herramientas, memoria, permisos, evaluación); capacidad nueva,
   página nueva en el mismo cambio.
3. **Manifiesto de navegación declarado.** Índice máquina-legible con orden y
   audiencia de cada página; sirve a humanos y a agentes que leen el repo.
4. **Ejemplos mínimos verificados con herramienta.** Un ejemplo, una carpeta,
   un archivo, una idea; y herramienta propia que extraiga/ejecute los
   ejemplos de la documentación para que no se pudran en silencio.
5. **Frontera visible soportado/comunitario.** Lo nuestro, dentro y revisado;
   lo externo, enlazado y categorizado sin fingir soporte (modelos e
   integraciones probados por nosotros vs. lista de terceros).

Adaptar:

6. **Prosa + especificación juntas, a nuestra escala.** Junto a cada guía, el
   contrato máquina-legible (esquema de herramienta, formato de log,
   manifiesto de modelo con hash). Markdown plano con manifiesto basta; no
   necesitamos sitio MDX ni build.
7. **FAQ/troubleshooting de primera clase.** Su FAQ es la página mayor: el
   dolor real manda. Equivalente nuestro: registro de fallos conocidos del
   arnés alimentado por logs reales (modelo que no llama herramientas, formato
   roto, túnel caído), no por imaginación.
8. **Instrucciones para agentes cortas que apuntan.** AGENTS.md mínimo que
   remite a la guía viva en vez de duplicar reglas que luego divergen.

Evitar:

9. **Índices que se quedan atrás.** Su `docs/README.md` no refleja
   capacidades, integraciones, nube ni equipos que sí existen: índice manual
   sin verificación = mapa falso. El nuestro se genera o se verifica.
10. **Activos pesados sin presupuesto.** 51 imágenes, varias de megabytes,
    dentro del repo: cada clon paga las capturas. Capturas solo si aportan,
    con tamaño vigilado.
11. **Dos generaciones sin caducidad.** `.mdx` del sitio junto a referencias
    `.md` largas sin que se vea cuál manda. En casa: una fuente por tema, y
    si hay dos, una declara que sustituye a la otra.

## 5. Huecos y debilidades (evidencia del árbol)

- **Índice `docs/README.md` incompleto:** 815 B y tres bloques frente a 35
  entradas reales de `docs/`; faltan secciones enteras que existen.
- **Ejemplos dispersos:** sin `examples/` en raíz; `api/examples/` (5
  programas), `docs/examples.md` (467 B) e incrustados. Buscar por nombre de
  carpeta no los encuentra de un vistazo.
- **Peso de imágenes:** capturas de hasta 3.7 MB en el repo; coste en cada
  clon y envejecimiento rápido de capturas de UI de terceros.
- **FAQ desproporcionada:** 20,799 B frente a quickstart de 7,674 B; compensa
  huecos de la docs principal y a la vez los esconde.
- **Gobierno de comunidad mínimo:** feature/model request de 84–110 B frente
  a bug de 1,622 B; pedir bien está menos guiado que reportar mal, y los
  criterios de curaduría de la lista comunitaria no se ven en mi frente.

## Cierre

Lo valioso no es ninguna página suya, es el sistema: puerta única, docs por
capacidad con manifiesto, ejemplos mínimos verificados con herramienta,
frontera clara entre soportado y comunitario, y ayuda alimentada por el dolor
real. Todo construible desde cero, a nuestra escala, sin copiar ni una línea.
