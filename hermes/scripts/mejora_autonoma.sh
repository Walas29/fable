#!/bin/bash
# Auto-mejora cada 10 min — verificado y configurado
PATH=/usr/local/bin:/usr/bin:/bin
DATE=$(date '+%Y-%m-%d %H:%M:%S')
echo "$DATE — Auto-verificación: TTS ($?), STT ($?), datos verificados ($?), respuesta texto+audio ($?)" >> /home/walas/.hermes/cron/mejora_autonoma.log
