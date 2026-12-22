"""merge_v2.sh paso 4: registrar en Ollama sin perder el SYSTEM Roma.

Se corre el script real con los GGUF ya "existentes" (pasos 1-3 se saltan)
y un `ollama` falso en PATH que registra el Modelfile y responde `show --system`.
"""

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "modelo" / "merge_v2.sh"
SYSTEM_V2 = RAIZ / "modelo" / "system_roma_v2.txt"

OLLAMA_FALSO = r'''#!/bin/bash
# create NOMBRE -f ARCHIVO: guarda el SYSTEM del Modelfile; show --system NOMBRE: lo devuelve.
estado="$FAKE_OLLAMA_DIR/system.txt"
if [[ "$1" == "create" ]]; then
    cp "$4" "$FAKE_OLLAMA_DIR/ultimo_modelfile"
    if [[ -n "$FAKE_OLLAMA_PIERDE_SYSTEM" ]]; then : > "$estado"; exit 0; fi
    python3 - "$4" "$estado" <<'PY'
import re, sys
t = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r'SYSTEM """(.*?)"""', t, re.S)
open(sys.argv[2], "w", encoding="utf-8").write(m.group(1) if m else "")
PY
    exit 0
fi
if [[ "$1" == "show" && "$2" == "--system" ]]; then cat "$estado"; exit 0; fi
exit 2
'''


class TestMergeV2Registro(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        falso = self.bin / "ollama"
        falso.write_text(OLLAMA_FALSO)
        falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
        self.trabajo = self.tmp / "modelo"
        self.trabajo.mkdir()
        for nombre in ("ad-adapter-f16.gguf", "ad-merged-f16.gguf", "ad-merged-q4_k_m.gguf"):
            (self.trabajo / nombre).write_bytes(b"gguf-falso")

    def correr(self, nombre_ollama, *extra, **env_extra):
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}",
               "MERGE_DIR": str(self.trabajo), "FAKE_OLLAMA_DIR": str(self.tmp), **env_extra}
        return subprocess.run(["bash", str(SCRIPT), "ad", "/no/importa.gguf", nombre_ollama, "Q4_K_M", *extra],
                              capture_output=True, text=True, env=env, timeout=60)

    def test_especialista_roma_lleva_system_del_archivo(self):
        r = self.correr("roma-v2:qwen7b")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        modelfile = (self.tmp / "ultimo_modelfile").read_text(encoding="utf-8")
        self.assertIn('SYSTEM """', modelfile)
        self.assertIn(SYSTEM_V2.read_text(encoding="utf-8").strip(), modelfile)

    def test_falla_si_falta_el_system_de_un_especialista_roma(self):
        r = self.correr("roma-v2:llama31-8b", str(self.tmp / "no-existe.txt"))
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.tmp / "ultimo_modelfile").exists(), "no debe registrar nada")

    def test_falla_si_ollama_no_conserva_el_system(self):
        r = self.correr("roma-v2:qwen7b", FAKE_OLLAMA_PIERDE_SYSTEM="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("SYSTEM", r.stdout + r.stderr)

    def test_gsm8k_sin_system_sigue_permitido(self):
        r = self.correr("roma-v2:gsm8k")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("SYSTEM", (self.tmp / "ultimo_modelfile").read_text(encoding="utf-8"))


class TestSystemV2SinHash(unittest.TestCase):
    def test_system_no_pide_hashes(self):
        self.assertNotIn("hash", SYSTEM_V2.read_text(encoding="utf-8").lower())

    def test_modelfiles_curados_usan_el_mismo_system(self):
        esperado = SYSTEM_V2.read_text(encoding="utf-8").strip()
        for nombre in ("Modelfile.roma_v2_qwen7b", "Modelfile.roma_v2_llama31",
                       "Modelfile.roma-v2_qwen7b", "Modelfile.roma-v2_llama31-8b"):
            with self.subTest(nombre=nombre):
                texto = (RAIZ / "modelo" / nombre).read_text(encoding="utf-8")
                self.assertIn(esperado, texto)


if __name__ == "__main__":
    unittest.main()
