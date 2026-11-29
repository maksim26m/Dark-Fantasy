# Investigación: resumen para el equipo

Dos informes de investigación sirvieron de base al diseño. El GDD ya recoge lo esencial (paleta, tipografías y reglas). Aquí queda lo que no cabe allí.

## La estética

### Nombre y estéticas vecinas
No tiene un nombre fijo. En TikTok se etiqueta #darkfantasy, #80sdarkfantasy, #dreamcore y #liminal. En realidad mezcla tres códigos:
- **"80s Dark Fantasy"**: meme de IA de 2022 con estética de cine de muñecos;
- **"Silicon Dreams" / Retro CGI**: los renders de Bryce, Poser y Vue de los 90-2000;
- **Dreamcore**: ojos, nubes y lógica de sueño.

Además toca:
- **Whimsigoth**: soles y lunas con cara.
- **Lunarpunk**: bioluminiscencia.
- **Dungeon synth / comfy synth**: la música natural de la estética.

> **Ojo:** la página "Dark Fantasy" de la Aesthetics Wiki describe el grimdark de Berserk y Souls. Eso es justo **lo que hay que evitar**.

### La emoción central
**Anemoia**: nostalgia por algo que nunca se vivió. Frases reales de la gente:
- *"I miss this place, and I don't even know why."* ("Echo de menos este sitio y ni sé por qué.")
- *"It's like looking through your imagination."* ("Es como mirar dentro de tu imaginación.")
- *"Uniquely unsettling, yet oddly comforting."* ("Inquietante como nada, y aun así extrañamente reconfortante.")
- Sobre el salvapantallas del laberinto de Windows 95: *"It always felt like something important was about to reveal itself… but it never did."* ("Siempre parecía que algo importante estaba a punto de revelarse… pero nunca pasaba.")
- Sobre la música de Erang: *"a kingdom from my childhood that nobody knows and where I will probably never go back."* ("Un reino de mi infancia que nadie conoce y al que probablemente nunca volveré.")

### Por qué funciona
- **Memoria prestada:** imágenes culturales compartidas que el cerebro "reconoce".
- **La baja fidelidad se lee como "textura del recuerdo".**
- **Liminalidad:** la duermevela y la hipnagogia.
- **Algo ligeramente incorrecto:** el CGI de los 90 y los muñecos de los 80 ya eran inquietantes de por sí.
- **Miedo seguro:** asustar desde el sofá.
- **Soledad tranquila.**
- **Lo inalcanzable.**
- **Escala infantil:** todo es más grande que tú.

### Cuatro reglas de diseño
1. El misterio nunca se resuelve del todo.
2. Siempre hay un hogar cálido a la vista.
3. Nunca castigar al jugador.
4. Dejar mirar sin prisa.

## Referencias

### Cine y televisión
| Bloque | Títulos |
|---|---|
| Fantasía de los 80 | *Cristal oscuro*, *La historia interminable*, *Legend*, *Dentro del laberinto*, *Willow*, *Oz, un mundo fantástico*, *Tarón y el caldero mágico*, *El último unicornio*, *NIMH, el mundo secreto de la Sra. Brisby*, *The Storyteller* de Henson |
| Animación y series | *David el Gnomo* (BRB, España, 1985) |
| Herederos | *Over the Garden Wall*, *MirrorMask* |

### Arte
| Bloque | Artistas y obras |
|---|---|
| Hadas y gnomos | Brian Froud y Alan Lee (*Faeries*), Rien Poortvliet (*Gnomos*) |
| Ilustración de fantasía | Kinuko Craft, Rodney Matthews (regla: un solo color dominante), Roger Dean |
| Ilustración clásica | Rackham, Dulac, Kay Nielsen |
| Referencias puntuales | Odilon Redon (el ojo-globo), la luna de Méliès |
| CGI y salvapantallas | Bryce, Digital Blasphemy, los salvapantallas 3Planesoft, After Dark |

