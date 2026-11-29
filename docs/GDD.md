# DUERMEVELA — Documento de Diseño (GDD)

> *«La luna te ha visto. No pasa nada. Casi nunca pasa nada.»*

Versión 1.0 · Motor: Godot 4.7 (Forward+) · Plataforma: PC (Windows/Linux) · Controles: teclado + ratón y mando

---

## 0. Decisiones del director (tus respuestas)

| Tema | Decisión |
|---|---|
| Tono | Cuento onírico con un punto caprichoso. Maravilla con inquietud ligera. Nada de gore ni sustos. |
| Género | Aventura de mundo abierto grande, con muchísimos puntos de interés. Lo central es explorar y ver cosas raras. |
| Combate | En lugares concretos y en encuentros aleatorios al pasear (pandillas de duendes verdes, esqueletos…). Usa el estilo "de sortilegio": pociones, maldiciones, rituales, ingenio y entorno, no solo golpes. |
| Protagonista | Se elige al empezar entre 4 soñadores. Cada uno se juega de forma distinta: tamaño, vida, defensa, velocidad, rutas, utilidades. |
| Cámara | Primera y tercera persona, se cambia en Ajustes y con una tecla. |
| Plataforma | PC con teclado + ratón y mando (Xbox/PlayStation). Juego instalable (.exe), no navegador. |
| Música | Reproductor de playlists dentro del juego. Las canciones del jugador se cargan desde una carpeta. |

---

## 1. Visión

**Frase:** *Despiertas en un camino de piedras que brillan, bajo una luna que sonríe. Este reino es el sueño de un Sol dormido. Para volver a casa tienes que despertarlo… aunque eso signifique que todo esto deje de existir.*

### Pilares
1. **Mirar sin prisa.** Cada rincón es una postal de salvapantallas encantado de los 90. El jugador debe querer pararse a mirar.
2. **Tierno e inquietante a la vez.** Todo sistema tiene dos caras: la luna sonríe… pero te sigue con los ojos.
3. **Ingenio antes que fuerza.** El combate es de sortilegio: pociones, maldiciones, luz, nanas, bailes y trucos.
4. **Un misterio que nunca se explica del todo.** El lore se cuenta en fragmentos, en descripciones y en lo que se ve.
5. **Nunca castigar.** Morir es "despertar" en la última vela. La tensión viene de la atmósfera, no de la frustración.
6. **Un hogar cálido siempre a la vista.** Ventanas amarillas a lo lejos, la aldea de gnomos y las velas encendidas.

### La sensación (resumen de la investigación)
- **Anemoia:** nostalgia por algo que nunca viviste. Frases que repite la gente: *"echo de menos este sitio y no sé por qué"*, *"siento que ya estuve aquí"*.
- **"Salvapantallas encantado":** el mundo de los renders de Bryce, Poser y Vue, de los fondos de pantalla de fantasía y de los CD-ROM. Un lugar que se podía mirar pero nunca habitar. **Aquí por fin se puede entrar.**
- **Miedo seguro:** *"inquietante, pero extrañamente reconfortante"*. Lo siniestro observa, no ataca.
- **La escala infantil:** setas, manos y ojos gigantes. El mundo vuelve a ser más grande que tú.
- **Lo inalcanzable:** *"algo importante estaba a punto de revelarse… y nunca lo hizo."*

---

## 2. Biblia visual

### Paleta (regla: 65–70 % base nocturna, 20 % medios fríos, ≤10 % acentos que emiten luz; cada escena con un color dominante)
| Uso | Hex |
|---|---|
| Sombras (nunca negro puro) | `#0A0826` |
| Cielo índigo / cobalto / violeta | `#161A4A` / `#1F3A93` / `#3B2A78` |
| Niebla lavanda / horizonte | `#6E5BB5` / `#8F7FD1` |
| Luz de luna / halo | `#BFD3FF` / `#EEF3FF` |
| Piedra lunar / musgo | `#5A5F8A` / `#2F6B5A` |
| Setas: rosa, magenta, verde ácido, cian | `#FF4FC8` `#C2188F` `#B6FF4A` `#4FD8FF` |
| Luciérnagas | `#E4FF7A` |
| Ciénaga (superficie/fondo) | `#19E0C8` / `#0A7F86` |
| Ojo del monte (iris) | `#7CFF3F` |
| Destello 4 puntas (núcleo/halo) | `#FFF6D8` / `#9FC4FF` |
| Calidez de hogar / brasas | `#FFC25A` / `#FF7A3D` |
| Gorro de gnomo | `#D7263D` |
| Rey Insomne (piel/brillo) | `#3D5BD9` / `#8FB0FF` |
| Pirámides arcoíris | `#FF5E7E→#FFB54D→#FFF27A→#6BFF9E→#4DC3FF→#9B6BFF` |
| Adoquines (base/juntas brillantes) | `#2E2A5C` / `#7FE3FF` |

