# Arnés Fractal

Motor propio para modelos locales. Archivos propios desde cero; solo los
modelos base son de fuera. Base de datos: Honeycomb Grid. Ollama solo como
runtime de modelos locales, no OpenCode como motor de agente.

Estructura de 12 piezas en `~/workspace/your_files/arnes-fractal-piezas.md`.
Orden de armado: 1 Loop + adaptador Ollama + 1 herramienta + log.
2 Mediador + sandbox. 3 Estado y memoria en Honeycomb. 4 Agentes y cola.
5 Banco de evaluación. 6 Dashboard.

## Estado

- **Pieza 1 — Loop: construida (2026-12-16).** `arnes/loop.py`: manda mensajes
  al modelo, pasa llamadas a herramienta al mediador, devuelve resultados y
  repite. Cierra por respuesta final, presupuesto agotado, watchdog
  (3 vueltas idénticas seguidas) o decisión del Capitán (callback o archivo
  de alto). Presupuestos: turnos, tokens, tiempo, llamadas. Cada vuelta en
  log JSONL con hora, tokens y md5 (`arnes/registro.py`).
- **Pieza 2 mínima — Adaptador Ollama:** `arnes/adaptador_ollama.py`, API
  nativa `/api/chat`, solo stdlib.
- **Primera herramienta:** `leer_archivo` con jaula de ruta y límite de
  salida (`arnes/herramientas.py`).
- **Mediador mínimo:** costura de la Pieza 3 (`arnes/mediador_minimo.py`);
  valida esquema, rechazo total ante formato inválido. El policy engine
  completo L0–L5 es la Pieza 3.

## Pruebas

```bash
python3 -m unittest discover -s tests -v   # 20 tests, adaptador falso
python3 humo_ollama.py qwen2.5-coder:7b    # humo en vivo contra Ollama
```

## Reglas de la casa

- Regla 0: nunca asumir, siempre verificar. Cierre con evidencia.
- Secretos nunca en prompt, memoria, logs ni dashboard.
- Un trabajo pesado a la vez en la Kali (CON CALMITA).
- Nada a GitHub ni publicación sin decisión del Capitán.

## Estado real 2026-12-17
- Fase 1 cerrada: loop, mediador/sandbox L0–L5, estado/memoria en
  Honeycomb Grid con namespace Roma, panal primario en la Kali,
  rutas /roma/* autenticadas en loopback, unidad deamonx-panal.
- Fase 2 cerrada: agentes/cola, watchdog/presupuestos, banco de
  evaluación predeclarado, R1/R3 cerrados, tests 42/42.
- roma-fractal:1 fusión sistema/parámetros adoptada como identidad;
  :2–:4 QLoRA calificados 10/20 y 7/20 contra base 15/20, no adoptados.
- Herramienta calcular determinista tras el mediador.
- Pendiente: Pieza 11 secretos, Pieza 12 dashboard, residuales en
  RESIDUALES.md.

## Tests
`pytest tests/ -q` — 42/42 con el panal presente. Sin panal en la
máquina, los 2 tests de Honeycomb se saltan declarados (skip), no
fallan: el panal primario vive en la Kali.
