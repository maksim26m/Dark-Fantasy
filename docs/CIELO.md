# El cielo de Duermevela (especificación obligatoria)

> **El cielo es una de las partes más importantes del juego** (palabras del usuario). No es un fondo: es un personaje. **Nunca es el mismo**: cambia poco a poco según dónde estás, cuánto has avanzado, la fase de la luna y lo que pasa a tu alrededor.
>
> El primer cielo que se hizo era un fallo: un degradado violeta apagado, plano e igual en todas partes. Las referencias mandan, sobre todo `docs/ESTRELLA_POLAR.md` (la luna de purpurina y la tormenta violeta).

---

## 1. Principios
1. **Nunca vacío.** En cualquier dirección hay algo que mirar: nubes iluminadas, estrellas gordas con destellos, la luna, ojos, rayos, espirales…
2. **Nunca igual.** El cielo se calcula continuamente como una **mezcla de capas**. Cada capa tiene parámetros que dependen de:
   - **dónde estás:** la región, con mezcla suave en las fronteras;
   - **la altura:** en una cumbre se ve más cielo y más estrellas, y desde las nubes cambia;
   - **la fase lunar:** 8 fases de unos 6 min cada una;
   - **el progreso:** las Brasas conseguidas;
   - **eventos:** lluvia de estrellas, tormenta, apertura de ojos…
   - **estados del jugador:** Mal de Luna, insomnio en el castillo, bajo el agua…
3. **Transiciones lentas y oníricas.** Al caminar de una región a otra, el cielo se transforma en 20–60 s. Nada de cortes. Las nubes cambian de color, las estrellas se encienden y aparecen elementos nuevos con fundidos.
4. **Saturado, con contraste extremo y bloom fuerte.** Negro profundo entre nubes y destellos blancos puros.
5. **El cielo guía.** Los elementos del cielo de una región se ven de lejos desde la vecina: la tormenta violeta del castillo asoma en el horizonte noroeste y la espiral del observatorio, por el noreste. Eso invita a ir.

---

## 2. Capas del cielo (de lejos a cerca)

| # | Capa | Qué es | Parámetros variables |
|---|---|---|---|
| 1 | **Fondo** | Degradado del cénit al horizonte, más una banda de horizonte brillante | color cénit, color medio, color horizonte, brillo de horizonte, curva |
| 2 | **Nebulosas** | Nubes de gas cósmico pintadas (violeta, magenta, cian) muy suaves | intensidad, colores, escala, rotación lenta |
| 3 | **Vía de purpurina** | Una banda de estrellas densa cruzando el cielo, con brillo iridiscente | intensidad, ángulo, color |
| 4 | **Estrellas** | 3 capas: polvo fino, estrellas medianas y estrellas gordas con destello de 4 puntas | densidad, tamaño, velocidad de titileo, tinte, % con destello |
| 5 | **Espiral galáctica** | Remolino de estrellas que gira muy despacio | intensidad, posición, velocidad de giro |
| 6 | **Aurora** | Cortinas de luz que ondulan | intensidad, colores (2), altura, velocidad |
| 7 | **Luna Risueña** | Actor 3D lejano de purpurina iridiscente, con halo, destellos y mariposas | tamaño aparente, brillo, expresión, posición en el cielo (fase), halo |
| 8 | **Sol Dormido** | Cara de sol tras las nubes del horizonte sur, con resplandor cálido | visibilidad, ojos abiertos 0–1 |
| 9 | **Ojos del cielo** | Ojo grande azul brillante más 2–4 pequeños, sobre banco de nubes | número, apertura, hacia dónde miran, intensidad |
| 10 | **Cara en las nubes** | Rostro enorme formado por las nubes, casi invisible | visibilidad, ojos abiertos |
| 11 | **Nubes altas** | Cirros finos e iridiscentes | cobertura, color, velocidad |
| 12 | **Nubes grandes** | Cúmulos volumétricos de algodón con bordes plateados por la luna y huecos negros; pueden arremolinarse | cobertura, densidad, altura, color de luz, color de sombra, remolino, velocidad |
| 13 | **Tormenta** | Iluminación interna de nubes y rayos ramificados violetas (Niagara) con destello en el suelo | frecuencia, color, intensidad |
| 14 | **Nubes bajas y niebla** | Bancos de niebla del color de la región y el Mar de Nubes bajo la isla | altura, densidad, color, brillo |
| 15 | **Partículas de cielo cercano** | Estrellas fugaces, mariposas de luz, luciérnagas altas, ceniza de luz, pétalos | tipo, densidad |

