# Roma Pieza 3 — mediador + sandbox: reporte de cierre (2026-12-16)

**Orden:** Capitán "Continúen" 14:17 CST vía Coordinador, sobre la
especificación de Ciberseguridad `747dde92…`. Archivos propios desde
cero, stdlib solamente. Honeycomb e Inzain en sus pasos.

## Qué se construyó

- `arnes/politica.py` (76 l. / md5 `dd4106aa…`): niveles L0–L5 por
  agente/tarea con vencimiento y presupuesto de llamadas; validación de
  URL: solo https, dominio concedido, loopback y rangos privados
  denegados por defecto (anti-SSRF a Ollama/panal/Sentinel).
- `arnes/mediador.py` (132 l. / md5 `634bb80e…`): cadena esquema
  estricto → política → ejecución → redacción (canario y formas de
  credencial) → registro. Denegación completa con motivo, sin secretos
  ni URLs con query. Salida marcada `[dato no confiable de
  herramienta]` y acotada. L5 siempre exige GO del Capitán.
- `arnes/sandbox.py` (103 l. / md5 `1d1fe683…`): argv lista blanca sin
  shell, metacaracteres denegados, entorno mínimo vacío, cwd en jaula,
  timeout con kill del grupo de procesos, salida acotada con aviso.
  Bubblewrap con sonda de disponibilidad (en esta caja existe pero no
  puede montar proc: detectado y respaldo endurecido automático; en la
  Kali se verifica al correr).
- Herramientas por nivel en `arnes/herramientas.py` (188 l.):
  `leer_archivo` L1, `escribir_archivo` L2, `ejecutar` L3, `navegar`
  L4 (UA honesto de agente), `proponer_memoria` con rechazo
  pre-sellado si parece credencial, `leer_honeycomb` deniega sin
  revelar existencia mientras no haya capacidad concedida.
- Correcciones Pieza 1 anotadas por Ciberseguridad: `base_url` del
  adaptador validada (http solo loopback, https remoto) y respuesta
  del modelo con límite de 4 MiB, descartada si se pasa.

## Evidencia

- Tests **33/33 verdes** (`logs/tests-pieza3-2026-12-16.log`): las 10
  pruebas de denegación de la especificación con escapes = 0
  (desconocida/malformados, `../` y symlink, SSRF loopback/privado,
  dominio no concedido y `file://`, comando fuera de lista e inyección
  de shell, salida gigante truncada y timeout con kill, canario
  redactado, memoria-credencial rechazada, Honeycomb sin capacidad,
  presupuesto corta el loop) + nivel insuficiente + base_url +
  regresión completa de la Pieza 1 (20/20).
- Hallazgo honesto: bubblewrap no funciona en esta caja (no puede
  montar proc); la sonda lo detecta y cae al respaldo. Verificar en la
  Kali al sincronizar Roma.

## Pendiente en cadena

- Revisión de Ciberseguridad medio día tras esta entrega.
- Frontera Sello Fractal: verificador en el mediador entra con el
  piloto de logs/evaluación, en secuencia.
- Siguiente paso de armado: estado y memoria en Honeycomb (Piezas
  6–7), cuando el Capitán marque el paso.
