# AGENTS.md — Roma (Arnés Fractal)

- Principio del Capitán: archivos propios desde cero, solo los modelos base
  son de fuera. Base de datos: Honeycomb Grid, no SQLite genérica como
  fuente principal. Motor propio; Ollama solo runtime de modelos locales;
  no OpenCode como motor de agente.
- Estructura: 12 piezas en `~/workspace/your_files/arnes-fractal-piezas.md`.
  Chat que lleva la Pieza 1 (loop): Programación. El Capitán puede dar
  órdenes directas en ese chat además de despachos vía Coordinador.
- Regla 0: nunca asumir, siempre verificar. Cada pieza cierra con
  evidencia: archivos, líneas, md5, tests corridos, log.
- El modelo propone, el mediador dispone. Rechazo total ante formato
  inválido; nada se ejecuta a medias.
- Secretos nunca en prompt, memoria, logs ni dashboard.
- Documentación permanente: README + AGENTS.md + CHANGELOG al día, scripts
  con logs de salida en `logs/`.
- Nada a GitHub, main ni publicación sin decisión del Capitán.
- Quantum queda con su bot, no tocar.

- Repositorio: Roma, en la Kali (`/home/deamon/Roma`), git local nuevo
  creado 2026-12-16 por orden directa del Capitán. Nada a GitHub sin
  decisión del Capitán. Secretos fuera del repo.