Cada región define un **preset** con todos esos parámetros. El juego mezcla los presets cercanos con pesos según la posición. Encima se suman los modificadores de fase lunar, progreso, eventos y estados.

---

## 3. El cielo de cada región (presets)

Pesos de mezcla: se usan los pesos de bioma de `assets/world8k/biomas.png`, suavizados con un radio de 300–600 m. Así, al cruzar de una región a otra, el cielo pasa poco a poco de un preset a otro.

| Región | Dominante | Elemento estrella | Nubes | Estrellas | Otros |
|---|---|---|---|---|---|
| **Claro del Despertar** | azul luciérnaga | Luna Risueña muy grande y baja, dormida, con purpurina | pocas, bajas y plateadas | muchas, gordas | mariposas de luz y estrellas fugaces lentas; es la primera impresión del juego |
| **Musgovilla** | índigo cálido | humo de chimeneas que sube y se vuelve nube | cúmulos suaves con borde dorado por las ventanas | normales | farolillos que suben al cielo de vez en cuando; el hogar |
| **Bosque Añil** | cian y rosa | la luna de purpurina entre las copas (Favorita 1) | huecos entre copas | densas | mariposas de luz y niebla blanca brillante a ras de suelo |
| **Ciénaga Esmeralda** | verde turquesa | cielo bajo y verdoso, con reflejos del agua brillante en las nubes | bajas, densas, verdes por abajo | pocas, filtradas | luciérnagas altas y burbujas de luz que suben |
| **Marisma de los Faroles** | dorado tenue y gris lavanda | cientos de **faroles de papel** subiendo lentamente | finas, quietas | suaves | melancolía; reflejo perfecto en el agua quieta |
| **Bosque de Juguetes** | rojo desvaído y azul | **móvil de cuna gigante** colgando del cielo (lunas y estrellas de madera que giran) | nubes de algodón de juguete | estrellas que parecen recortadas en papel | rarísimo y tierno |
| **Valle de los Gigantes** | azul plata | **la Cara en las nubes** muy visible: es el sueño de los gigantes | grandes, lentas, que "respiran" | normales | aurora tenue |
| **Arboleda de los Susurros** | blanco hueso y lila | **ojos que se abren entre las nubes** si te quedas quieto | niebla alta y lechosa | casi ninguna | inquietante; la niebla tapa casi todo |
| **Terrazas de Té** | jade y violeta | **vapor de las teteras** que forma nubes con forma de dragón y peces | rosadas y suaves | normales | pétalos que caen del cielo |
| **Castillo de la Mano** | violeta eléctrico | **tormenta violeta con rayos** (Favorita 2) | remolino de tormenta sobre el castillo | escasas | murciélagos y destellos rojos en las ventanas; se ve desde muy lejos |
| **Monte del Ojo** | gris azulado y verde | **el gran Ojo del Cielo** en la cumbre, que imita al ojo de la montaña | rápidas, rasgadas por el viento | muchísimas en la cumbre (más altura = más estrellas) | nieve azul que brilla |
| **Riscos de los Nidos** | negro pluma y plata | **bandadas de cuervos** con chistera cruzando la luna | rasgadas | normales | plumas que caen |
| **Grutas de Cristal** (en la entrada) | violeta geoda | un cielo falso dentro de la gruta: cristales que imitan estrellas | — | cristal | al salir, el cielo real se revela con un fundido |
| **Praderas del Reloj Parado** | plata y latón | **el cielo está detenido**: nubes y estrellas fugaces congeladas a medio camino y un reloj de constelaciones | quietas | quietas | si das cuerda a un reloj, el cielo se mueve unos segundos |
| **Feria de Medianoche** | rojo, blanco y violeta | **fuegos artificiales lentos** que dibujan caras; la noria recortada contra la luna | con reflejos de las bombillas | normales | guirnaldas de bombillas hacia el cielo |
| **Jardines del Caballero** | rosa oscuro | **pétalos de rosa** que caen del cielo y luna rosada | rosadas y bajas | suaves | melancolía de Bella Durmiente |
| **Observatorio** | azul marino, plata y oro | **la espiral galáctica** gigante en el cénit, con constelaciones dibujadas con líneas doradas | casi ninguna | densísimas | planetas con anillos muy cerca, como un planetario |
| **Dunas de Azúcar Lunar** | lavanda nácar | **aurora lavanda y rosa** enorme ondulando | ninguna | muchas | brillos de azúcar en el aire |
| **Pueblo de los Espantapájaros** | naranja y añil | **luna de cosecha naranja**, enorme y baja | finas y anaranjadas | normales | cuervos en silueta |
| **Cementerio Risueño** | verde fantasma | **estrellas que bailan** en corro despacio; luna con sonrisa más ancha | finas | bailarinas | fuegos fatuos altos |
| **Arrecife Seco** | rosa coral y cian | **peces y medusas que nadan en el cielo** | ondulantes, como olas vistas desde abajo | normales | burbujas de luz; parece el fondo del mar visto desde abajo |
| **Lago de las Estrellas** | azul espejo | **cielo doble**: el lago lo refleja todo y abajo hay estrellas que arriba no están | finas | muy densas | camino de luz de luna sobre el agua |
| **Biblioteca Ahogada** | azul tinta | **páginas y letras** que flotan y forman nubes de palabras | de tinta | pocas | cascada de tinta que cae a las nubes |
| **Muelle de Nubes** | blanco nube y dorado | el **Mar de Nubes** debajo, infinito, con ballenas de nube que asoman | por encima y por debajo | normales | faroles del muelle |
| **Orilla del Fin** | blanco espuma y negro | el **borde del mundo**: las nubes caen hacia abajo como cascada, con islotes flotantes recortados | cascadas de nube | normales | ballenas de nube y viento |
| **Mar de Nubes** | arcoíris | **ojos enormes en el cielo** y pirámides arcoíris; el Sol Dormido se ve cerca | caminas sobre ellas | densas | todo a la vez: es el sueño dentro del sueño |

