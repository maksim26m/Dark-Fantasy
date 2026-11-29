# Música: dirección y estado

## Opinión del usuario sobre la música sintetizada
- **Ninguna pieza le convence.** Si tuviera que elegir una, sería `tema_duermevela`, **sobre todo hacia el minuto 2:18**.
- **Qué suena en el 2:18** (60 BPM, 4 s por compás, compás 34-36):
  - es el final de la **sección C, "misterio"**, en **si dórico**, con progresión Bm7 – E/B – Amaj7 – E/G# – F#m – Esus – E;
  - el **coro soprano "aah"** canta una melodía lenta;
  - una **caja de música** hace arpegios;
  - hay **campanitas de cristal** sueltas, una **campana grave** y un pad cálido debajo;
  - justo después llega el **clímax suave**: el coro canta el motivo principal con la celesta doblando a la octava.
- **Dirección que se deduce:**
  - lo **misterioso y melancólico** (modos dórico y eólico);
  - **coros etéreos**, caja de música, cristal y campanas;
  - lento, con espacio y reverb amplia;
  - menos "chiptune/synth crudo" y más **atmósfera de coro y caja de música**.

## Qué no funciona del audio actual
- **El timbre:** los instrumentos sintetizados a mano suenan a sintetizador barato, no a la atmósfera de las referencias.

## Plan
1. **Las playlists del usuario** serán la música principal de exploración (Caja de Música). Él pasará sus canciones.
2. **Banda sonora propia rehecha con sonido de verdad:**
   - **librerías de muestras reales libres** (por ejemplo VSCO 2 Community Edition, CC0, con coros, celesta, arpa, campanas y cuerdas), renderizadas desde las mismas partituras;
   - o, si el usuario lo prefiere y tiene cuenta, generación con IA musical usando la sección del 2:18 como referencia de estilo.
3. **Mantener:**
   - los **motivos**: el principal, `[69,74,76,80,78,76]` (re lidio);
   - la **Nana Perdida**: `[81,90,88,86,83,85,86]`.
   - Las partituras están en `tools/audio/gen_music.py` y `tools/audio/motifs.py`.
4. **Antes de producir en serie,** enseñar al usuario UNA pieza nueva basada en la sección del 2:18 y esperar su aprobación.
5. **Los efectos de sonido y los ambientes** siguen siendo provisionales. Se revisarán con el mismo criterio cuando el juego tenga imagen en Unreal.
