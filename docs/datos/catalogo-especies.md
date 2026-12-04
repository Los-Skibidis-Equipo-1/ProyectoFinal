# A20 · Catálogo de especies con fuente

Responsable: Alexa Yalee Sánchez Tejeda · Issue #20
IA: generado y revisado (Claude). Ver `docs/bitacora-ia.md`.

El catálogo tiene **38 especies** comunes en casas y oficinas de México. Cada dato sale de una fuente universitaria o de una regla del equipo escrita aquí, y cada especie guarda en la columna `fuente` la fila exacta de la que salió. Se carga con `db/11_catalogo_especies.sql`, solo en el nodo escritor de las tablas globales, y llega a los otros nodos por la replicación de A11.

## Fuentes

| Dato | Fuente |
|---|---|
| Luz, riego, humedad del aire y temperatura mínima nocturna de cada especie | Streich, A. M. (2007). *Guide to Selecting Houseplants* (G837). University of Nebraska–Lincoln Extension. [Enlace](https://extensionpubs.unl.edu/publication/g837/na/pdf/view) |
| Temperatura máxima (24 °C): límite superior del rango diurno ideal de 18–24 °C | DelPrince, J. M. *Care and Selection of Indoor Plants* (P1012). Mississippi State University Extension. [Enlace](https://extension.msstate.edu/publications/care-selection-indoor-plants) |

Los códigos de G837 se copian sin cambios en `db/datos/especies_g837.csv`. Así cualquiera puede comparar el CSV con la tabla de la guía.

## Regla del equipo para convertir los códigos

La guía no da porcentajes de humedad del suelo ni días de riego: da categorías. Esta conversión **es una decisión del equipo, no un dato de la fuente**, y se revisa con los datos reales de los sensores.

| Código de agua en G837 | Qué dice la guía | Humedad ideal del suelo | Riego cada |
|---|---|---|---|
| D | Dejar secar por completo entre riegos | 10–30 % | 14 días |
| I | Regar cuando la tierra se sienta seca al tacto | 30–50 % | 7 días |
| M | Mantener uniformemente húmedo, sin saturar | 50–70 % | 3 días |

- **Luz:** L (lejos de la ventana) → `sombra`; M (luz brillante sin sol directo) → `indirecta`; H (junto a una ventana soleada) → `directa`.
- **Combinaciones (I-M, L-M, M-H):** se usa el **primer** código, el más seco o el de menos luz, porque regar de menos es más seguro que de más (P1012: el exceso de riego es la primera causa de muerte de las plantas de interior).
- **Temperatura mínima:** el valor más bajo de la «mínima nocturna» de G837, convertido de °F a °C.
- **Humedad del aire** (L 25–30 %, M 30–50 %, H más de 50 %, según la leyenda de G837): va en el texto de `cuidados`, porque la tabla `especie` no tiene columna para ella.
- **Nombres científicos:** se usa el nombre aceptado actual cuando la guía trae un sinónimo o una errata. Por ejemplo, *Rhoeo spathacea* → *Tradescantia spathacea*, *Brassaia* → *Schefflera actinophylla*, «Epipremnum aurea» → *Epipremnum aureum*. La fila original queda en `fuente`.
- **Se excluyó** la fila «Boston Fern / Adiantum» de G837, porque mezcla dos plantas distintas: el helecho de Boston es *Nephrolepis* y *Adiantum* es el culantrillo. En su lugar se usa «Sword Fern / Nephrolepis».

## Catálogo

| Especie | Nombre científico | Luz | Humedad del suelo | Riego cada | Mínima nocturna | G837: luz · agua · humedad · °F |
|---|---|---|---|---|---|---|
| Aglaonema | *Aglaonema commutatum* | sombra | 30–50 % | 7 días | 15.6 °C | L · I · L-M · 60-65 |
| Amarilis | *Hippeastrum spp.* | indirecta | 30–50 % | 7 días | 10.0 °C | M-H · I · M · 50-55 |
| Biznaga de barril | *Ferocactus spp.* | sombra | 10–30 % | 14 días | 16.7 °C | L-M · D · L · 62-65 |
| Biznaga de chilitos | *Mammillaria spp.* | directa | 10–30 % | 14 días | 16.7 °C | H · D · L · 62-65 |
| Cactus de Navidad | *Schlumbergera bridgesii* | indirecta | 50–70 % | 3 días | 12.8 °C | M-H · M · M-H · 55-65 |
| Calatea pavo real | *Calathea makoyana* | indirecta | 30–50 % | 7 días | 15.6 °C | M · I · M-H · 60-65 |
| Cheflera | *Schefflera actinophylla* | indirecta | 10–30 % | 14 días | 12.8 °C | M · D · M · 55-65 |
| Ciclamen | *Cyclamen persicum* | directa | 30–50 % | 7 días | 10.0 °C | H · I · H · 50-55 |
| Cola de burro | *Sedum morganianum* | directa | 10–30 % | 14 días | 10.0 °C | H · D · M · 50-60 |
| Croto | *Codiaeum spp.* | directa | 30–50 % | 7 días | 15.6 °C | H · I · H · 60-65 |
| Cuna de Moisés | *Spathiphyllum spp.* | indirecta | 50–70 % | 3 días | 15.6 °C | M-H · M · M · 60-65 |
| Dieffenbachia | *Dieffenbachia spp.* | indirecta | 30–50 % | 7 días | 15.6 °C | M · I · M · 60-65 |
| Dracena | *Dracaena spp.* | sombra | 50–70 % | 3 días | 16.7 °C | L-M · M · M · 62-65 |
| Ficus benjamina | *Ficus benjamina* | indirecta | 10–30 % | 14 días | 16.7 °C | M-H · D · M-H · 62-65 |
| Ficus lira | *Ficus lyrata* | indirecta | 30–50 % | 7 días | 16.7 °C | M-H · I · M · 62-65 |
| Filodendro | *Philodendron spp.* | indirecta | 50–70 % | 3 días | 10.0 °C | M · M · M · 50-55 |
| Helecho espada | *Nephrolepis spp.* | indirecta | 50–70 % | 3 días | 10.0 °C | M · M · M-H · 50-55 |
| Helecho nido de ave | *Asplenium nidus* | sombra | 50–70 % | 3 días | 12.8 °C | L-M · M · M · 55-65 |
| Hiedra | *Hedera helix* | indirecta | 30–50 % | 7 días | 7.2 °C | M-H · I · M · 45-50 |
| Hule | *Ficus elastica* | directa | 30–50 % | 7 días | 16.7 °C | H · I · L-M · 62-65 |
| Kalanchoe | *Kalanchoe spp.* | sombra | 10–30 % | 14 días | 10.0 °C | L-M · D · H · 50-60 |
| Lengua de suegra | *Sansevieria trifasciata* | indirecta | 30–50 % | 7 días | 16.7 °C | M · I-M · M · 62-65 |
| Maguey morado | *Tradescantia spathacea* | indirecta | 30–50 % | 7 días | 10.0 °C | M · I · M · 50-55 |
| Mala madre | *Chlorophytum comosum* | indirecta | 30–50 % | 7 días | 10.0 °C | M · I · M · 50-55 |
| Matalí | *Tradescantia spp.* | indirecta | 30–50 % | 7 días | 10.0 °C | M-H · I · M · 50-60 |
| Nopal | *Opuntia spp.* | directa | 10–30 % | 14 días | 16.7 °C | H · D · L · 62-65 |
| Palma camedor | *Chamaedorea erumpens* | sombra | 50–70 % | 3 días | 16.7 °C | L · M · L · 62-65 |
| Palma kentia | *Howea forsteriana* | indirecta | 30–50 % | 7 días | 10.0 °C | M · I · M · 50-55 |
| Palmera rapis | *Rhapis excelsa* | indirecta | 50–70 % | 3 días | 10.0 °C | M · M · M · 50-55 |
| Pata de elefante | *Beaucarnea recurvata* | directa | 30–50 % | 7 días | 10.0 °C | H · I · M · 50-55 |
| Peperomia | *Peperomia spp.* | indirecta | 50–70 % | 3 días | 15.6 °C | M · M · M · 60-65 |
| Pino de Norfolk | *Araucaria heterophylla* | indirecta | 30–50 % | 7 días | 10.0 °C | M-H · I · M · 50-55 |
| Planta de la oración | *Maranta leuconeura* | indirecta | 50–70 % | 3 días | 16.7 °C | M-H · M · M · 62-65 |
| Planta del dinero (hiedra sueca) | *Plectranthus australis* | indirecta | 30–50 % | 7 días | 10.0 °C | M · I · M · 50-55 |
| Sábila | *Aloe spp.* | directa | 10–30 % | 14 días | 10.0 °C | H · D · M · 50-55 |
| Teléfono (potus) | *Epipremnum aureum* | sombra | 50–70 % | 3 días | 15.6 °C | L-M-H · M · M · 60-65 |
| Violeta africana | *Saintpaulia ionantha* | indirecta | 30–50 % | 7 días | 15.6 °C | M-H · I · H · 60-65 |
| Árbol de jade | *Crassula arborescens* | sombra | 10–30 % | 14 días | 10.0 °C | L-M · D · H · 50-55 |

## Cómo se comprueba

`db/tests/a20_pruebas_catalogo.sql` (10 pruebas) se corre en cualquier nodo y verifica lo siguiente:
- que haya 30 especies o más, todas con fuente y cuidados;
- que cada valor siga la regla de esta página;
- que el ejemplo del nopal y el de la lengua de suegra den lo esperado;
- que el catálogo funcione con `fn_estado_hidratacion` de A5.

En el laboratorio pasa en los 3 nodos, lo que demuestra que el catálogo también se replicó.
