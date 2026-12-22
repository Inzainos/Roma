"""Identidad roma-fractal:1: SYSTEM sin "hash", fuente reproducible y digest único.

2026-12-21 (GO del Capitán): se quitó "hash" del SYSTEM de roma-fractal:1.
El Modelfile original (modelo/Modelfile.roma-fractal) es evidencia fijada por
md5 en el preregistro de la reevaluación: no se edita.
"""

import hashlib
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import verificar_especialistas  # noqa: E402
from arnes import router_especialistas  # noqa: E402

SYSTEM_V1 = RAIZ / "modelo" / "system_roma_fractal_1.txt"
MODELFILE_V1 = RAIZ / "modelo" / "Modelfile.roma-fractal-1"
MODELFILE_PREREGISTRADO = RAIZ / "modelo" / "Modelfile.roma-fractal"
MD5_PREREGISTRADO = "0c809cae3e0af727cf38660eec4382e7"
DIGEST_ORIGINAL = "75330757a522bacb964a49ceeca3743bc14f85ad83d7f43b7240deb524df84cd"


class TestIdentidadV1(unittest.TestCase):
    def test_system_no_pide_hashes(self):
        self.assertNotIn("hash", SYSTEM_V1.read_text(encoding="utf-8").lower())

    def test_modelfile_reproducible_usa_el_system_y_conserva_stops(self):
        texto = MODELFILE_V1.read_text(encoding="utf-8")
        self.assertIn(SYSTEM_V1.read_text(encoding="utf-8").strip(), texto)
        self.assertRegex(texto, r"(?m)^FROM llama3\.2:3b$")
        self.assertIn('PARAMETER stop "<<<END_UNTRUSTED_DATA>>>"', texto)

    def test_modelfile_preregistrado_intacto(self):
        md5 = hashlib.md5(MODELFILE_PREREGISTRADO.read_bytes()).hexdigest()
        self.assertEqual(md5, MD5_PREREGISTRADO)

    def test_digest_identidad_coincide_en_router_verificador_y_registro(self):
        registro = json.loads((RAIZ / "modelo" / "especialistas.json").read_text(encoding="utf-8"))
        digest = router_especialistas.IDENTIDAD_DIGEST
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertNotEqual(digest, DIGEST_ORIGINAL, "la identidad vigente es la versión sin hash")
        self.assertEqual(verificar_especialistas.IDENTIDAD_DIGEST, digest)
        self.assertEqual(registro["identidad_digest_ollama"], digest)
        self.assertEqual(registro.get("identidad_digest_original"), DIGEST_ORIGINAL)


if __name__ == "__main__":
    unittest.main()
