#!/bin/bash
# Uso: tools/blender/env/preview_env.sh id [id ...]
# Genera tools/blender/previews/env_<id>.png con el visor del juego (2 en paralelo).
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
one() {
  id="$1"; f="$ROOT/assets/models/nature/$id.glb"; [ -f "$f" ] || f="$ROOT/assets/models/props/$id.glb"
  [ -f "$f" ] || { echo "no existe $id"; return; }
  "$ROOT/tools/preview/preview.sh" "$f" "$ROOT/tools/blender/previews/env_$id.png" >/dev/null 2>&1 && echo "ok $id" || echo "FALLO $id"
}
export -f one; export ROOT
printf '%s\n' "$@" | xargs -P "${PJ:-2}" -I{} bash -c 'one {}'