### Luz y posprocesado
- Una sola luz principal de luna, fría y suave, con sombras. Luz ambiente índigo que viene del cielo.
- Niebla volumétrica lavanda y niebla de altura en los valles. Rayos de luna entre los árboles.
- Glow amplio y suave, como el "resplandor exterior" de Photoshop. Lo que emite luz (setas, ventanas, ojos, runas) es lo que más brilla.
- Destellos de **estrella de 4 puntas** en todo lo mágico: agua, rocío, purpurina, ojos.
- Brillos especulares "plásticos" y halos de borde (fresnel) en los personajes, como en el CGI de los 90.
- Viñeta suave y un ligero tramado en los degradados del cielo.
- **Prohibido:** aberración cromática fuerte, desenfoque de movimiento, LUT teal-orange, profundidad de campo exagerada (el CGI de los 90 lo enfocaba todo), temblor de vértices de PS1, filtro VHS.

### Texturas y modelado
- Ruido fractal, mármol, piedra rica en detalle de alta frecuencia y purpurina en las túnicas.
- Formas "esculpidas", redondeadas, ligeramente exageradas: gorros larguísimos, narices grandes, setas descomunales.
- Formas geométricas puras como hitos del paisaje: pirámides, orbes, esferas cromadas.

### Cámara (cinemáticas, menú, fotos)
- Travelling lento hacia delante (0,5–1,5 m/s), sin cortes secos. Fundidos encadenados de 1,5–3 s, o fundido a índigo.
- Altura de niño (≈1,1 m), simetría y un punto de fuga hacia un hito (castillo, luna).
- FOV de juego: 70 por defecto (ajustable de 55 a 100). En cinemáticas, 45–60.

### Tipografía (Google Fonts, licencia OFL, se incluyen en el juego)
- **Títulos:** `Cinzel Decorative`, `Uncial Antiqua`.
- **Carteles caprichosos:** `Macondo Swash Caps`, `Jim Nightshade`.
- **Texto de cuento y diálogos:** `IM Fell English`, `Alegreya`.
- **Detalles góticos (con moderación):** `Grenze Gotisch`.
- Tratamiento: degradado dorado, resplandor exterior y destellos que aparecen sobre las letras.

### Escritura
- Segunda persona, frases cortas, ritmo de nana. La amenaza se dice con calma.
- Los goblins hablan en rima. Los gnomos a veces mienten (narradores poco fiables). Nadie explica el misterio entero.
- Léxico: musgo, candil, ciénaga, duermevela, umbral, bruma, añil, lucero, zarza, ensueño, hondonada, torreón, sortilegio.

---

## 3. Mundo e historia

### Premisa
Hace mucho, el **Sol** se quedó dormido. Desde entonces es de noche, la **Luna Risueña** no se ha ido y sonríe. El reino de **Duermevela** existe porque el Sol lo está soñando.

A veces alguien de "fuera" cae dentro del sueño. Los gnomos los llaman **Caídos**. Tú eres uno: despiertas sobre un camino de piedras luminosas sin recordar cómo llegaste.

El viejo mago **Ormund** (removiendo su caldero en la torre-seta de Musgovilla) te lo dice claro: *«Para volver a casa hay que despertar al Sol. Y para despertar al Sol hacen falta sus cuatro Brasas, que la noche escondió.»*

### Las 4 Brasas del Sol (objetivos principales, en cualquier orden)
1. **La Brasa del Caldero**, en la Ciénaga Esmeralda. La Madre Ciénaga la cuece en su caldero.
2. **La Brasa del Ojo**, en el Monte del Ojo. Es la lágrima del ojo gigante de la montaña.
3. **La Brasa del Caballero**, en los Jardines del Caballero Dormido. Él la guarda entre sus guanteletes y despierta con las 3 campanas del Cementerio Risueño.
4. **La Brasa del Lucero**, en el Mar de Nubes. Está en la cima de la Pirámide del Lucero, a la que se llega en la barca de nubes.

Con las 4, el **Puente de Alba** se enciende hacia el **Castillo de la Mano**, donde el **Rey Insomne** (que no ha dormido jamás) guarda al Sol dormido.

