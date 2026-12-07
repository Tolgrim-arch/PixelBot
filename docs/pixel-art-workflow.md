# Flujo de creación y revisión en PixelBot

PixelBot ejecuta recetas deterministas; el agente decide composición, forma,
color y movimiento. Este flujo ligero sirve para sprites y cuadros de animación
creados mediante las recetas JSON de `pixelai render`. No inicia el proyecto
experimental de `pixelai project init` / `pixelai workflow start`, no abre una
revisión formal y no sustituye la validación específica de cada tipo de asset.

## 1. Define el objetivo antes de dibujar

Anota el tamaño nativo, la cámara, el fondo de juego, el rasgo que debe leerse a
1× y las restricciones que no pueden cambiar. Define el anclaje si el sprite
comparte suelo, equipo o capas con otros. Usa `pixelai guide --craft` y elige
la guía especializada más cercana. Para una cuadrícula fija, activa
`craft.lock_canvas_size`. Para arte nuevo, usa una receta nueva y `--fresh`.

## 2. Revisa la estructura antes de añadir detalle

Bloquea la figura con pocos colores. Para un personaje, revisa la relación
cabeza/torso, los huecos entre extremidades y el apoyo; para un prop, la lectura
del perfil y su escala en el escenario. Distingue qué debe cambiar y qué se debe
conservar en una frase concreta. Si la forma no funciona, no la des por buena
añadiendo sombreado. Si dos intentos repiten el mismo defecto, cambia el
planteamiento (proporción, pose, cámara o fuente de referencia), no solo colores
o píxeles de borde. El comando no certifica que esa decisión sea acertada.

### Primero la silueta, después el contorno

1. En el lienzo nativo, bloquea **solo la forma** con un color de relleno y `style: "lineless"`. Mira el borrador a 1×: una llave necesita un aro, un vástago y dientes que se lean **antes** de pintar el borde.
2. Reserva margen para el outline y separa las formas que deban quedar distintas. Si un diente mide 1 px, ese píxel es de metal. No lo reemplaces con dos píxeles oscuros: cambia proporciones si no cabe.
3. En una copia, aplica el outline de 1 px **sobre la transparencia adyacente**, no sobre el relleno. Si una abertura necesita borde interior, como el aro de una llave, reserva espacio para ese borde desde la silueta. En esa pasada usa `exterior_only: false` y comprueba que quede una abertura legible. Si usas contorno selectivo, la transición entre luz y sombra debe ser gradual.
4. Compara el contorno con el borrador original al mismo tamaño. Después, en otra pasada, añade el material, la luz y los detalles, sin perder la lectura a 1×.

```sh
pixelai workflow preview samples/revision-de-fallos/llave-contorno.json --against samples/revision-de-fallos/llave-silueta.json --outline-check --require-inner-rim 5 6 --keep-open 14 10 --profile item --mark-changes -o llave-outline.png
```

`--outline-check` es opcional para la **pasada de contorno**, no para una
revisión de color. Falla si se pierde o recolorea un píxel del cuerpo, si no
se añade outline, o si se añaden píxeles que no son vecinos directos del
cuerpo original. `--keep-open` se puede repetir para proteger posiciones
transparentes, como el centro del aro y la separación entre los dientes.
No prueba que el contorno esté completo ni que la llave se reconozca: revisa
también la lámina a 1×. Cuando el diseño necesite un borde interior continuo, usa
`--require-inner-rim X Y`: el punto selecciona un hueco cerrado de la
silueta base. PixelBot comprueba la franja interior de un píxel y que quede
un centro transparente. **Inner Rims** marca en coral lo que falta, y
`outline_check.inner_rims` da las coordenadas nativas. Si no cabe el borde,
agranda la abertura en la silueta. Para muescas abiertas, como la separación
entre los dientes, sigue usando `--keep-open`. Este control es optativo:
un hueco que no necesita tinta no debe marcarse.

El JSON de los perfiles `item` y `character` registra este orden en
`guided_review.construction_workflow` (`silhouette → outline → details`).
El flujo de detección de fallos se registra por separado; no reemplaza el
orden de construcción. No combines `--outline-check` con `--edge-only`, que revisa una
operación distinta: recolorear un borde que ya existe.

### Guía según el tipo de arte

```sh
pixelai workflow preview samples/manzana/manzana-v5.json --fresh --profile item --cue "tallo corto sobre la manzana" -o manzana-revision.png
```