---

## 4. Lo que cambia con el tiempo y el progreso

- **Fase lunar** (8 fases de unos 6 min):
  - en luna nueva hay más estrellas y aurora, y la luna es solo un perfil con los ojos encendidos;
  - en luna llena la luna está enorme, muy brillante y con más purpurina, y salen secretos.
- **Brasas del Sol** (de 0 a 7):
  - cada Brasa hace el cielo un poco más inquieto: más ojos, la cara de las nubes más visible y la luna con una expresión distinta (curiosa → divertida → inquieta → enfadada o enternecida);
  - en el horizonte sur, el Sol Dormido brilla más y entreabre un ojo.
- **Ciclo de la noche** (ya que nunca amanece): una "marea" de unos 20 min en la que la luna cruza el cielo, la aurora sube y baja y hay más o menos nubes.
- **Final "Despertar":** el único amanecer del juego. El cielo se vuelve dorado por primera vez, las nubes se abren y el Sol abre los ojos. Tiene que ser el momento más espectacular.

## 5. Eventos de cielo (aleatorios, raros, memorables)

| Evento | Cuándo y dónde | Qué pasa |
|---|---|---|
| **Lluvia de estrellas** | 2–3 veces por hora | Decenas de estrellas fugaces. Si una cae cerca, deja un "fragmento de estrella" que se puede recoger. |
| **El Ojo se abre** | Al usar magia oscura o en lugares concretos | El ojo grande del cielo se abre del todo y te mira unos segundos. |
| **Tormenta violeta** | Se desplaza desde el castillo | Rayos, un destello en el suelo y lluvia de luz. |
| **Procesión de faroles** | Marisma, jardines y cementerio | Faroles que suben al cielo en fila. |
| **Ballena de nubes** | Orilla del Fin y Muelle | Una ballena enorme hecha de nube pasa despacio. |
| **El cielo se detiene** | Praderas, o al usar un reloj | Todo el cielo se congela y el sonido baja. |
| **Eclipse risueño** | Una vez por partida, tras la 4.ª Brasa | La luna tapa al Sol Dormido y por un momento solo se ve su sonrisa. |
| **Aurora completa** | Luna nueva en las dunas o el observatorio | La aurora cubre todo el cielo. |

