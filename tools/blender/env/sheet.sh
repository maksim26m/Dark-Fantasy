#!/bin/bash
# Uso: tools/blender/env/sheet.sh salida.png id [id ...]  -> hoja de contacto (previews apiladas, 1024 px de ancho)
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
OUT="$1"; shift; ARGS=(); for id in "$@"; do ARGS+=(-i "$ROOT/tools/blender/previews/env_$id.png"); done
N=$#; F=""; for i in $(seq 0 $((N-1))); do F="$F[$i:v]scale=${W:-1024}:-1[s$i];"; done
for i in $(seq 0 $((N-1))); do F="$F[s$i]"; done
ffmpeg -v error -y "${ARGS[@]}" -filter_complex "${F}vstack=inputs=$N" "$OUT" 2>/dev/null || cp "$ROOT/tools/blender/previews/env_$1.png" "$OUT"