Abre **1X Shape** antes del zoom: ¿puedes identificar el objeto sin el nombre?
Luego comprueba el material y el contorno sobre claro y oscuro. El
`guided_review` del JSON ordena las decisiones y separa las comprobaciones
manuales de los avisos medibles. Para ítems y personajes, señala los píxeles
que tocan el borde, están aislados incluso en diagonal o tienen alfa parcial.
Cada aviso indica el cuadro, las primeras coordenadas en la cuadrícula nativa,
qué revisar y cómo verificar una edición. Tocar el borde no implica un recorte;
un destello suelto puede ser deliberado. No se corrige el original.
Sigue el [flujo de reconocimiento de fallos](reconocimiento-de-fallos.md)
para decidir qué corregir y cómo verificar una copia revisada.

Si hay avisos, **Review Map** añade una columna sin pintar encima del sprite:
ámbar para contacto con el borde, coral para píxeles aislados y cian para
alfa parcial. Si un píxel combina señales, conserva las tres en cuadrantes
distintos. El mapa localiza todos los puntos, aunque el JSON solo enumere
una muestra. Con `--against`, puedes comparar ambos mapas y consultar el
conteo de marcas añadidas, retiradas o que siguen en la misma coordenada.
Mover una marca no demuestra que el problema se haya corregido: comprueba
la silueta y la lectura en la vista de 1×. Las filas de la referencia PNG
no se diagnostican.


| Tipo | Punto de partida | Comprobación posterior |
| --- | --- | --- |
| Ítem | `--profile item --cue "rasgo identificable"` | Confirma la silueta a 1× antes de texturizar; compara revisiones con `--against --mark-changes`. |
| Personaje | `--profile character` | Mira la separación de las extremidades, el agarre y el apoyo en el escenario. |
| Tileset | `--profile tileset` | Ejecuta `tilecheck` para ver la repetición y las uniones reales; `review_steps` enlaza las láminas y los tramos nativos. |
| Animación | `--profile animation` | Revisa los avisos por clip y abre los cuadros con `--frame`; usa `animation-check --rules` para contactos declarados. |
| Referencia borrosa | `workflow reference` | Lee `review_steps`: confirma escala y fase de la retícula antes de tocar la paleta. |

Sin `--frame`, un perfil muestra hasta cinco cuadros repartidos. El perfil
de animación analiza **todos** los clips, aunque solo muestre parte del atlas.
`frame` en sus avisos es el índice de la receta que acepta `--frame`;
`frame_index` es la posición dentro del clip. No se prueban anclajes no
declarados ni se evalúa si un objeto se reconoce automáticamente.

El corpus de regresión combina una manzana, un personaje, una baldosa, la
cascada y una referencia sintética borrosa con casos deliberadamente fallidos.
Ejecuta `python -m pytest -q tests/test_guided_review.py` para verificar la
revisión a 1×, las coordenadas, el orden retícula-paleta y que no se modifiquen
las fuentes. Las pruebas no sustituyen mirar las láminas.

## 3. Compara resultados a tamaño de juego

Desde la raíz del repositorio, reproduce un caso real:

```sh
pixelai workflow preview samples/bistec/32-v2/jugoso.json --against samples/bistec/32-v2/crudo.json --fresh -o revision-bistec.png
```

Abre el PNG al 100 %. Cada cuadro aparece a 1× y ampliado por vecino más
cercano, sobre oscuro y sobre claro o color de contexto. La vista **Shape** aísla la silueta. `--background "#657741"` usa un color representativo del
escenario; no simula el mapa real. `--zoom 2` a `--zoom 8` solo cambia la
ampliación. En animación, `--frame 0 --frame 3` acota los cuadros de la hoja;
el índice empieza en cero. La comparación requiere el mismo número de cuadros
y el mismo tamaño en los cuadros seleccionados; no alinea por pivote ni recorta.
Usa otro nombre de salida para cada revisión: el comando no sobrescribe archivos.

El JSON devuelve advertencias y, cuando se usa `--against`, distingue:

- `identical_visible_pixels`: la revisión no cambió píxeles visibles.
- `same_silhouette`: cambiaron valores RGBA visibles, pero la máscara de
  ocupación (alfa mayor que cero) es idéntica. Es el resultado esperado del
  bistec, donde cambia la cocción sin cambiar la forma. No prueba que una pose
  interna se mantuvo ni que mejoró el volumen.
- `silhouette_changed`: al menos un píxel entró o salió de la máscara. No
  prueba que la nueva forma sea mejor.

Usa medidas y revisión visual juntas. Para tiles, comprueba también empalmes
con `tilecheck`; para personajes, compara el apoyo y escala en el entorno;
para animaciones, mira la reproducción, no solo cuadros aislados.

