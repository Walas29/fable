#!/usr/bin/env python3
"""Copia la respuesta de los crons de Hermes al buzón de Jarvis (~/.openjarvis/avisos)."""
import pathlib, sys
JOBS = {"ba696d865e7e": "facebook-plan-lunes", "2e95fbc0c5bf": "facebook-plan-jueves"}
H = pathlib.Path.home()
base, avisos = H/".hermes/cron/output", H/".openjarvis/avisos"
estado = H/".openjarvis/.puente_cron_vistos"
vistos = set(estado.read_text().split()) if estado.exists() else set()
avisos.mkdir(parents=True, exist_ok=True)
for jid, nombre in JOBS.items():
    for f in sorted((base/jid).glob("*.md")):
        k = f"{jid}/{f.name}"
        if k in vistos: continue
        vistos.add(k)
        if "--init" in sys.argv: continue
        t = f.read_text(errors="ignore")
        r = (t.split("## Response", 1)[1] if "## Response" in t else t[-3000:]).strip()
        if r and r != "[SILENT]":
            stamp = f.stem.replace("-", "").replace("_", "-")[:13]
            (avisos/f"{stamp}-{nombre}.txt").write_text(r[:3500])
estado.write_text("\n".join(sorted(vistos)))