### Juegos
| Bloque | Títulos |
|---|---|
| Aventura clásica de PC | *Myst*, *Riven*, *King's Quest V–VII* |
| Rol y estrategia | *Secret of Mana*, *Heroes of Might & Magic II–III*, *Warcraft III* / *WoW* (Duskwood, Zangarmarsh) |
| Consola de los 90-2000 | *Majora's Mask* (la luna con cara), *Klonoa*, *MediEvil*, *Spyro*, *Fable* |
| Indies actuales | *Dread Delusion*, *Lunacid* |

### Música
- **Dungeon synth:** Mortiis (era 1), Erang, Old Tower, Fief.
- **Comfy synth:** Grandma's Cottage, Mushroom Grandpa.
- **Bandas sonoras:** Trevor Jones, Tangerine Dream (*Legend*), James Horner (*Willow*).
- **Timbres:** General MIDI tipo SC-55 (Crystal, Atmosphere, Goblins, Choir).
- **No citar ni imitar a Burzum** (su autor fue condenado por asesinato y es neonazi).

## Diseño de juego

### De dónde sale la sensación
1. **Entender a medias.** Miyazaki leía libros por encima de su nivel y rellenaba lo que no entendía con la imaginación.
2. **Lentitud.**
3. **Baja fidelidad deliberada.** Harryhausen: "si haces la fantasía demasiado real, la vuelves mundana".
4. **Oscilar entre lo tierno y lo siniestro.**

### Lecciones de otros juegos
| Juego | Qué funciona | Riesgo |
|---|---|---|
| Lunacid | Usa la fase lunar real del reloj del sistema. | — |
| Dread Delusion | Sin minimapa; el mapa se completa explorando. | — |
| Hollow Knight | El mapa se compra al cartógrafo y se actualiza en los bancos. | — |
| Morrowind | Indicaciones en texto en vez de marcadores. | Que las indicaciones estén mal. |
| Ico | Quitar HUD aumenta la presencia. | Pasarse quitando (Ueda lo reconoció). |
| Ghost of a Tale | La oscuridad crea atmósfera. | Tan oscuro que no se ve nada. |
| Bloodborne | La Perspicacia: saber demasiado revela y te hace vulnerable. | — |
| Majora's Mask | La luna que se acerca como reloj de pavor. | — |

### Combate
- **Telegrafiado:** anticipación de 500–700 ms (y de 700–900 ms en ataques pesados de jefe), ventana de castigo de 600 ms o más e invulnerabilidad de la esquiva en torno a 400 ms.
- **Fichas de ataque:** como máximo 2 enemigos atacan a la vez.
- **Golpes que recargan magia**, como en Death's Door.
- **Hechizos útiles también en exploración.**

### Animación
- Animación "a dos": Spider-Verse, Guilty Gear Xrd (en este último, mantener las poses clave mejora la legibilidad).
- **La cámara y el desplazamiento van a 60 fps; el cuerpo, a 12.**
- **Muestrear el movimiento secundario al mismo ritmo escalonado.** Si no, la barba flota suave sobre un cuerpo entrecortado.
- **Dinámica de segundo orden (t3ssel8r):** frecuencia f, amortiguación ζ y respuesta r; con r<0 sale anticipación.

### Interfaz
- Menú diegético tipo grimorio (Oblivion, Tunic).
- Tutorial sin pantallas invasivas (Tunic).
- Sonidos de UI de una sola paleta de materiales, afinados en una escala.

## Fuentes principales
- **Estética y nostalgia:**
  - knowyourmeme.com/memes/ai-generated-80s-dark-fantasy
  - forgetales.substack.com/p/the-nostalgia-effect-of-dark-fantasy
  - uncurve.substack.com/p/the-nostalgia-of-places-weve-never
  - aesthetics.fandom.com/wiki/Silicon_Dreams
  - gizmodo.com/i-miss-the-dreamy-lo-fi-mystery-of-the-windows-95-maze-1847032776
  - dazeddigital.com (comfy synth)
- **Diseño de juego:**
  - gamedeveloper.com/game-platforms/anatomy-of-an-enemy-attack-in-dark-souls-3
  - rpgsite.net (entrevista a Dread Delusion)
  - gamedeveloper.com (Tunic)
  - gdcvault.com/play/1026613 (A Short Hike)
- **Animación:**
  - youtube.com/watch?v=KPoeNZZ6H4s (t3ssel8r, dinámica de segundo orden)