## 6. Estados del jugador que alteran el cielo
- **Mal de Luna** (por mirar la procesión): el cielo se tiñe de violeta y la luna te persigue con la mirada, más cerca.
- **Insomnio** (castillo): el cielo se afila, con más contraste, más estrellas y ojos abiertos.
- **Bajo el agua** (el caballero): el cielo se ve ondulado a través de la superficie.
- **Té del Ermitaño:** "ver en la oscuridad" muestra constelaciones ocultas que señalan secretos.

## 7. Implementación en Unreal (guía)
- **`ADVCielo`** (un actor en el nivel) mantiene un **`FDVEstadoCielo`**, una estructura con todos los parámetros de las 15 capas.
  - Cada frame calcula el estado objetivo: la mezcla de presets de región (pesos de `biomas.png` con radio de suavizado y la posición de la cámara), más la fase lunar, el progreso, los eventos y los estados.
  - Interpola el estado actual hacia el objetivo con constantes de 20–60 s.
- **Presets:** `UDVPresetCielo` (un DataAsset por región), editables sin código.
- **Render:**
  - **Domo de cielo** propio (mesh esférica, material unlit, *Is Sky*): fondo, nebulosas, vía, estrellas con destello de 4 puntas, espiral, aurora, cara en las nubes y cirros, todo con parámetros del estado (Material Parameter Collection).
  - **VolumetricCloud** con material propio de cúmulos grandes, con color de luz y sombra parametrizado y remolino por un campo de rotación.
  - **Actores 3D lejanos** que siguen a la cámara: Luna Risueña (material de purpurina iridiscente), Sol Dormido, ojos del cielo, móvil de cuna, ballenas, peces, planetas…
  - **Niagara:** rayos, estrellas fugaces, mariposas de luz, faroles, pétalos, fuegos artificiales y páginas.
  - **Luz:** la DirectionalLight de luna cambia de color e intensidad con el estado, y la SkyLight se recaptura de forma progresiva.
- **Rendimiento:** domo y estrellas en un solo material; nubes volumétricas con calidad según el preset gráfico; partículas con presupuesto por región.

## 8. Cómo se valida
- **Por región:** una captura de cielo mirando a 4 direcciones, más una a ras de suelo con el camino, **comparadas lado a lado con `docs/referencias/`** y con las 2 favoritas.
- **Transiciones:** un vídeo cruzando la frontera entre 3 pares de regiones.
- **Al usuario:** el cielo se le enseña en cuanto exista, antes de seguir con lo demás.
- **Prohibido:**
  - un cielo realista apagado;
  - degradados planos sin elementos;
  - estrellas de 1 píxel;
  - un cielo igual en dos regiones distintas;
  - cambios bruscos.