### Compara un diseño nuevo con una referencia PNG

```sh
pixelai workflow preview samples/hongos-del-bosque/hongos.json \
  --fresh --reference /ruta/privada/referencia.png -o revision-hongos.png
```

La referencia estática aparece en su propia fila, a 1× y con el mismo zoom
entero que la receta. Los lienzos pueden tener tamaños distintos: no se
reescalan, no se recortan y no se alinean entre sí. La fila no contribuye a las
métricas de comparación ni se importa a la receta. El JSON incluye el tamaño
de la referencia y los límites de su alfa (derecha y abajo excluidos).

Combina `--reference` con `--against anterior.json` si también necesitas
comparar dos revisiones. `--mark-changes` y `--edge-only` solo comparan revisiones.
Usa `--background` para probar ambas sobre el mismo color; `--reference` no se
combina con `--scene`. Si la referencia es privada, mantén también la hoja
que la contiene fuera del repositorio.

### Contexto del juego, no solo un fondo plano

Para juzgar tamaño, contraste y relación con las baldosas, revisa el sprite
sobre un recorte PNG del juego a resolución nativa (sin zoom ni filtros).
La idea de usar las baldosas como referencia de tamaño viene del
[tutorial de sprites top-down de Raymond Schlitter](https://www.slynyrd.com/blog/2019/10/21/pixelblog-22-top-down-character-sprites).

```sh
pixelai workflow preview sprite.json --against anterior.json --scene mapa.png --at 24 12 -o revision-mapa.png
```

`--at X Y` coloca la esquina superior izquierda del lienzo del sprite en el
recorte. Si la receta ya declara `runtime.ground_anchor`, usa en su lugar
`--ground-at X Y`: ambas versiones y los cuadros seleccionados apoyarán su
anclaje renderizado en ese punto del mapa, aunque el margen o el anclaje local
difieran. Esto ayuda a comprobar el apoyo y la escala al colocar
[objetos sobre baldosas](https://www.slynyrd.com/blog/2019/9/18/pixelblog-21-top-down-objects).
No redondea anclajes fraccionarios ni adivina los ausentes. Cada
lienzo debe caber entero. La hoja
muestra la escena a 1× y ampliada sin suavizado, junto a las vistas de silueta
y fondo oscuro. Es una composición plana: no prueba colisiones, profundidad
ni orden de dibujo. Si estás revisando animación, reduce el recorte o usa
`--frame` para comparar las poses clave.

### Ritmo de un trazo de 1 píxel

Si una curva Pixel Perfect se ve dentada a 1×, añade `--stroke-steps` a
`workflow preview` para encontrar el escalón exacto en la receta. Marca
con `keep` solo las esquinas deliberadas. Usa `--stroke-option N` para
ver un ajuste propuesto a 1× antes de editar y `--against` para comprobar
la revisión completa después. El mapa usa las coordenadas de dibujo, antes de
filtros, y no modifica la imagen. Véase la
[pluma de estudio](../samples/estudio-ritmo-trazo/README.md).

### ¿El trazo se lee en juego?

Añade `--values` al comparar contra la revisión anterior. La hoja conserva
el color y presenta dos vistas adicionales, a 1× y con zoom entero. Convierte
a gris **después** de componer el sprite sobre `--scene` o `--background`, con
la misma luminancia sRGB de `palette check-ramp`; así se conserva el efecto
del fondo, incluso en píxeles translúcidos.

Si el trazo se pierde a 1×, prueba primero ajustar la claridad de la tinta,
no engrosar la línea. Deja menos contraste en los detalles secundarios.
Compara sin mover el sprite y usa `--mark-changes` si necesitas comprobar que
solo cambió el color. La [runa sobre un muro](../samples/estudio-valores/README.md)
muestra este caso con dos recetas editables. No conviertas el arte final a
gris ni fuerces contraste alto cuando la intención sea sutil.

### Control del borde manual

Si el contorno ya está dibujado, usa `lineless` para no añadir otro. Conserva
una sola silueta base y pinta el borde manual en una capa propia, seleccionando
píxeles de su perímetro; evita obtenerlo como el hueco entre dos formas casi
iguales. Compara sobre claro y oscuro: si se leen dos franjas paralelas, revisa
también la costra o el bisel. Véase el
[estudio del bistec jugoso](../samples/bistec/estudio-borde/README.md).
La máscara sin cambios no demuestra que el borde esté bien.

**Regla para cualquier contorno selectivo:** la transición de luz a sombra
siempre debe verse natural, nunca fuerte ni brusca. Donde gira la forma, usa
unos pocos píxeles opacos de color intermedio de la misma paleta, sobre el
perímetro. No ensanches el borde, no añadas una segunda franja ni uses
suavizado. Comprueba a 1× sobre fondo claro y oscuro; si se ve un corte brusco,
corrígelo antes de exportar.

Si solo estás ajustando el color del contorno, comprueba que la revisión no
tocó la máscara ni el interior:

```sh
pixelai workflow preview revisado.json --against anterior.json --edge-only -o revision-borde.png
```

El control conserva el PNG de revisión aunque falle. El JSON indica los
primeros puntos que cambiaron fuera del perímetro original o que cambiaron de
alfa, con coordenadas nativas. El borde de un hueco cerrado no se considera
exterior. No uses este control para redibujar una silueta o una sombra interior.
Acotar el cambio evita pintar otra banda junto al borde, pero no detecta todas
las bandas ni juzga la transición. Compara a 1× con las recomendaciones de
[Cure sobre bandas y contornos](https://pixeljoint.com/forum/forum_posts.asp?TID=11299).

## 4. Valida, exporta y registra

```sh
pixelai validate samples/bistec/32-v2/jugoso.json --fresh
pixelai render samples/bistec/32-v2/jugoso.json --fresh -o bistec.png
```

Para un GIF o atlas final, sigue [el control de animación](animation-check.md)
y comprueba los anclajes cuando corresponda. La vista previa no ejecuta los
controles de exportación, tiempos o reproducción y siempre queda con revisión
visual pendiente. Si necesitas agua en movimiento, parte de la
[cascada de 32 × 36](../samples/cascada/README.md): boca fija, reflejos que bajan
por fases y espuma sincronizada. Revisa el paso del último cuadro al primero
antes de añadir más detalle. Al registrar un resultado aceptado, conserva receta, recursos
necesarios, comandos y una referencia revisada. Si la mejora es reutilizable,
ponla en la guía, configuración u operación pertinente y añade una prueba; no
guardes solo el PNG. Nunca registres un estudio rechazado como arte aprobado.

## Estudios de técnicas

Usa el [catálogo de técnicas profesionales](tecnicas-pixel-art.md) para elegir
una prueba según el problema visual. Si la textura parece ruido, añade
`--clusters` a la vista previa antes de pintar o borrar puntos. Reubica solo
los que no ayudan a describir material, forma o un reflejo.

### Protección de muestras publicadas

La [suite de referencias visuales](../tests/fixtures/visual-baselines/README.md)
vuelve a exportar la pluma, la runa en su muro y la cascada. Si un cambio
del motor mueve o recolorea un píxel, el informe señala el cuadro y las
coordenadas; también revisa el ritmo del GIF. Una prueba verde confirma
que la muestra no cambió, no que otro dibujo esté aprobado.

Para proteger una exportación tuya, guarda una referencia aprobada y compara
la nueva salida sin tocarla:

```sh
pixelai visual-check nueva.png --against referencia.png --json
pixelai visual-check nuevo.gif --against referencia.gif --json --sheet /tmp/diferencias.png
```

El programa sale con código 1 si detecta un cambio; para un GIF compara los
cuadros decodificados, sus duraciones y la repetición. Solo admite PNG de un
cuadro y GIF. Añade `--sheet` para ver referencia, salida nueva y mapa
alineados a 1× y con zoom entero (hasta 4×, sin suavizado). Coral indica
píxeles retirados, cian añadidos y amarillo cambios de color o alfa. Si hay
varios cuadros afectados, muestra el que tiene más cambios (el primero en
caso de empate); el informe conserva los demás. Si solo cambió el tiempo
o no coinciden los tamaños, no dibuja un mapa. La lámina es un archivo
nuevo: usa una ruta libre y revisa el resultado antes de editar. No regeneres la referencia para volver verde una prueba ni confundas una
coincidencia exacta con la revisión artística de un sprite nuevo.

Para vigilar un detalle sin exigir que el resto del sprite sea idéntico,
añade `--region X Y W H`. Usa coordenadas nativas, con origen en (0,0) en
la esquina superior izquierda. La lámina se recorta y el informe conserva
las coordenadas del lienzo; tamaños, formato, cuadros y tiempos siguen
comprobándose de forma global. Por ejemplo, para proteger la espuma de
la cascada al ajustar la roca:

```sh
pixelai visual-check /tmp/cascada-nueva.gif --against samples/cascada/cascada.gif \
  --region 10 24 13 9 --sheet /tmp/espuma.png
```

Una coincidencia regional no certifica el resto del dibujo. Quita
`--region` para comprobar el lienzo entero.
