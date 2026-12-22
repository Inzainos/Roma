"""Task 1 del plan de entrenamiento: train_lora.py corregido.

Sin torch/transformers: las dependencias pesadas se importan dentro de main.
Tokenizer falso a nivel carácter para probar máscara, prefijo y relleno.
"""

import ast
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "modelo"))

import train_lora as tl  # noqa: E402

EOS = 2


class TokenizerFalso:
    """Plantilla: '<rol>contenido|' por mensaje; generación abre '<assistant>'."""

    eos_token_id = EOS
    pad_token_id = EOS  # como en el script real: pad = eos

    def __init__(self, romper_prefijo=False):
        self.romper_prefijo = romper_prefijo

    def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=False):
        texto = "".join(f"<{m['role']}>{m['content']}|" for m in msgs)
        if add_generation_prompt:
            texto += "<assistant>" + ("X" if self.romper_prefijo else "")
        return texto

    def __call__(self, texto, add_special_tokens=False):
        return {"input_ids": [ord(c) for c in texto.replace("|", chr(EOS))]}


MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "hola"},
        {"role": "assistant", "content": "ok"}]


class TestEtiquetas(unittest.TestCase):
    def test_enmascara_antes_de_la_respuesta(self):
        self.assertEqual(tl.etiquetas_solo_respuesta([5, 6, 7, 8], 2), [-100, -100, 7, 8])

    def test_bordes(self):
        self.assertEqual(tl.etiquetas_solo_respuesta([5, 6], 0), [5, 6])
        self.assertEqual(tl.etiquetas_solo_respuesta([5, 6], 9), [-100, -100])


class TestTokenizarEjemplo(unittest.TestCase):
    def test_solo_la_respuesta_y_su_eos_llevan_perdida(self):
        ej = tl.tokenizar_ejemplo(TokenizerFalso(), MSGS, max_seq=512)
        con_perdida = [t for t in ej["labels"] if t != -100]
        self.assertEqual(con_perdida, [ord("o"), ord("k"), EOS])
        self.assertEqual(len(ej["labels"]), len(ej["input_ids"]))

    def test_prefijo_que_no_coincide_falla_en_voz_alta(self):
        with self.assertRaises(ValueError):
            tl.tokenizar_ejemplo(TokenizerFalso(romper_prefijo=True), MSGS, max_seq=512)

    def test_ultimo_mensaje_debe_ser_del_asistente(self):
        with self.assertRaises(ValueError):
            tl.tokenizar_ejemplo(TokenizerFalso(), MSGS[:2], max_seq=512)


class TestRellenar(unittest.TestCase):
    def test_el_relleno_no_borra_el_eos_aunque_pad_sea_eos(self):
        lote = [{"input_ids": [1, EOS], "attention_mask": [1, 1], "labels": [-100, EOS]},
                {"input_ids": [1], "attention_mask": [1], "labels": [-100]}]
        r = tl.rellenar(lote, pad_id=EOS)
        self.assertEqual(r["labels"], [[-100, EOS], [-100, -100]])
        self.assertEqual(r["input_ids"], [[1, EOS], [1, EOS]])
        self.assertEqual(r["attention_mask"], [[1, 1], [1, 0]])


class TestArgs(unittest.TestCase):
    def test_defaults_del_plan(self):
        a = tl.parse_args([])
        self.assertEqual((a.lora_r, a.lora_alpha, a.lr, a.epochs, a.seeds), (32, 64, 1e-4, 2, [42]))

    def test_varias_semillas_y_salida_por_semilla(self):
        a = tl.parse_args(["--seeds", "13,42,1234", "--output", "/tmp/x"])
        self.assertEqual(a.seeds, [13, 42, 1234])
        self.assertEqual(tl.salida_por_semilla(a.output, 13), "/tmp/x/seed-13")


class TestEstructura(unittest.TestCase):
    def setUp(self):
        self.fuente = (RAIZ / "modelo" / "train_lora.py").read_text(encoding="utf-8")

    def test_no_redefine_load_dataset_de_datasets(self):
        nombres = {n.name for n in ast.parse(self.fuente).body if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("load_dataset", nombres)

    def test_usa_eval_strategy_y_no_el_colador_que_borra_eos(self):
        # Sobre el código (AST), no el texto: el docstring cita los nombres viejos.
        arbol = ast.parse(self.fuente)
        kwargs = {k.arg for n in ast.walk(arbol) if isinstance(n, ast.Call) for k in n.keywords}
        nombres = {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
        importados = {a.name for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom) for a in n.names}
        self.assertIn("eval_strategy", kwargs)
        self.assertNotIn("evaluation_strategy", kwargs)
        self.assertNotIn("DataCollatorForLanguageModeling", nombres | importados)


if __name__ == "__main__":
    unittest.main()
