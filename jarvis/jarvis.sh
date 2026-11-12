#!/bin/bash
# Lanzador de JARVIS (voz)
export JARVIS_NUM_CTX=4096
pactl set-default-sink alsa_output.pci-0000_00_1f.3.hdmi-stereo 2>/dev/null
cd "$HOME"
"$HOME/.openjarvis/src/.venv/bin/python" "$HOME/.openjarvis/jarvis_voz.py"
echo
read -p "Jarvis se cerró. Pulsa Enter para cerrar esta ventana."
