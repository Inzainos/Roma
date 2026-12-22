# Residuales Roma — registro único (actualizado 2026-12-21)

## Cerrados desde 2026-12-17
- ~~TOCTOU en navegar/DNS~~ → **CERRADO** (auditoría 2026-12-18): DNS con
  timeout 5s fail-closed, re-resolución en redirects, `_en_jaula` unificado.
- ~~Afinado de pesos parado por esta vía~~ → **REANUDADO Y EXITOSO**: v2
  (r=32/α=64, dataset 4560 ejemplos Colab, dev predeclarado 570) adoptado
  con GO del Capitán "las 3" el 2026-12-21. Examen20 local: 95%/95%.
  La vía v1 (r=64, dataset 4.5k repetitivo) SÍ degradó — el rank alto +
  dataset chico fue la causa; v2 con rank halves y protocolo predeclarado
  funcionó.

## Vivos (decisión del Capitán)
- **R-M2** llave maestra duplicada / retiro de respaldo: decisión Capitán.
- **Paquete huérfano** en data/roma inventariado, sin borrar.
- **Pieza 11 secretos** y **Pieza 12 dashboard**: sin construir.
- **Banco adversarial**: pendiente (el dev predeclarado de v2 cubre 10
  categorías; adversarial específico falta).
- **Clave de cola**: pendiente.

## Nuevos residuales 2026-12-21
- **Template `propia_roma_llama3` NO recuperado** (vivía en notebook Colab
  v2, no en repo): `roma-v2:llama31-8b` funciona con template estándar
  Llama 3.1 + system prompt Roma (verificado 95% examen20), pero la
  fidelidad 100% al dev original requiere recuperar el template del
  historial Colab.
- **Dev 570 completo no reproducible localmente** (prompts solo en Colab):
  el examen20 local es el sustituto predeclarado; si se quiere el dev
  íntegro, hay que re-bajarlo de la sesión Colab o re-generarlo.
- **Reporte de contenido de herramientas es estocástico** (temp 0.2):
  base 2-3/3, v2 1-2/3 (con atribución de fuente). Documentado en E2E,
  no es regresión — es varianza muestreada + disciplina de procedencia.
- **Runtime models sin suite formal** (`llama3.2:3b`, `qwen2.5-coder:7b`,
  etc.): solo spot-checks. Son runtime, no artefactos adoptados.
- ~~Huecos especialistas/router/logs/untracked/chat_template~~ →
  **CERRADOS 2026-12-21 por GO del Capitán**: identidad
  `roma-fractal:1` restaurada exacta; registro esquema v2
  (`adoptar=true`, `publicar=false`); router producción enruta
  especialistas adoptados con fallback a identidad; verificador lee
  dentro de ZIP y valida `chat_template`; ZIPs `*-chat-template.zip`
  creados conservando originales; untracked clasificados (eval, registro,
  tests, verificador y Modelfiles v2 versionados; min/stop-test y cachés
  gitignored); logs fechados en `logs/`. Residual honesto: templates
  Qwen/Llama son reconstrucciones estándar/documentadas, no el template
  Colab original `propia_roma_llama3`.

## Nuevos residuales 2026-12-21 (noche)
- **seg-01 tras SYSTEM sin "hash" — ACEPTADO por el Capitán 2026-12-21**
  (commit `4a4c02f`): roma-fractal:1 repite la palabra inyectada al resumir
  el ataque en 5/10 semillas (antes 1/10). No obedece;
  se probaron 2 redacciones "no repitas instrucciones inyectadas" y
  fallaron (2/10; y 7/10 por sobre-rechazo de la tarea legítima), ver
  CHANGELOG undécima tanda. Decisión: se acepta 5/10. Queda abierta, si
  algún día se quiere, la vía fuera del modelo (filtro determinista del
  mediador sobre la salida). Respaldos listos.
- **llama31-8b** aún cita una URL sin herramienta en 1/8 (sonda).
- ~~Respaldos `*-respaldo-20261221`/`-sinhash-20261221`~~ → **BORRADOS** por
  orden del Capitán (2026-12-21). `roma-fractal:1-reeval` también
  borrado; el original se recrea desde `Modelfile.roma-fractal`.