### Finales
- **Despertar** (agridulce): despiertas al Sol. Amanece por primera vez y el reino entero se disuelve en luz dorada. Los personajes se despiden y tú despiertas en tu cama. Créditos sobre el salvapantallas del reino.
- **Quedarse** (inquietante y tierno): le das las Brasas a la Luna. La noche ya no acabará nunca. Te sientas en el trono de la mano y la Luna te sonríe… ahora a ti.
- **Secreto, la Nana del Rey:** si encontraste las 7 notas de la Nana Perdida, el Rey Insomne por fin duerme. El Sol y la Luna comparten el cielo y amanece un alba violeta.

### El cielo como sistema
- La **Luna Risueña** cambia de expresión con tu progreso (curiosa → divertida → inquieta → furiosa o enternecida) y te sigue con la mirada.
- **Ojos en el cielo:** se abren poco a poco a medida que recoges Brasas y cuando usas magia oscura (maldiciones).
- **Fases lunares:** un ciclo de 8 fases (unos 6 min de juego cada fase). Algunos secretos solo aparecen con luna llena o con luna nueva.

---

## 4. Los cuatro Soñadores (se elige al empezar)

Todos pueden terminar el juego. Cada uno tiene **rutas, secretos y soluciones propias**, así que rejugar con otro es otra aventura.

| | **El Peregrino** | **El Caballero Hueco** | **Pimpollo, el Gnomo** | **La Bruja Nerea** |
|---|---|---|---|---|
| Fantasía | Mago errante con capa y bastón | Armadura vacía habitada por polillas y una llama | Gnomo diminuto de gorro rojo | Bruja joven de la ciénaga, con escoba |
| Tamaño | Medio (1,8 m) | Grande (2,2 m) | Pequeño (0,7 m) | Medio (1,7 m) |
| Vida / Defensa | 100 / media | 170 / alta (bloquea con escudo) | 65 / baja | 90 / media-baja |
| Velocidad | Normal | Lento (no corre, carga) | Muy rápido | Normal; muy rápida en escoba |
| Éter (magia) | 140 | 50 | 80 | 110 |
| Ataque básico | Bastonazos (3 golpes) | Espadazos lentos y pesados | Tirachinas (a distancia) | Varita: chispas curvas |
| Especial | **Hechizos**: Chispa, Luz de Luna (aturde sombras y esqueletos), Ráfaga (empuja) | **Embestida** con escudo (rompe muros agrietados), Bloqueo | **Travesuras**: trampas de cascabel, sigilo, robar a dormidos | **Maleficios**: Ranita (convierte en rana), Mal de Ojo |
| Pociones | Normal | Bebe mejor (más curación), lanza corto | **Lanza lejísimos** y con precisión | **Las crea donde sea** (caldero portátil) y son más potentes |
| Movilidad | **Planea con la capa** | **Camina por el fondo del agua** (se hunde y cruza lagos) | **Doble salto**, cabe por madrigueras y puertas de gnomo | **Vuela en escoba** a baja altura, también sobre la ciénaga |
| Limitaciones | Nada especial | No salta casi, rompe puentes frágiles, no cabe por huecos | Poco aguante, empujado fácilmente | Frágil en el cuerpo a cuerpo |
| Social | Los magos le hablan de tú a tú | Los esqueletos le saludan | Los gnomos le confían secretos y misiones | Los duendes verdes son neutrales con ella |

Cada uno tiene su propia vista en primera persona (manos y bastón, guantelete y espada, manitas y tirachinas, varita y escoba) y su propia animación de reposo, caminar, correr, atacar y celebrar.

---

## 5. Jugabilidad

### Bucle principal
Explorar → descubrir un punto de interés (cosa rara, NPC, secreto, ingrediente) → recoger y aprender → encuentro (combate de sortilegio o solución ingeniosa) → encender una **Vela de Vigilia** (checkpoint) → alquimia y mejoras → abrir nuevas rutas → Brasa.

