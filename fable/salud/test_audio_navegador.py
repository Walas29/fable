import json, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_navegador as an

def falso(flujos, al_dormir=None):
    def run(cmd, **k):
        if cmd[1:3] == ["-f", "json"]:
            return types.SimpleNamespace(stdout=json.dumps([{"index": i, "mute": m, "properties": {"application.name": n}} for i, (n, m) in flujos.items()]))
        if cmd[1] == "set-sink-input-mute": flujos[int(cmd[2])] = (flujos[int(cmd[2])][0], cmd[3] == "1")
        return types.SimpleNamespace(stdout="")
    return run, (lambda s: al_dormir and al_dormir())

def test_ok_sin_silencio():
    f = {1: ("Google Chrome", False)}; run, d = falso(f)
    assert an.revisar(run=run, dormir=d)["estado"] == "ok"

def test_jarvis_escuchando_no_se_toca():
    f = {1: ("Google Chrome", True)}; run, d = falso(f, lambda: f.update({1: ("Google Chrome", False)}))
    r = an.revisar(run=run, dormir=d); assert r["estado"] == "ok" and "Jarvis" in r["detalle"]

def test_pegado_se_recupera_y_solo_chrome():
    f = {1: ("Google Chrome", True), 2: ("Spotify", True), 3: ("Chromium", True)}; run, d = falso(f)
    r = an.revisar(run=run, dormir=d)
    assert r["estado"] == "recuperado" and r["flujos"] == [1]
    assert f[1][1] is False and f[2][1] is True and f[3][1] is True

def test_solo_ver_no_toca():
    f = {1: ("Google Chrome", True)}; run, d = falso(f)
    assert an.revisar(recuperar=False, run=run, dormir=d)["estado"] == "silenciado" and f[1][1] is True

def test_sin_pactl_no_rompe():
    def run(*a, **k): raise FileNotFoundError("pactl")
    assert an.revisar(run=run, dormir=lambda s: None)["estado"] == "error"

def test_pactl_sin_conexion_es_error():
    run = lambda *a, **k: types.SimpleNamespace(stdout="", stderr="Connection refused", returncode=1)
    assert an.revisar(run=run, dormir=lambda s: None)["estado"] == "error"

if __name__ == "__main__":
    n = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"): v(); n += 1; print("ok", k)
    print(f"{n}/{n}")
