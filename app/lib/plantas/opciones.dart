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
