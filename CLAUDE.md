# Instrucciones para Claude: lo que el usuario quiere (léelo entero antes de empezar)

Este repo empieza casi vacío a propósito. Solo contiene lo que el usuario dijo en un chat anterior sobre su estilo y sus decisiones, para no tener que repetirlo. **Todo lo demás lo construyes tú desde cero y mejor.** El historial de git guarda un intento anterior (modelos, música, mundo, prototipo en Godot), pero el usuario lo descartó. No lo recuperes salvo que te lo pida.

## Cómo trabajar con el usuario
- **Idioma:** habla SIEMPRE en español, sin cambiar de idioma a mitad de tarea (lo pidió explícitamente). Los términos técnicos en inglés están bien.
- **Tiempo:** quiere el MAYOR resultado posible, no rapidez. Tiene un mes. "Trabaja muchísimo en cada detalle, dame el juego bastante después." Nada a medias.
- **Ojo para el detalle:** se fija mucho. Detectó una luna "girada" en una vista previa. **Revisa cada captura con lupa antes de enseñarla** (orientación, simetría, que nada flote ni esté torcido).
- **Preguntas:** hazle solo las que de verdad cambien el estilo del juego. El resto decídelo tú como director.
- **Agentes:** puedes usar varios en paralelo si conviene, con tareas bien separadas.
- **Aprobación:** antes de producir algo en serie (modelos, música, biomas), enséñale UNA prueba y espera su visto bueno. Ya rechazó dos cosas producidas en serie sin consultar.

## El juego que quiere
- **Género:** un juego de **AVENTURA**. Ir por ahí, **explorar y ver muchísimas cosas raras**.
- **Estética:** dark fantasy en su variante **nostálgica**: el CGI de fantasía de finales de los 90 y principios de los 2000, onírico. **No** el grimdark de Dark Souls o Berserk. Lo describe como "ese sentimiento que muchísimas personas sienten como nostalgia y no saben explicar".
- **Tono:** **cuento onírico** con un punto **caprichoso**: maravilla con una inquietud ligera, nada de gore ni sustos.
- **El estilo dark fantasy debe estar en TODO:** lo visual, la jugabilidad (cómo se juega y qué se hace), los menús, la interfaz y el sonido. Tú eres el creador y debes adaptar tu forma de crear a ese sentimiento.
- **Mundo abierto GIGANTE** con **muchísimos sitios**: pantanos, bosques, zonas abiertas… y todo lo demás. Los ejemplos que da son solo para describir lo que quiere; **no te bases en ellos, inventa**.
- **Visualmente debe disfrutarse de verdad.**
- **Combate:**
  - solo **al llegar a ciertos lugares**;
  - con estilo dark fantasy, **no un combate normal de golpes**. Su ejemplo, que no es una petición: "tirar pociones al brujo";
  - mientras paseas hay **una probabilidad ligera de encuentros aleatorios**, como una pandilla de enanos verdes raros o esqueletos.
- **Personajes:** se **elige al empezar**, y cada uno tiene **jugabilidad realmente distinta**: utilidades, tamaño (por dónde puede pasar), más vida, más protección, más velocidad…
- **Cámara:** **primera y tercera persona**, que se cambian en Ajustes.
- **Animaciones:** nada estático, pero **no realistas**. Su ejemplo: una capa que se mueve con el aire, pero no como en la vida real, sino con un movimiento "medio minimalista, como dark fantasy". Hay que cuidar este tipo de detalles.
- **Playlists dentro del juego:** el usuario pasará sus canciones más adelante para meterlas.
- **Plataforma:** **solo PC**, con **teclado y ratón y mando**. Un **juegazo de verdad**, nunca de navegador.

## Motor y PC
- **Motor:** **Unreal Engine 5.9**, elección del usuario.
- **PC:** RTX 5080, Ryzen 7 9800X3D y 32 GB de DDR5-6000 CL30. Es muy potente.
- **Instalado:** UE 5.9, Visual Studio 2022, Git + Git LFS y la app de Claude.
- **Repo:** `maksim26m/Dark-Fantasy`, clonado en `C:\Juegos\Dark-Fantasy`.

