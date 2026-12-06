/// Catálogos fijos que deben coincidir con la base (capa de dominio).
library;

/// Estados de México para el registro: `(estado_id, nombre)`.
///
/// El estado decide la región del usuario (Norte, Centro o Sur) y, por lo
/// tanto, en qué nodo se guardan sus datos (fragmentación por `region_id`).
///
/// Los id siguen la clave del INEGI y deben coincidir con la tabla `estado`
/// de `db/02_datos_base.sql`. Es una lista fija mientras la app no lee el
/// catálogo desde la API.
const estadosMexico = <(int, String)>[
  (1, 'Aguascalientes'),
  (2, 'Baja California'),
  (3, 'Baja California Sur'),
  (4, 'Campeche'),
  (5, 'Coahuila'),
  (6, 'Colima'),
  (7, 'Chiapas'),
  (8, 'Chihuahua'),
  (9, 'Ciudad de México'),
  (10, 'Durango'),
  (11, 'Guanajuato'),
  (12, 'Guerrero'),
  (13, 'Hidalgo'),
  (14, 'Jalisco'),
  (15, 'Estado de México'),
  (16, 'Michoacán'),
  (17, 'Morelos'),
  (18, 'Nayarit'),
  (19, 'Nuevo León'),
  (20, 'Oaxaca'),
  (21, 'Puebla'),
  (22, 'Querétaro'),
  (23, 'Quintana Roo'),
  (24, 'San Luis Potosí'),
  (25, 'Sinaloa'),
  (26, 'Sonora'),
  (27, 'Tabasco'),
  (28, 'Tamaulipas'),
  (29, 'Tlaxcala'),
  (30, 'Veracruz'),
  (31, 'Yucatán'),
  (32, 'Zacatecas'),
];

/// Tipos de espacio: `(valor que se guarda, texto que se muestra)`.
///
/// Son los valores exactos del `CHECK ck_planta_espacio` de la tabla `planta`
/// (`db/01_esquema.sql`, columna `varchar(15)`). Cualquier otro valor lo
/// rechaza la base.
const tiposEspacio = <(String, String)>[
  ('casa', 'Casa'),
  ('departamento', 'Departamento'),
  ('oficina', 'Oficina'),
  ('patio', 'Patio'),
];

/// Texto para mostrar un tipo de espacio. Si llega uno desconocido (por
/// ejemplo, de la API), se muestra tal cual en lugar de fallar.
String etiquetaEspacio(String valor) {
  for (final (clave, etiqueta) in tiposEspacio) {
    if (clave == valor) return etiqueta;
  }
  return valor;
}
