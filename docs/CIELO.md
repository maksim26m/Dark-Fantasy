# El cielo de Duermevela (especificación obligatoria)

> El usuario comparó el primer cielo con sus referencias y es un fallo grave: era un degradado violeta apagado con nubes finas y estrellas invisibles. **En las referencias el cielo es un personaje.** Ocupa media pantalla, está saturado y vivo, y casi siempre tiene algo que te mira.

## Reglas
1. **El cielo nunca está vacío.** En cualquier dirección y momento hay al menos uno de estos: la Luna Risueña, nubes grandes iluminadas, estrellas con destellos, ojos, una cara en las nubes, rayos, una espiral galáctica o un sol con cara.
2. **Saturación y contraste altos:**
   - Colores: violeta eléctrico (#7a3cff), azul cobalto (#2a4bff), índigo (#1a1060), magenta (#c23cff) y blanco plateado en los bordes de las nubes.
   - Negro profundo entre las nubes, para dar contraste de render de los 90.
3. **Nubes protagonistas:** cúmulos grandes y algodonosos (nubes volumétricas o capas pintadas) con iluminación fuerte desde la luna, bordes plateados y huecos negros. A veces se arremolinan.
4. **Estrellas densas y gordas:** muchas, con destellos de 4 puntas grandes y titilantes, y purpurina. Deben verse en cada captura.
5. **La Luna Risueña:**
   - enorme (15–25 % de la altura de la pantalla cuando se mira);
   - con purpurina iridiscente y destellos alrededor (mariposas de luz);
   - con halo y glow fuerte;
   - parpadea y sigue al jugador.
6. **Elementos que vigilan**, en una rotación lenta, con más presencia según avanza la historia y según la región:
   - **Ojos del cielo:** uno grande azul brillante más 2–4 pequeños, por encima de un banco de nubes. Se abren y cierran despacio.
   - **La cara en las nubes:** un rostro enorme y casi invisible formado por las nubes (el Sol soñando), que abre los ojos a veces.
   - **Tormenta violeta:** rayos morados entre las nubes (Castillo de la Mano y Riscos).
   - **Espiral galáctica:** un remolino de estrellas en el cénit (Observatorio, Mar de Nubes, finales).
   - **El Sol con cara**, durmiendo tras las nubes en el horizonte (sur).
7. **Cada región tiene su cielo** (preset de colores, nubes y elemento estrella). Algunos ejemplos:

   | Región | Cielo |
   |---|---|
   | Bosque Añil | luna enorme entre copas y mariposas de luz |
   | Ciénaga | nubes bajas verdosas |
   | Castillo | tormenta violeta |
   | Mar de Nubes | ojos y pirámides |
   | Observatorio | espiral galáctica |
   | Praderas | cielo congelado, con nubes quietas |
   | Dunas | aurora lavanda |

8. **Reflejos:** el agua (lago, ciénaga) refleja ese cielo con estrellas y destellos.
9. **Prohibido:** cielo realista apagado, degradados planos sin elementos, estrellas de 1 píxel y un cielo con menos peso visual que el suelo.

## Implementación sugerida en Unreal
- **Base:** SkyAtmosphere (noche) + VolumetricCloud con material propio de algodón grande, con mucha densidad y dispersión hacia la luna.
- **Domo de cielo propio** (material unlit, emisivo, encima de todo):
  - estrellas procedurales con destellos;
  - espiral, aurora y cara en las nubes como capas de textura pintada o procedural, con máscara animada.
- **Actores 3D lejanos:** la Luna Risueña, los ojos del cielo y el Sol dormido, con un glow fuerte (bloom de umbral bajo para lo emisivo).
- **Rayos:** Niagara con meshes de rayo y un destello de luz direccional violeta.
- **Comprobación:** captura en cada región, comparada lado a lado con las referencias (`docs/referencias/`) antes de darlo por bueno.
