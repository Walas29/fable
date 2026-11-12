#!/usr/bin/env python3
"""
Helper para delegar tareas a sub-agentes especializados.
Uso: python3 delegar_subagent.py <empresa|trading|asistente> "tarea"
"""
import sys
import json
import subprocess
from pathlib import Path

SUBAGENTS = {
    "empresa": {
        "model": "nvidia/nemotron-3-ultra:free",
        "skills": [
            "business/administracion-gerencia",
            "business/iaprosystem-saas",
            "business/iglesia-gestion",
            "business/marketing-completo",
            "business/plan-crecimiento-julio-2026",
            "agente-dominios-correos",
            "agente-pagos",
            "clientes-iaprosystem-db",
            "contexto-persistente-iaprosystem",
            "dashboard-iaprosystem",
            "disenow",
            "matias-meta-ads"
        ],
        "workspace": "~/.hermes/subagents/empresa",
        "context": "IAProSystem SaaS + ICDC Barzal. Hosting Plesk/Node.js, dominios, correos, facturacion DIAN, Meta Ads (Matias), dashboard.iaprosystems.com, pagos Wompi/Nequi/PSE."
    },
    "trading": {
        "model": "google/gemini-3.8-flash",
        "skills": ["spike", "evaluating-llms-harness"],
        "workspace": "~/.hermes/subagents/trading",
        "data_path": "/home/walas/hermes-trabajo/proyectos/trading",
        "context": "Bots Worbit (bot2, bot3, bot4, bot5, rebote). Datos velas 1m BTC/ETH/ADA/SOL/XRP. Analisis: buscar_ventaja, analisis_historial, medir_bot4_log. Backtesting, optimizacion, institutional concepts."
    },
    "asistente": {
        "model": "thinkingmachines/inkling:free",
        "skills": ["superhermes", "config-validator", "autodiagnostico-ciclico", "hermes-agent"],
        "workspace": "~/.hermes/subagents/asistente",
        "context": "Interfaz principal con Walter. Coordinacion, memoria, reglas, TTS. Ejecuta tareas transversales y delega."
    }
}

def delegar(subagent_name: str, tarea: str):
    if subagent_name not in SUBAGENTS:
        print(f"Sub-agente desconocido: {subagent_name}. Opciones: {list(SUBAGENTS.keys())}")
        return 1

    config = SUBAGENTS[subagent_name]
    
    # Construir contexto completo
    contexto = f"""Sub-agente: {subagent_name.upper()}
Modelo: {config['model']}
Workspace: {config['workspace']}
Skills dedicados: {', '.join(config['skills'])}

CONTEXTO ESPECIFICO:
{config['context']}

TAREA ASIGNADA POR WALTER (via Asistente General):
{tarea}

REGLAS:
- Solo Walter da ordenes (esta viene del Asistente General)
- Registrar bitacora en superhermes con prefijo [{subagent_name.upper()}]
- No gastar dinero (solo modelos :free)
- Entregar resultado real, no plan
- Audio TTS es-CO-SalomeNeural en respuesta final"""

    # Guardar contexto en workspace
    ws_path = Path(config['workspace']).expanduser()
    ws_path.mkdir(parents=True, exist_ok=True)
    contexto_file = ws_path / f"contexto_{subagent_name}.md"
    contexto_file.write_text(contexto)
    
    print(f"=== DELEGACION A {subagent_name.upper()} ===")
    print(f"Modelo: {config['model']}")
    print(f"Workspace: {ws_path}")
    print(f"Skills: {len(config['skills'])} skills asignados")
    print(f"Contexto guardado en: {contexto_file}")
    print(f"\nTarea: {tarea}")
    print(f"\nContexto completo listo para spawn.")
    
    # Registrar en superhermes
    try:
        subprocess.run([
            "python3", "~/.hermes/skills/superhermes/superhermes.py",
            "bitacora", "--texto", f"[{subagent_name.upper()}] Delegada tarea: {tarea[:100]}"
        ], shell=True, check=False)
    except:
        pass
    
    return 0

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python3 delegar_subagent.py <empresa|trading|asistente> \"tarea\"")
        sys.exit(1)
    
    subagent = sys.argv[1].lower()
    tarea = " ".join(sys.argv[2:])
    sys.exit(delegar(subagent, tarea))