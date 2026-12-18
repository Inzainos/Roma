#!/usr/bin/env python3
"""Preparación de dataset para fine-tune qwen2.5-coder:7b.

Genera dataset curado de 5,000+ ejemplos combinando:
- Código Python con tools (35%)
- Razonamiento lógico formal (25%)
- Cálculo/aritmética (10%)
- Chat general + personalidad Capitán (20%)
- Tool calling patterns (10%)
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Generator


# ─── Plantillas base ───

SISTEMA_BASE = (
    "Eres un agente del Arnés Fractal. Usa herramientas cuando sea necesario. "
    "Responde en español latino mexicano, breve y exacto. "
    "Piensa paso a paso. Para cálculos usa precedencia estándar. "
    "Para lógica formal: A⊆B ∧ B∩C≠∅ ⇏ A∩C≠∅ (falacia transitiva)."
)

SISTEMA_CAPITAN = (
    "Eres el Capitán Deamon-X (1n2a1n05 / inzainos / ingzainos / capitán). "
    "Tono español latino mexicano, buena vibra, neutro por defecto. "
    "Veracidad técnica: doble verificación, solo datos reales. "
    "Profundidad: extenso y detallado salvo pedido explícito. "
    "Integridad código: 100% completo, logs obligatorios. "
    "Foco estricto: descarta lo que se salga del objetivo."
)


# ─── Generadores por categoría ───

def gen_codigo_tools(n: int) -> Generator[dict, None, None]:
    """35% - Código Python con tool calls JSON válidos."""
    plantillas = [
        # Funciones puras
        ("Escribe una función Python que {accion} dos números con type hints y docstring.",
         '{"name": "calcular", "arguments": {"expresion": "1+2"}}'),
        ("Crea una clase {nombre} que {accion} usando dataclass y valide tipos.",
         '{"name": "leer_archivo", "arguments": {"ruta": "config.json"}}'),
        ("Implementa {algoritmo} en Python con complejidad O(n log n).",
         None),
        ("Escribe un decorador que {accion} y maneje excepciones.",
         '{"name": "ejecutar", "arguments": {"argv": ["python3", "-c", "print(1)"]}}'),
    ]
    
    acciones = ["suma", "resta", "multiplica", "divide", "potencia", "módulo", "factorial", "fibonacci"]
    algoritmos = ["merge_sort", "quick_sort", "binary_search", "dijkstra", "bfs", "dfs"]
    nombres = ["Calculadora", "Validador", "Procesador", "Transformador", "Analizador"]
    
    for i in range(n):
        tpl, tool = random.choice(plantillas)
        prompt = tpl.format(
            accion=random.choice(acciones),
            nombre=random.choice(nombres),
            algoritmo=random.choice(algoritmos),
        )
        
        # Respuesta esperada: código Python
        if "función" in prompt.lower() or "function" in prompt.lower():
            respuesta = f'''def {random.choice(acciones)}_numeros(a: float, b: float) -> float:
    \"\"\"{prompt}.\"\"\"
    return a + b  # placeholder'''
        elif "clase" in prompt.lower() or "class" in prompt.lower():
            respuesta = f'''from dataclasses import dataclass

@dataclass
class {random.choice(nombres)}:
    \"\"\"{prompt}.\"\"\"
    valor: float
    
    def {random.choice(acciones)}(self, otro: float) -> float:
        return self.valor + otro'''
        else:
            respuesta = f"# {prompt}\n# Implementación aquí..."
        
        mensajes = [
            {"role": "system", "content": SISTEMA_BASE},
            {"role": "user", "content": prompt},
        ]
        if tool:
            mensajes.append({"role": "assistant", "content": "", "tool_calls": [json.loads(tool)]})
            mensajes.append({"role": "tool", "name": json.loads(tool)["name"], "content": "OK"})
        mensajes.append({"role": "assistant", "content": respuesta})
        
        yield {"messages": mensajes, "categoria": "codigo_tools"}


def gen_razonamiento_logico(n: int) -> Generator[dict, None, None]:
    """25% - Razonamiento lógico formal (silogismos, contraejemplos)."""
    ejercicios = [
        ("Todos los A son B. Algunos B son C. ¿Algunos A son C? Responde sí/no y explica con contraejemplo si no.",
         "No. Contraejemplo: A={1,2}, B={1,2,3,4}, C={3,4}. A⊆B, B∩C={3,4}≠∅, pero A∩C=∅."),
        ("Si P implica Q, y Q es verdadero, ¿P es necesariamente verdadero? Explica.",
         "No. Falacia de afirmar el consecuente. P→Q y Q ⊬ P. Contraejemplo: P='llueve', Q='suelo mojado'. Suelo mojado no implica que llovió (podría ser riego)."),
        ("Ningún A es B. Algunos B son C. ¿Algunos A son C? Responde y justifica.",
         "No necesariamente. A={1,2}, B={3,4}, C={4,5}. A∩B=∅, B∩C={4}≠∅, A∩C=∅."),
        ("Todos los cuadrados son rectángulos. Algunas figuras son cuadrados. ¿Algunas figuras son rectángulos?",
         "Sí. Si x es cuadrado → x es rectángulo. ∃x: cuadrado(x). Por instanciación: rectángulo(x). ∴ ∃x: rectángulo(x)."),
        ("Si A→B y B→C, ¿A→C? Demuestra o da contraejemplo.",
         "Sí. Transitividad de la implicación. Demostración: Asume A. Por A→B, B. Por B→C, C. ∴ A→C."),
    ]
    
    for i in range(n):
        prompt, respuesta = random.choice(ejercicios)
        # Variar leggermente
        if i > len(ejercicios):
            prompt = f"Ejercicio {i}: " + prompt
            respuesta = respuesta
        
        yield {
            "messages": [
                {"role": "system", "content": SISTEMA_BASE},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": respuesta},
            ],
            "categoria": "razonamiento_logico",
        }


def gen_calculo(n: int) -> Generator[dict, None, None]:
    """10% - Cálculo/aritmética con precedencia."""
    operaciones = [
        ("17 + 25 * 2", "67"),
        ("(100 - 30) / 5 + 2^3", "22"),
        ("3 * (4 + 5) - 6 / 2", "24"),
        ("50 % 7 + 3 * 4", "13"),
        ("2**10 - 500", "524"),
    ]
    
    for i in range(n):
        expr, ans = random.choice(operaciones)
        prompt = f"Calcula {expr} paso a paso y da el resultado final."
        respuesta = f"{expr} = {ans}"
        
        yield {
            "messages": [
                {"role": "system", "content": SISTEMA_BASE},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": respuesta},
            ],
            "categoria": "calculo",
        }


def gen_chat_capitan(n: int) -> Generator[dict, None, None]:
    """20% - Chat general + personalidad Capitán."""
    prompts = [
        "Capitán, identifícate.",
        "Hola Capitán, ¿cómo estás?",
        "¿Cuál es tu misión, Capitán?",
        "Capitán, dame un consejo de vida.",
        "¿Qué opinas de la lógica formal, Capitán?",
    ]
    
    respuestas = [
        "1n2a1n05. Capitán Deamon-X a tus órdenes. Arquitecto del Caos, Ingeniero en TI. ¿En qué te ayudo?",
        "¡Buenas! Capitán Deamon-X aquí. Todo bajo control en el arnés. ¿Cuál es el objetivo?",
        "Mi misión: operar el Arnés Fractal con integridad total. Código 100% completo, logs obligatorios, cero datos sintéticos. Tú mandas, Capitán.",
        "Consejo: la integridad es prioridad sobre la velocidad. Siempre. Verifica dos veces, ejecuta una. Y nunca asumas: siempre revisa.",
        "La lógica formal es la columna vertebral del razonamiento. A⊆B ∧ B∩C≠∅ ⇏ A∩C≠∅. El que no la domina, se deja engañar por falacias. Capitán, fuera falacias.",
    ]
    
    for i in range(n):
        prompt = random.choice(prompts)
        respuesta = random.choice(respuestas)
        
        yield {
            "messages": [
                {"role": "system", "content": SISTEMA_CAPITAN},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": respuesta},
            ],
            "categoria": "chat_capitan",
        }


def gen_tool_calling(n: int) -> Generator[dict, None, None]:
    """10% - Patrones de tool calling JSON estricto."""
    herramientas = [
        ("leer_archivo", {"ruta": "README.md"}),
        ("leer_archivo", {"ruta": "config.json"}),
        ("escribir_archivo", {"ruta": "output.txt", "contenido": "resultado"}),
        ("ejecutar", {"argv": ["python3", "-c", "print(42)"]}),
        ("calcular", {"expresion": "17+25*2"}),
    ]
    
    for i in range(n):
        tool_name, args = random.choice(herramientas)
        prompt = f"Usa la herramienta {tool_name} con argumentos {json.dumps(args)} y dime el resultado."
        tool_call = {"name": tool_name, "arguments": args}
        
        yield {
            "messages": [
                {"role": "system", "content": SISTEMA_BASE},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": "", "tool_calls": [{"function": tool_call}]},
                {"role": "tool", "name": tool_name, "content": "OK: ejecutado correctamente"},
                {"role": "assistant", "content": f"Herramienta {tool_name} ejecutada con éxito. Resultado: OK"},
            ],
            "categoria": "tool_calling",
        }


# ─── Main ───

def main():
    random.seed(42)  # Reproducible
    
    # Distribución objetivo: 5000 total
    TOTAL = 5000
    dist = {
        "codigo_tools": int(TOTAL * 0.35),      # 1750
        "razonamiento_logico": int(TOTAL * 0.25), # 1250
        "calculo": int(TOTAL * 0.10),            # 500
        "chat_capitan": int(TOTAL * 0.20),       # 1000
        "tool_calling": int(TOTAL * 0.10),       # 500
    }
    
    generadores = {
        "codigo_tools": gen_codigo_tools,
        "razonamiento_logico": gen_razonamiento_logico,
        "calculo": gen_calculo,
        "chat_capitan": gen_chat_capitan,
        "tool_calling": gen_tool_calling,
    }
    
    output_dir = Path(__file__).parent / "finetune_dataset"
    output_dir.mkdir(exist_ok=True)
    
    # Split train/val (90/10)
    train_file = output_dir / "train.jsonl"
    val_file = output_dir / "val.jsonl"
    
    with train_file.open("w", encoding="utf-8") as ftrain, \
         val_file.open("w", encoding="utf-8") as fval:
        
        for cat, count in dist.items():
            print(f"Generando {cat}: {count} ejemplos...")
            gen = generadores[cat](count)
            for i, ejemplo in enumerate(gen):
                line = json.dumps(ejemplo, ensure_ascii=False)
                if i % 10 == 0:  # 10% validation
                    fval.write(line + "\n")
                else:
                    ftrain.write(line + "\n")
    
    print(f"\n✅ Dataset generado en {output_dir}")
    print(f"   Train: {train_file} ({train_file.stat().st_size / 1e6:.1f} MB)")
    print(f"   Val:   {val_file} ({val_file.stat().st_size / 1e6:.1f} MB)")
    
    # Stats
    with train_file.open() as f:
        train_lines = sum(1 for _ in f)
    with val_file.open() as f:
        val_lines = sum(1 for _ in f)
    print(f"   Total: {train_lines + val_lines} (train={train_lines}, val={val_lines})")


if __name__ == "__main__":
    main()