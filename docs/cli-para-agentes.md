# PixelBot desde un agente

Un agente puede consultar la interfaz de la versión instalada antes de ejecutar
comandos. El catálogo se genera desde el mismo parser que valida las llamadas:
no es una lista de opciones mantenida por separado.

```sh
pixelai commands --json
pixelai commands workflow --json
pixelai commands workflow preview --json
pixelai commands --recursive --json
```

Para escoger una operación concreta, consulta su ruta en vez de cargar todo
el catálogo. La respuesta incluye `schema_version`, la versión de PixelBot,
la ruta exacta, el uso, las opciones con aliases y valores permitidos, los
argumentos obligatorios, su aridad y los grupos mutuamente excluyentes.
`repeatable` indica opciones acumulables, como repetir `--keep-open X Y`.
`supports_json_flag` significa que el parser registra esa opción; no indica
que todas las operaciones compartan el mismo esquema de salida. Las reglas
de dominio que se comprueban al ejecutar (por ejemplo, `--outline-check`
requiere un borrador en `--against`) se describen en la ayuda y en las guías.

## Errores y archivos

Las respuestas correctas del catálogo se emiten como JSON en stdout. Una
llamada con `--json` y argumentos inválidos devuelve un JSON en stderr con
`error_code: "invalid_arguments"` y código de salida **2**; por ejemplo,
omitir `--output` en una vista previa. Los fallos de una operación que ya
empezó conservan el contrato de ese comando. En particular, una comparación
de contorno puede devolver un informe y una lámina aun cuando falle el
control. No interpretes un PNG escrito como una aprobación.

Usa un arreglo de argumentos en lugar de un comando de shell concatenado.
Prueba el flujo real con una salida nueva:

```sh
pixelai workflow preview samples/manzana/manzana-v5.json --profile item --cue "tallo corto" --fresh --json -o build/revision-agent.png
```

Abre el PNG indicado por `artifact` a 1×. El informe ordena la construcción
del sprite: silueta, contorno exterior e interior cuando corresponde, y
detalles. El [flujo visual](pixel-art-workflow.md) explica cómo revisar cada
etapa.

## Entregar una revisión a otro agente

Para conservar la lámina y su informe juntos, usa `--bundle` **en lugar de**
`-o` y elige un directorio nuevo:

```sh
pixelai workflow preview samples/revision-de-fallos/llave-contorno.json --against samples/revision-de-fallos/llave-silueta.json --outline-check --require-inner-rim 5 6 --keep-open 14 10 --profile item --mark-changes --bundle build/llave-revision --json
pixelai workflow verify-preview build/llave-revision --json
```

`review.png` es la lámina; `report.json` guarda los cuadros, mapas y avisos
de esa revisión, más el tamaño y SHA-256 del PNG. El informe usa nombres
relativos, así que puedes mover la carpeta completa y verificarla sin las
recetas originales. No incluye la receta, el historial de comandos ni una
copia de los insumos. Si la vista contiene una referencia privada, la lámina
también: revisa su audiencia antes de compartirla.

`verify-preview` verifica que el PNG coincida con el informe. No autentica
al autor ni concede aprobación artística. Si falla el control de contorno,
se guarda igualmente la lámina con un código de salida no cero; puedes
verificar la integridad de ese paquete sin convertir el fallo en aprobado.

## Prueba del ejecutable instalado

Con `pixelai` instalado y en PATH:

```sh
python tests/smoke_agent_cli.py
```

La prueba parte desde un directorio temporal con espacios, descubre el
comando, comprueba un error de sintaxis, genera un PNG real con el motor y verifica un paquete después de moverlo.
La ejecuta también la matriz de GitHub Actions.

La guía de [CLI-Anything](https://github.com/HKUDS/CLI-Anything/blob/34f519533bc175d2fe287ab8316b0dd99bb9cc43/cli-anything-plugin/HARNESS.md)
sirvió como referencia para las respuestas JSON, la documentación para
agentes, los paquetes portátiles de revisión y la prueba del ejecutable instalado. PixelBot conserva su flujo
basado en recetas y no necesita instalar un wrapper ni abrir un REPL.
