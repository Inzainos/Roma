"""Piezas 6–7 — estado/memoria Roma en Honeycomb (round-trip con hash)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from arnes.honeycomb import ErrorHoneycomb, HoneycombRoma

PANAL = Path.home() / "workspace" / "deamonx" / "cifrado_bloque.py"
sin_panal = pytest.mark.skipif(
    not PANAL.exists(),
    reason="panal Honeycomb no está en esta máquina; correr en la Kali",
)


@sin_panal
def test_round_trip_y_hash():
    panal = HoneycombRoma()
    evidencia = panal.guardar(
        "test:round-trip", {"valor": 42, "texto": "roma"}, tipo="estado"
    )
    assert len(evidencia["sha256"]) == 64
    # Proceso/objeto nuevo: recuperar desde disco, como tras reinicio.
    panal2 = HoneycombRoma()
    assert panal2.leer("test:round-trip") == {"valor": 42, "texto": "roma"}


@sin_panal
def test_clave_ausente_error_cerrado():
    panal = HoneycombRoma()
    with pytest.raises(ErrorHoneycomb):
        panal.leer("test:no-existe-xyz")


def test_sin_honeycomb_se_niega(tmp_path):
    with pytest.raises(ErrorHoneycomb):
        HoneycombRoma(dir_panal=tmp_path)
