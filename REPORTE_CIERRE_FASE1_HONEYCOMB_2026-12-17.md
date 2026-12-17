# Roma fase 1 — cierre con Honeycomb (2026-12-17)

**GO:** Capitán 17:13 CST vía Coordinador. Criterio de cierre registrado
2026-12-16: namespace de Roma en el panal + round-trip verificado +
primera tarea cerrada con evidencia leída desde Honeycomb.

## Hecho, con evidencia

- **Namespace Roma en el panal:** `~/workspace/deamonx/data/roma/` con
  manifiesto propio (0600) y paquetes DMX1 cifrados por bloque (0600).
  Sector `roma` en el cifrador del panal; semillas en el almacén del
  panal; la llave maestra nunca entra a Roma.
- **Cliente Piezas 6–7:** `arnes/honeycomb.py` (119 l. / md5
  `075d2dd0…`). Guardar estado/memoria devuelve evidencia
  {clave, id, sha256, bytes}; leer verifica sha256 contra manifiesto y
  contra el paquete, rechazo total si no coincide. Sin Honeycomb
  alcanzable, Roma se niega a guardar estado: nada de SQLite genérico
  ni texto plano.
- **Round-trip entre procesos** (`logs/fase1-escribir-2026-12-17.log`,
  `logs/fase1-leer-2026-12-17.log`): proceso 1 escribió estado
  `tarea:primera-fase1` (id `6a38766f…`, sha256 `f4dbfc9c…`) y memoria
  `memoria:roma-nace-en-honeycomb` (id `038366d2…`); proceso nuevo leyó
  ambos con hash verificado.
- **Primera tarea cerrada con evidencia en Honeycomb:** tarea mediada
  `leer_archivo(README.md)` ok, salida con sha256 `a695b909…`,
  denegaciones 0, estado guardado y releído desde el panal.
- **Tests 36/36** (`logs/tests-fase1-2026-12-17.log`): 33 previos +
  3 Honeycomb (round-trip, clave ausente error cerrado, sin Honeycomb
  se niega).

## Honestidad de alcance

- El panal vive hoy en esta caja (`~/workspace/deamonx`); en la Kali
  aún no hay Honeycomb instalado. El cliente apunta por
  `ROMA_HONEYCOMB_DIR`; instalar el panal en la Kali junto a Ollama es
  paso de secuencia (custodia/vault decisiones del Capitán siguen en
  la mesa: respaldo de llave, rotación, Shamir).
- La llave maestra sigue siendo la interina pre-vault (archivo 0600);
  no se tocó ni se reprodujo.
- Residuales Pieza 3 R1/R3 siguen en secuencia; L4 real bloqueado
  hasta R1.

## Fase 1: cerrada

Loop (Pieza 1) + mediador/sandbox (Pieza 3, PASA Ciberseguridad) +
estado/memoria en Honeycomb (Piezas 6–7) con round-trip y primera
tarea evidenciada. Siguiente en cadena cuando el Capitán marque:
agentes y cola (Pieza 8) / banco de evaluación (Pieza 10).
