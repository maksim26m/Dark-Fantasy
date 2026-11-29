#!/bin/bash
# Regenera TODO el audio de DUERMEVELA y lo verifica.
# Uso: tools/audio/build_all.sh            (unos 15 min con 4 núcleos)
#      tools/audio/build_all.sh sfx voice  (solo esas partes: music, amb, sfx, voice)
set -e
cd "$(dirname "$0")"
PARTS="${*:-sfx voice amb music}"
for p in $PARTS; do
  case $p in
    sfx)   python3 gen_sfx.py ;;
    voice) python3 gen_voice.py ;;
    amb)   python3 gen_amb.py ;;
    music) python3 gen_music.py ;;
  esac
done
python3 manifest.py
python3 analyze.py ../../assets/audio/music ../../assets/audio/amb ../../assets/audio/sfx ../../assets/audio/voice \
  | grep -E "revisar" || echo "QA: sin avisos"
