#!/bin/bash
# Renderiza N fotogramas de una escena del proyecto principal a PNG (Movie Maker).
# Uso: tools/render_scene.sh <res://escena.tscn> <carpeta_salida> <frames> [WxH] [args de usuario...]
set -e
SCENE="$1"; OUTDIR="$2"; FRAMES="$3"; RES="${4:-960x540}"; shift 4 || true
mkdir -p "$OUTDIR"; rm -f "$OUTDIR"/f*.png
cd "$(dirname "$0")/.."
xvfb-run -a -s "-screen 0 1920x1080x24" godot --path . --rendering-driver vulkan --resolution "$RES" \
  --write-movie "$OUTDIR/f.png" --fixed-fps 10 --quit-after "$FRAMES" "$SCENE" -- "$@" > "$OUTDIR/log.txt" 2>&1 || true
grep -E "ERROR|SCRIPT ERROR|Parse Error" "$OUTDIR/log.txt" | head -20 || true
ls "$OUTDIR" | grep -c png