### Exploración
- **Mundo abierto de unos 2,4 × 2,4 km**: una isla que flota sobre un mar de nubes, con 8 regiones y más de 100 puntos de interés.
- **Sin marcadores invasivos.** Se guía por hitos visibles desde lejos (la luna, la mano-castillo, el ojo del monte, la torre-seta, las pirámides), caminos de adoquines que brillan e indicaciones de NPCs ("pasada la seta azul gigante").
- **Mapa de pergamino** que se dibuja según exploras. El gnomo cartógrafo vende fragmentos. Puedes poner sellos propios.
- **Velas de Vigilia:** checkpoints rituales. Encenderlas guarda la partida, rellena la vida y permite el viaje rápido entre velas encendidas. Algunas tienen caldero.
- **Tipos de puntos de interés:** velas, aldeas, NPCs raros, cofres de musgo, anillos de hadas, estatuas que se mueven si no las miras, pozos de los deseos, miradores (con cámara cinematográfica), santuarios lunares, ruinas, madrigueras de gnomo, muros agrietados, nidos de polillas, ingredientes raros, notas de la Nana, Lágrimas de Luna, objetos de lore, acertijos goblin y puertas que solo se abren con cierta luna.

### Encuentros aleatorios al pasear
Al viajar por zonas salvajes hay una probabilidad ligera, dependiente de la región, de toparse con:
- **La Pandilla de Duendes Verdes:** 3–6 duendes con un tamborilero. Roban polvo de estrella, se ríen y lanzan botellas. *Ingenio:* con una poción de Nana se duermen y les puedes robar. Con la Bruja son neutrales.
- **Esqueletos Bailarines:** bailan en corro. *Ingenio:* únete al baile (emote) y te dejan pasar con un regalo. Si atacas, se recomponen salvo que pateas lejos su calavera o les das Luz.
- **Fuegos Fatuos:** te llaman. Si los sigues, llevan a un tesoro… o a una emboscada.
- **Hongos Errantes:** pacíficos. Si los pisas o golpeas, sueltan esporas de sueño.
- **La Procesión de Faroles:** fantasmas con farolillos. *Ingenio:* quédate quieto y no los mires, y dejan un regalo. Si los miras te ganas el "Mal de Luna" (visión violeta y la luna te persigue un rato).
- **Cuervos Sombrereros:** roban objetos brillantes y los esconden en nidos.
- **El Buhonero Goblin:** un mercader errante con objetos raros.
- **La Polilla Gigante:** atraída por tu luz. Si apagas el candil, se va.

### Combate de sortilegio
- **Cada enemigo tiene una "naturaleza"** (Sombra, Hueso, Hongo, Duende, Agua, Fuego, Constructo) con reacciones propias a cada poción o hechizo.
- **Pociones lanzables** con arco y trayectoria visible, que crean efectos de área:
  - **Fuego Fatuo:** quema y abre zarzas.
  - **Escarcha:** congela enemigos y el agua (plataformas de hielo).
  - **Nana:** duerme.
  - **Menguante:** encoge al enemigo, que se vuelve ridículo y chillón.
  - **Creciente:** hace crecer setas como plataformas.
  - **Luz:** aturde a sombras y esqueletos y revela lo oculto.
  - **Hedor:** espanta y confunde.
- **Reacciones caprichosas:** un duende dormido ronca con burbujas Zzz, un esqueleto con Luz se desmorona en huesos que intentan juntarse, un enemigo encogido sale corriendo chillando y una rana croa.
- **Entorno:** campanas que aturden a los fantasmas, setas que rebotan esporas, calderos que se pueden volcar y faroles que atraen polillas.
- **Defensa:** esquiva (cada uno la suya: rodar, embestir, saltito y giro de escoba) con una ventana generosa. La esquiva perfecta ralentiza el tiempo un instante, lo que da un efecto onírico.
- **Fijar objetivo** suave (con opción de duro). Como máximo 2 enemigos atacan a la vez (fichas de ataque).
- **Telegrafiado claro y caprichoso:** las setas se hinchan antes de soltar esporas y los duendes tropiezan si fallan. Anticipación de 500–700 ms en enemigos normales y de 700–900 ms en los ataques pesados de jefe.

### Jefes (con mecánica ritual)
1. **Madre Ciénaga.** Lanza calderadas. Hay que echar pociones opuestas en su caldero para estropear sus hechizos.
2. **El Ojo del Monte.** Hay que girar espejos de cristal para devolverle la luz de la luna, cegarlo y hacerlo llorar la Brasa.
3. **El Caballero Dormido.** Despierta con las 3 campanas. Duelo de honor: con cada fase se le cae una pieza de armadura y debajo solo hay flores.
4. **El Guardián del Lucero.** Una pirámide viviente con trampas de luz arcoíris.
5. **El Rey Insomne.** Gigante azul con corona. Para dormirlo hay que tocar las cajas de música de la sala mientras esquivas sus pesadillas.
6. **Opcionales:** la Gran Polilla y el Rey de los Duendes (pelea en una fiesta).

