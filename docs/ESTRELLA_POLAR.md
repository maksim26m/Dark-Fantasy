# Estrella polar visual: las 2 referencias favoritas del usuario

Son `docs/referencias/FAVORITA_1_luna_purpurina.png` y `docs/referencias/FAVORITA_2_camino_tormenta.png`. **Todo el juego debe poder ponerse al lado de estas dos imágenes sin desentonar.** En caso de duda, mandan ellas sobre cualquier otro documento.

## Favorita 1: la luna de purpurina
- **Material:** la luna creciente no es piedra gris. Es una superficie de **purpurina iridiscente** (arcoíris de reflejos: azul, violeta, rosa, verde, dorado) sobre una base oscura. Brilla como lentejuelas.
- **Cara:** está tallada en el borde interior del creciente. Ojos cerrados o entornados, como dormida o en éxtasis, y una sonrisa enorme con dientes que brillan blanco-azulado. Es dulce y siniestra a la vez.
- **Destellos de 4 puntas:** decenas, de tamaños distintos, que titilan sobre la luna y alrededor.
- **Mariposas de luz:** blanco-azuladas que flotan, aletean despacio y se rodean de halo.
- **El entorno es oscuro y realista a la vez:**
  - árboles negros-verdes;
  - un camino de tierra;
  - flores rojas y amarillas en primer plano, el único color cálido;
  - setas blancas que brillan;
  - niebla blanca baja que brilla a la izquierda.
- **Contraste extremo:** zonas casi negras junto a destellos blancos puros con bloom fuerte.

### El AMBIENTE de la Favorita 1 ("brutal", según el usuario)
No es solo la luna: **el bosque que la rodea** es lo que hace la escena. Así hay que construir los bosques:
- **Capas de profundidad muy marcadas:**
  1. **Primer plano:** cama de flores muy densa (rojas, amarillas, violetas, rosas) con hojas verdes oscuras. Es el único color cálido de la imagen.
  2. **Plano medio:** setas blancas que brillan, de varios tamaños, con sombrero ancho y algunas con láminas que emiten luz azulada. Una **niebla blanca baja y luminosa** sale de entre los arbustos y brilla con bloom.
  3. **Camino de tierra** que se pierde hacia el fondo entre los árboles: invita a entrar.
  4. **Fondo:** muros de árboles altísimos y variados que casi tapan el cielo, dejando huecos.
- **Mucha variedad de vegetación en el mismo encuadre, nunca un bosque de un solo árbol:**
  - **Árboles:** coníferas oscuras, árboles de hoja ancha, troncos gruesos con musgo y pinos altos en silueta.
  - **Plantas bajas:** helechos, arbustos redondos, hiedra, hierba alta, flores silvestres y setas en racimos.
- **Aspecto:** vegetación **detallada y casi realista** (texturas ricas, hojas de verdad, como un render de fantasía de principios de los 2000 tipo Oblivion o Fable, pero de noche). **No cartoon ni low-poly liso.** La magia viene de la luz (destellos, niebla brillante, setas que brillan, purpurina), no de simplificar las formas.
- **Luz:**
  - **Clave fría:** luna azul-violeta desde arriba.
  - **Rellenos que brillan:** setas, niebla y destellos.
  - **Sombras:** casi negras, verde-azuladas.
  - **Atmósfera:** el aire está lleno: destellos flotando, mariposas de luz y niebla, siempre algo moviéndose.
- **Cielo visto desde el bosque:** azul noche profundo entre las copas, con algunas estrellas y la luna asomando enorme por encima de la línea de árboles.

**Regla para TODOS los bosques del juego** (Añil, Juguetes, Arboleda, Gigantes, Jardines…):
- composición en capas: flores delante, setas y niebla en medio, camino y muro de árboles al fondo;
- al menos **6–10 especies vegetales distintas** por zona;
- densidad alta;
- elementos que brillan repartidos;
- partículas en el aire.

**Fuente de assets en Unreal:** para lograr este nivel de vegetación hay que usar **bibliotecas de vegetación de alta calidad** (Fab/Quixel Megascans, packs de bosque gratuitos de Fab) o PCG con buenos assets. Los modelos por script no llegan a este nivel. Después se ajustan con nuestros materiales: tinte nocturno, brillos, purpurina y viento escalonado.

## Favorita 2: el camino de la tormenta
- **El camino de energía:** el suelo es un camino de **cáusticas cian/turquesa luminosas** (manchas de luz líquida, como luz bajo el agua) que guía hacia el fondo. Es **la luz principal de la escena**: ilumina desde abajo.
- **Cielo de tormenta:** violeta eléctrico saturado, con nubes iluminadas desde dentro y **rayos morados** que se ramifican.
- **Siluetas negras recortadas:** árboles retorcidos, casitas en lo alto, murciélagos y bolas colgantes, y cadenas con faroles rojos.
- **Composición:** perspectiva central con un punto de fuga hacia el castillo, el camino como línea guía y el mago (con sombrero de estrellas y bastón) de espaldas en primer plano, en 3.ª persona.
- **Detalles:** setas pequeñas brillantes en los bordes y lucecitas rosadas.
- **Paleta reducida:** violeta, cian y negro, con pequeños acentos rojos. Mucha saturación.

## Qué sacamos de aquí (obligatorio)
1. **Materiales de purpurina iridiscente** para lo mágico: la luna, las túnicas, los ojos del cielo y las Brasas. Necesitan shader propio con destellos y reflejos de arcoíris dependientes del ángulo.
2. **Caminos de cáusticas luminosas cian** (no solo juntas brillantes): manchas de luz líquida animadas que iluminan el entorno y a los personajes desde abajo. Son los caminos mágicos principales.
3. **Bloom fuerte y contraste extremo:** negros profundos y destellos blancos puros. Nada de imagen gris o lavada.
4. **Siluetas negras recortadas contra cielos saturados.**
5. **Destellos de 4 puntas y mariposas de luz** como sistema de partículas omnipresente en zonas mágicas.
6. **Paleta por escena reducida a 2–3 colores dominantes saturados**, más un acento cálido pequeño (flores, faroles).
7. **Cámara de 3.ª persona** detrás del personaje, mirando al punto de fuga, como en la Favorita 2.
