#!/bin/bash
# Regenera los 4 Sonadores (personaje, armas sueltas y primera persona) y sus previews.
# Uso: tools/blender/characters/build_all.sh [ids...]     (por defecto: los cuatro)
#   Cada script tarda unos minutos (malla SDF + horneado de texturas en Cycles CPU).
# Salidas:
#   assets/models/characters/<id>.glb, fp_<id>.glb
#   assets/models/weapons/*.glb
#   tools/blender/previews/<id>.png, <id>_pose.png, fp_<id>.png y una por arma
set -e
cd "$(dirname "$0")/../../.."
IDS="${@:-peregrino caballero gnomo bruja}"
REV=/tmp/dv_chars_review
PV=tools/blender/previews
mkdir -p "$PV"
for id in $IDS; do
  echo "== $id"
  blender -b --python tools/blender/characters/$id.py -- review > /tmp/dv_build_$id.log 2>&1 || { tail -30 /tmp/dv_build_$id.log; exit 1; }
  grep -E "TOTAL|EXPORTADO assets|\[bake\]" /tmp/dv_build_$id.log || true
done
# previews (el visor muestra frente, 3/4, perfil y espalda)
for id in $IDS; do
  tools/preview/preview.sh assets/models/characters/$id.glb $PV/$id.png
  tools/preview/preview.sh $REV/${id}_pose.glb $PV/${id}_pose.png
  tools/preview/preview.sh $REV/${id}_fpview.glb $PV/fp_${id}.png
done
for w in $REV/*_lift.glb; do
  [ -e "$w" ] || continue
  b=$(basename "$w" _lift.glb)
  tools/preview/preview.sh "$w" $PV/$b.png
done
echo "Listo."
