#!/usr/bin/env python3
import yaml, sys, os
from pathlib import Path

CONFIG_PATH = Path.home() / ".hermes" / "config.yaml"
LOG_PATH = Path.home() / ".hermes" / "logs" / "config-validator.log"

def load_config():
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)

# Groq plan gratis: sus modelos no llevan sufijo ":free" pero no cuestan
FREE_PROVIDERS = {"custom:groq", "groq"}

# Gemini: solo modelos que la página de precios marca "Free of charge" en el plan gratis
# (verificado 30-oct-2026). Cualquier otro modelo de Gemini se rechaza.
GEMINI_PROVIDERS = {"gemini", "google", "google-gemini", "google-ai-studio"}
GEMINI_FREE_MODELS = {"gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite",
                      "gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"}

def check_endswith_free(value, path, provider=None):
    if provider in FREE_PROVIDERS and isinstance(value, str) and value:
        return True, ""
    if provider in GEMINI_PROVIDERS:
        if value in GEMINI_FREE_MODELS:
            return True, ""
        return False, f"{path}: '{value}' no está en la lista de modelos Gemini gratis"
    if not value or not isinstance(value, str):
        return False, f"{path}: valor inválido o vacío"
    if not value.endswith(":free"):
        return False, f"{path}: '{value}' NO termina en :free"
    return True, ""

def validate():
    cfg = load_config()
    errors = []

    # 1. model.default
    model_default = cfg.get("model", {}).get("default", "")
    ok, msg = check_endswith_free(model_default, "model.default")
    if not ok: errors.append(msg)

    # 2. fallback_providers
    for i, fb in enumerate(cfg.get("fallback_providers", [])):
        fb_model = fb.get("model", "")
        ok, msg = check_endswith_free(fb_model, f"fallback_providers[{i}].model", fb.get("provider"))
        if not ok: errors.append(msg)

    # 3. auxiliary (valida si existe en config, aunque estuviera comentada y alguien la descomente)
    aux = cfg.get("auxiliary", {})
    if aux:  # si auxiliary existe en el YAML parseado (descomentada)
        for task in ["vision", "web_extract", "tts_audio_tags", "title_generation", "session_search", "compression", "background_review", "approval", "mcp"]:
            task_cfg = aux.get(task, {})
            model = task_cfg.get("model", "")
            if model:  # solo si explícitamente configurado
                ok, msg = check_endswith_free(model, f"auxiliary.{task}.model", task_cfg.get("provider"))
                if not ok: errors.append(msg)

    # 4. approvals.mode
    approvals = cfg.get("approvals", {})
    if approvals.get("mode") != "smart":
        errors.append(f"approvals.mode: '{approvals.get('mode')}' ≠ 'smart'")
    if approvals.get("timeout") != 1800:
        errors.append(f"approvals.timeout: {approvals.get('timeout')} ≠ 1800")

    # 5. skills.guard_agent_created
    if not cfg.get("skills", {}).get("guard_agent_created", False):
        errors.append("skills.guard_agent_created: false (debe ser true)")

    # Log + Notificación Telegram (stdout va al usuario en Telegram)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a") as log:
        from datetime import datetime
        log.write(f"\n{'='*60}\n{datetime.now().isoformat()} | Session start\n")
        if errors:
            log.write("FALLOS:\n")
            for e in errors:
                log.write(f"  - {e}\n")
            # NOTIFICACIÓN TELEGRAM: stdout se entrega al usuario en messaging platforms
            print("🚨 CONFIG-VALIDATOR: FALLOS CRÍTICOS DETECTADOS")
            for e in errors:
                print(f"  ❌ {e}")
            print("⚠️ Revisa config.yaml y corrige antes de continuar.")
        else:
            log.write("OK: todos los checks pasaron\n")
            # Silencioso en éxito (no molesta)

    return 0 if not errors else 1

if __name__ == "__main__":
    sys.exit(validate())