### Alquimia
- **Ingredientes:**
  - Seta Rubí, Seta Fosfo y Campanilla Lunar;
  - Lágrima de Ciénaga, Polvo de Polilla y Musgo Plateado;
  - Diente de Duende, Hueso Cantor, Pétalo Estelar y Ala de Mariposa Nocturna.
- **12 recetas.** Se descubren experimentando (combinaciones de 2–3 ingredientes) o con páginas de recetas.
- **Caldero:** está en algunas velas y casas, y la Bruja lleva uno portátil. Al preparar, se remueve con un pequeño ritmo; un buen ritmo da pociones de calidad superior.

### Progresión
- **Polvo de Estrella:** moneda para mercaderes y mejoras.
- **Lágrimas de Luna:** 3 dan +vida máxima. **Plumas de Búho:** 3 dan +éter máximo.
- **Mejoras propias de cada Soñador** con el herrero gnomo y con Ormund: bastón, espada, tirachinas y escoba.
- **Amuletos** encontrados en secretos, con efectos pasivos.

### Muerte
"Despiertas" en la última vela. El polvo de estrella sin gastar se queda donde caíste como un **gnomo-fantasma dormido** que puedes ir a despertar para recuperarlo. Si mueres otra vez antes, solo se pierde la mitad. Los enemigos normales no reaparecen; los encuentros aleatorios siguen.

---

## 6. Regiones

1. **El Claro del Despertar** (centro-sur): inicio. Camino luminoso, luciérnagas y el primer cartel torcido.
2. **Bosque Añil** (sur): setas gigantes, flores azules brillantes y mariposas. La luna cuelga muy baja. Tutorial natural.
3. **Musgovilla** (centro): la aldea de gnomos y el hub.
   - Casas-seta con ventanas cálidas, el mercado y la taberna El Sapo Dormido.
   - La torre-seta de Ormund, con caldero de fuego azul y círculo ritual.
   - El cartógrafo y el herrero.
4. **La Ciénaga Esmeralda** (oeste): agua turquesa que brilla, cipreses, goblins, ruinas hundidas y la cabaña de la Madre Ciénaga.
5. **El Monte del Ojo** (norte): una montaña con un ojo gigante verde que parpadea, atalayas en ruinas, cascadas y espejos de cristal.
6. **Jardines del Caballero Dormido** (noreste): un palacio comido por zarzas, rosas negras, estatuas y el caballero arrodillado.
7. **El Cementerio Risueño** (este): cruces torcidas, esqueletos que bailan, la procesión de faroles y el campanario.
8. **Lago de las Estrellas y Muelle de Nubes** (sureste): un lago que refleja estrellas y la barca hacia el **Mar de Nubes**, una zona aparte con pirámides arcoíris flotando y ojos en el cielo.
9. **El Castillo de la Mano** (noroeste): una mano de piedra gigante que sale de un abismo, con el castillo de ventanas rojas en la palma. Zona final.

---

## 7. Animación ("dark fantasy, no realista")
- **Personajes a 12 fps ("a dos", como en el stop-motion), con la cámara y el desplazamiento a 60 fps.** Los enemigos inquietantes (esqueletos, fantasmas) van a 8 fps, como los esqueletos de Harryhausen. Los impactos, a velocidad completa.
- **Movimiento secundario:** capas, barbas, gorros y colas con resortes de segundo orden, muestreados al mismo ritmo escalonado que el cuerpo. Movimiento mínimo y estilizado, nunca simulación realista de tela.
  - Capa: f≈1.2, ζ≈0.6. Barba: f≈2.5, ζ≈0.5. Gorro: f≈1.5, ζ≈0.3.
- **Squash & stretch suave** (5–15 %, conservando el volumen) en aterrizajes, lanzamientos y setas.
- **Animación procedural:** respiración, parpadeo, mirada con retraso, inclinación al acelerar, pies que se adaptan al terreno y fotogramas de "borrón" en los golpes.
- **Entorno vivo:** hierba y flores que se mecen escalonadas, setas que "respiran" su brillo, mariposas, luciérnagas, ojos que parpadean, humo de chimeneas, nubes que se deslizan y faroles que se balancean.
- **Ajuste:** "Animación: Stop-motion (12 fps) / Fluida" para quien la prefiera fluida.

---

