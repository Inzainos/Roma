#!/usr/bin/env python3
"""Demo interactivo del Model Router."""

import sys
sys.path.insert(0, '.')

from arnes.model_router import crear_router, TipoTarea


def main():
    router = crear_router()
    
    print('═══════════════════════════════════════════')
    print('  ROMA MODEL ROUTER — DEMO INTERACTIVO')
    print('═══════════════════════════════════════════')
    print()
    print('Comandos:')
    print('  :q / :quit          - Salir')
    print('  :bench              - Benchmark todos los modelos')
    print('  :stats              - Estadísticas de uso')
    print('  :model <nombre>     - Forzar modelo específico')
    print('  :speed              - Toggle preferir velocidad')
    print('  :tools on/off       - Toggle requerir tools')
    print('  :tarea <tipo>       - Forzar tipo de tarea')
    print('  (cualquier otra cosa = prompt para el router)')
    print()
    
    modelo_forzado = None
    velocidad_critica = False
    requiere_tools = False
    tarea_forzada = None
    
    while True:
        try:
            prompt = input('\n🤖 > ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\n¡Hasta luego, Capitán!')
            break
            
        if not prompt:
            continue
            
        # Comandos internos
        if prompt in (':q', ':quit'):
            print('¡Hasta luego, Capitán!')
            break
        elif prompt == ':bench':
            print('\n⏱️  Corriendo benchmark...')
            resultados = router.benchmark_rapido()
            for modelo, r in resultados.items():
                if r['ok']:
                    print(f'  {modelo:25s} | {r["tiempo_s"]:5.1f}s | tokens={r["tokens"]:3d} | {r["respuesta"][:60]}')
                else:
                    print(f'  {modelo:25s} | ERROR: {r["error"][:60]}')
            continue
        elif prompt == ':stats':
            stats = router.stats()
            print('\n📊 Estadísticas:')
            for modelo, s in stats.items():
                print(f'  {modelo:25s} | usos={s["usos"]:3d} | éxito={s["tasa_exito"]:.1%} | avg={s["tiempo_promedio"]:.1f}s')
            continue
        elif prompt.startswith(':model '):
            modelo_forzado = prompt.split(' ', 1)[1]
            print(f'Modelo forzado: {modelo_forzado}' if modelo_forzado else 'Modelo forzado: OFF (auto)')
            continue
        elif prompt == ':speed':
            velocidad_critica = not velocidad_critica
            print(f'Velocidad crítica: {"ON" if velocidad_critica else "OFF"}')
            continue
        elif prompt == ':tools on':
            requiere_tools = True
            print('Tools requeridas: ON')
            continue
        elif prompt == ':tools off':
            requiere_tools = False
            print('Tools requeridas: OFF')
            continue
        elif prompt.startswith(':tarea '):
            tarea_str = prompt.split(' ', 1)[1]
            try:
                tarea_forzada = TipoTarea(tarea_str)
                print(f'Tarea forzada: {tarea_forzada.value}')
            except ValueError:
                print(f'Tareas válidas: {[t.value for t in TipoTarea]}')
            continue
        
        # Ejecutar con router
        print(f'\n🔄 Seleccionando modelo...')
        t0 = time.perf_counter()
        try:
            resultado, modelo_usado = router.ejecutar(
                prompt,
                requiere_tools=requiere_tools,
                velocidad_critica=velocidad_critica,
                tarea_override=tarea_forzada,
            )
            elapsed = time.perf_counter() - t0
            
            if hasattr(resultado, 'cierre'):
                # Resultado de Loop
                print(f'✅ [{modelo_usado}] {elapsed:.1f}s | cierre={resultado.cierre.value} | turnos={resultado.turnos}')
                print(f'   {resultado.respuesta_final}')
            else:
                # Resultado directo adaptador
                print(f'✅ [{modelo_usado}] {elapsed:.1f}s | tokens={resultado.tokens_entrada+resultado.tokens_salida}')
                print(f'   {resultado.texto[:200]}')
        except Exception as e:
            print(f'❌ Error: {type(e).__name__}: {e}')
        
        # Reset forzar después de uso único
        if modelo_forzado:
            print(f'(Modelo forzado usado, volviendo a auto)')
            modelo_forzado = None
        if tarea_forzada:
            tarea_forzada = None


if __name__ == '__main__':
    import time
    main()