## Referencias visuales (`docs/referencias/`)
Hay dos vídeos de TikTok, de los que se guardan fotogramas:
- **Luna-calavera con purpurina** que sonríe, rodeada de mariposas de luz y destellos de 4 puntas.
- **Mago removiendo un caldero** entre setas que brillan.
- **Montaña con un ojo verde gigante** que parpadea.
- **Mago caminando de espaldas** por un camino brillante entre setas gigantes, bajo una luna llena.
- **Caballero con armadura** sentado.
- **Castillo sobre una mano de piedra gigante.**
- **Círculo ritual** con fuego azul y goblins.
- **Cara de mago gigante en el cielo.**
- **Gnomo de gorro rojo** entre amanitas.
- **Ojos enormes en el cielo** sobre pirámides arcoíris en un mar de nubes.
- **Ciénaga turquesa** con gnomos y un duende.
- **Sol con cara somnolienta.**
- **Rey-demonio azul con corona.**
- **Camino de luz cian** con tormenta violeta.
- **Espiral galáctica** con un sol de cara roja.

Son referencias del estilo, no del contenido: no hay que copiarlas.

### ⭐ Sus dos FAVORITAS (mandan sobre todo lo visual)
`FAVORITA_1_luna_purpurina.png` y `FAVORITA_2_camino_tormenta.png`. Lo que dijo y lo que se ve en ellas:

1. **La luna de purpurina.**
   - Luna creciente de **purpurina iridiscente** (reflejos de arcoíris, como lentejuelas) con una cara de sonrisa enorme y dientes que brillan.
   - Decenas de destellos de 4 puntas y mariposas de luz.
   - **Fíjate también en el ambiente**, que según él "es brutal":
     - el **bosque con muchísima variedad** (coníferas, hoja ancha, troncos con musgo, helechos, arbustos, hierba alta);
     - **flores rojas, amarillas y violetas en primer plano**, el único color cálido;
     - **setas blancas que brillan** y **niebla blanca luminosa** baja;
     - un **camino de tierra** que se mete en el bosque;
     - un **muro de árboles altos** que casi tapa un cielo azul noche;
     - **contraste extremo**: negros profundos y destellos blancos con bloom.
   - **La vegetación es detallada y casi realista** (render de fantasía tipo principios de los 2000), **no cartoon**. La magia viene de la luz.
2. **El camino de la tormenta.**
   - El suelo es un **camino de luz líquida cian/turquesa** que ilumina desde abajo.
   - **Cielo violeta eléctrico con rayos.**
   - **Siluetas negras recortadas:** árboles retorcidos, casitas, murciélagos, cadenas con faroles rojos.
   - **Mago de espaldas** en tercera persona, caminando hacia el fondo.
   - Pocos colores muy saturados: violeta, cian y negro, con un acento rojo.

## El cielo: "una de las partes más importantes del juego"
- Debe ser como el de sus referencias: **un personaje**. Saturado, lleno de detalle (nubes grandes iluminadas, estrellas gordas con destellos, la luna, ojos, rayos, espirales…), **nunca vacío ni apagado**.
- **No puede ser el mismo en todas partes:** tiene que **ir cambiando poco a poco según dónde te encuentres**, y además con el progreso, la fase de la luna y los eventos. Las transiciones son lentas y oníricas.
- **Tiene que ser muy completo.**
- El primer cielo que se le enseñó (un degradado violeta apagado con nubes finas) le pareció mal comparado con las referencias.

## Lo que ya rechazó (no lo repitas)
- **Modelos 3D con aspecto de dibujos animados** (colores planos, proporciones de juguete, formas lisas): "no se asimilan a lo que yo quiero en dark fantasy, esto no es como en mis referencias".
- **Música sintetizada con instrumentos de sintetizador simples:** "no me convence ninguno".
  - Lo único que salvó fue **un fragmento** (el tema principal, hacia el minuto 2:18): una sección lenta y misteriosa en modo dórico, con **coro etéreo "aah"**, **arpegios de caja de música**, **campanitas de cristal**, una campana grave y un pad cálido, justo antes de un clímax suave del coro.
  - Esa es la dirección musical, pero **con sonido de calidad real**.
- **Un cielo realista apagado y plano.**
- **Una vista de prueba con el modelo torcido:** revisa la orientación siempre.