## 8. Interfaz y menús
- **Pantalla de título en 3D:** el Claro de noche, la Luna Risueña y un travelling lento con fundidos entre vistas del reino. Si no tocas nada, la luna abre un ojo. Tras el final, el menú cambia.
- **Menú principal:** Continuar, Nueva partida, Cargar, Ajustes, Caja de Música, Créditos y Salir. Sonidos de pergamino, sello de lacre y campanilla, todos afinados en la misma escala.
- **Selección de Soñador:** los 4 en un diorama del claro, cada uno con su pose y su ficha.
- **Pausa como grimorio:** pestañas de Inventario, Alquimia, Mapa, Diario (misiones), Bestiario (bocetos), Lore, Caja de Música y Ajustes.
- **HUD mínimo:** la vida es una vela con llama y el éter un cristal lunar. Solo aparecen en combate o al cambiar. Brújula opcional.
- **Pantallas de carga:** una cita del reino con un objeto que gira lentamente.
- **Muerte:** una vela que se apaga y la luna que cierra un ojo. *«Duermes…»*
- **Diálogos:** texto que aparece letra a letra, un plano cercano del personaje y voces "gibberish" (murmullos con tono propio de cada personaje).

## 9. Ajustes
- **Cámara:** 1.ª/3.ª persona (tecla V), FOV, sensibilidad separada para ratón y mando, invertir eje Y, balanceo de cámara, distancia en 3.ª persona.
- **Gráficos:** preset (Bajo/Medio/Alto/Ultra), resolución, escala de render, pantalla completa o ventana, V-Sync, límite de FPS, sombras, niebla volumétrica, glow, oclusión ambiental, densidad de hierba y partículas, distancia de dibujado, brillo y gamma.
- **Estilo:** animación stop-motion o fluida, filtro "CRT suave" (opcional), intensidad de destellos.
- **Audio:** volúmenes General, Música, Ambiente, Efectos, Voces y UI. Modo de música: Banda sonora / Playlist / Mezcla.
- **Controles:** reasignar teclado y mando, vibración, "mantener o alternar" para correr y apuntar.
- **Accesibilidad e idioma:** tamaño de texto, velocidad del texto, subtítulos, Español/English.

## 10. Caja de Música (playlists)
- El juego lee las canciones de una carpeta `musica/` (junto al .exe y también en la carpeta de datos del usuario), en formatos .ogg, .mp3 y .wav.
- Se pueden crear varias playlists, con reproducción aleatoria, repetición, siguiente y anterior. Muestra un aviso "Ahora suena…" con el estilo del juego.
- Funciona como un objeto del mundo (una caja de música que llevas encima) y desde el menú.
- **Modo:** solo playlist, solo banda sonora del juego o mezcla (la playlist suena en exploración y la banda sonora en jefes).

---

## 11. Técnica
- **Godot 4.7, renderer Forward+:** niebla volumétrica, glow, SSAO y sombras suaves. Exporta a Windows (.exe) y Linux.
- **Terreno:** heightmap de 2049² (1 m por píxel), renderizado con clipmap (malla que sigue a la cámara con LOD) y colisión por HeightMapShape3D. Texturas por splatmap con mezcla triplanar.
- **Vegetación:** MultiMesh por zonas, con viento escalonado en shader y rangos de visibilidad.
- **Personajes:** modelados y riggeados por script en Blender y exportados a glTF. Animación procedural en Godot (Skeleton3D) con tiempo escalonado.
- **Audio:** efectos y banda sonora "dungeon synth" sintetizados por script (pads, coros, celesta, campanas, flauta). Buses separados.
- **Datos:** objetos, recetas, enemigos, diálogos, misiones y puntos de interés en archivos JSON o recursos de Godot editables.
- **Guardado:** JSON en `user://` con 3 ranuras más autoguardado en las velas.
- **Rendimiento objetivo:** 1080p a 60 fps en preset Medio con una GPU de gama media (GTX 1060 / RX 580).

## 12. Plan de producción (hitos)
1. **Cimientos:** proyecto, controlador de los 4 personajes, cámara 1.ª/3.ª, input teclado + mando, terreno, cielo, luna y posprocesado.
2. **Mundo:** heightmap diseñado, regiones, caminos brillantes, vegetación, hitos (mano-castillo, ojo, torre-seta) y agua.
3. **Sistemas:** inventario, alquimia, pociones, combate, IA, encuentros aleatorios, velas, guardado, mapa y diario.
4. **Contenido:** NPCs, diálogos, misiones, 100+ puntos de interés, jefes y finales.
5. **Menús, ajustes, Caja de Música, audio y música.**
6. **Pulido:** rendimiento, equilibrado, bugs y exportación a .exe.
