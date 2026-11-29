#!/bin/bash
# Uso: tools/preview/preview.sh <ruta/al/modelo.glb> <salida.png> [distancia]
# Crea un proyecto Godot temporal aislado, importa el modelo y genera una hoja con 4 vistas.
set -e
GLB="$(realpath "$1")"; OUT="$(realpath -m "$2")"; DIST="${3:-0}"
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d /tmp/gdpreview.XXXX)"
cp "$HERE/preview.gd" "$TMP/"
NAME="$(basename "$GLB")"; cp "$GLB" "$TMP/$NAME"
# texturas externas junto al glb (si las hay)
for ext in png jpg; do cp "$(dirname "$GLB")"/*.$ext "$TMP/" 2>/dev/null || true; done
printf 'config_version=5\n[application]\nconfig/name="preview"\n[display]\nwindow/size/viewport_width=512\nwindow/size/viewport_height=640\n[rendering]\nrenderer/rendering_method="forward_plus"\nanti_aliasing/quality/msaa_3d=2\n' > "$TMP/project.godot"
printf '[gd_scene format=3]\n[ext_resource type="Script" path="res://preview.gd" id="1"]\n[node name="P" type="Node3D"]\nscript = ExtResource("1")\n' > "$TMP/preview.tscn"
godot --headless --path "$TMP" --import >/dev/null 2>&1 || true
xvfb-run -a -s "-screen 0 1024x1024x24" godot --path "$TMP" --rendering-driver vulkan \
  --write-movie "$TMP/f.png" --fixed-fps 4 --quit-after 4 res://preview.tscn -- --model="res://$NAME" --dist=$DIST >"$TMP/log.txt" 2>&1 || { tail -20 "$TMP/log.txt"; exit 1; }
grep -E "ERROR|SCRIPT ERROR" "$TMP/log.txt" | head -5 || true
ls "$TMP"/f*.png > "$TMP/n.txt"; ffmpeg -v error -y -start_number 0 -i "$TMP/f%08d.png" -frames:v 1 -vf "tile=4x1" "$OUT"
rm -rf "$TMP"
echo "Vista previa: $OUT"
