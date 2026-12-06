import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/ui/comunes/vista_carga.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/plantas/estado_planta.dart';
import 'package:plantas_app/ui/rutas.dart';
import 'package:plantas_app/ui/tema.dart';

/// Resumen del jardín: saludo, cuántas plantas están críticas, en atención o
/// bien, cuáles necesitan algo ya, las alertas pendientes y un consejo.
///
/// Todo se calcula en la app con los datos que ya trajo el
/// [ControladorPlantas] (y con `estadoDePlanta`, la misma regla que pinta la
/// lista), así que no hace falta pedirle nada nuevo a la API.
class PantallaInicio extends StatelessWidget {
  const PantallaInicio({super.key});

  @override
  Widget build(BuildContext context) {
    final plantas = AlcancePlantas.de(context);
    final sesion = AlcanceSesion.de(context);
    final ahora = DateTime.now();

    return Scaffold(
      appBar: AppBar(title: const Text('Inicio')),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 900),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
            children: [
              _Saludo(nombre: _nombreCorto(sesion), ahora: ahora),
              const SizedBox(height: 16),
              VistaCarga(
                cargando: plantas.cargando,
                cargado: plantas.cargado,
                error: plantas.error,
                onReintentar: plantas.cargar,
                child: _Resumen(plantas: plantas, ahora: ahora),
              ),
              const SizedBox(height: 16),
              _Consejo(ahora: ahora),
            ],
          ),
        ),
      ),
    );
  }
}

/// El nombre que manda la API o, si no hay, lo que va antes de la @.
String? _nombreCorto(ControladorSesion sesion) {
  final nombre = sesion.usuario?.nombre?.trim();
  if (nombre != null && nombre.isNotEmpty) return nombre.split(' ').first;
  final correo = sesion.correo;
  if (correo == null || !correo.contains('@')) return null;
  return correo.split('@').first;
}

const _dias = [
  'lunes',
  'martes',
  'miércoles',
  'jueves',
  'viernes',
  'sábado',
  'domingo',
];
const _meses = [
  'enero',
  'febrero',
  'marzo',
  'abril',
  'mayo',
  'junio',
  'julio',
  'agosto',
  'septiembre',
  'octubre',
  'noviembre',
  'diciembre',
];

/// "domingo 6 de diciembre".
String fechaLarga(DateTime fecha) =>
    '${_dias[fecha.weekday - 1]} ${fecha.day} de ${_meses[fecha.month - 1]}';

/// Saludo de la parte de arriba, con el degradado verde de la marca.
class _Saludo extends StatelessWidget {
  const _Saludo({required this.nombre, required this.ahora});

  final String? nombre;
  final DateTime ahora;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final hora = ahora.hour;
    final saludo = hora < 12
        ? 'Buenos días'
        : hora < 19
        ? 'Buenas tardes'
        : 'Buenas noches';

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [PaletaJardin.hoja, PaletaJardin.salvia],
        ),
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  nombre == null ? saludo : '$saludo, $nombre',
                  key: const Key('inicio_saludo'),
                  style: tema.textTheme.headlineSmall?.copyWith(
                    color: Colors.white,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  // Mayúscula inicial: "Domingo 6 de diciembre".
                  _conMayuscula(fechaLarga(ahora)),
                  style: tema.textTheme.bodyMedium?.copyWith(
                    color: Colors.white.withValues(alpha: 0.85),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          Icon(
            Icons.local_florist,
            size: 56,
            color: Colors.white.withValues(alpha: 0.9),
          ),
        ],
      ),
    );
  }
}

String _conMayuscula(String texto) =>
    texto.isEmpty ? texto : texto[0].toUpperCase() + texto.substring(1);

/// Contadores, plantas que necesitan algo y alertas pendientes.
class _Resumen extends StatelessWidget {
  const _Resumen({required this.plantas, required this.ahora});

  final ControladorPlantas plantas;
  final DateTime ahora;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final estados = ColoresEstado.de(context);

    if (plantas.plantas.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              Icon(
                Icons.yard_outlined,
                size: 48,
                color: tema.colorScheme.primary,
              ),
              const SizedBox(height: 12),
              const Text(
                'Todavía no tienes plantas. Agrega la primera para ver aquí '
                'cómo están.',
                key: Key('inicio_sin_plantas'),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 16),
              FilledButton.icon(
                key: const Key('inicio_agregar'),
                onPressed: () => context.go(Rutas.nuevaPlanta),
                icon: const Icon(Icons.add),
                label: const Text('Agregar planta'),
              ),
            ],
          ),
        ),
      );
    }

    // Estado de cada planta, de la más urgente a la menos.
    final conEstado = [
      for (final planta in plantas.plantas)
        (
          planta: planta,
          estado: estadoDePlanta(
            planta,
            plantas.especie(planta.especieId),
            ahora,
          ),
        ),
    ]..sort((a, b) => b.estado.nivel.index.compareTo(a.estado.nivel.index));

    int cuantas(NivelEstado nivel) =>
        conEstado.where((p) => p.estado.nivel == nivel).length;
    final criticas = cuantas(NivelEstado.critico);
    final atencion = cuantas(NivelEstado.atencion);
    final bien = cuantas(NivelEstado.optimo);
    final necesitan = criticas + atencion;

    final nivelGeneral = criticas > 0
        ? NivelEstado.critico
        : atencion > 0
        ? NivelEstado.atencion
        : NivelEstado.optimo;
    final colorGeneral = estados.paraNivel(nivelGeneral);
    final titular = necesitan == 0
        ? 'Todas tus plantas están bien'
        : necesitan == 1
        ? '1 planta necesita atención'
        : '$necesitan plantas necesitan atención';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Titular con el color del peor estado.
        Container(
          key: const Key('inicio_resumen'),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          decoration: BoxDecoration(
            color: colorGeneral.fondo,
            borderRadius: BorderRadius.circular(16),
          ),
          child: Row(
            children: [
              Icon(
                necesitan == 0
                    ? Icons.check_circle
                    : Icons.notification_important,
                color: colorGeneral.texto,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  titular,
                  style: tema.textTheme.titleMedium?.copyWith(
                    color: colorGeneral.texto,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        // Tres contadores. Row con Expanded: caben en un teléfono de 360 px.
        Row(
          children: [
            Expanded(
              child: _Contador(
                key: const Key('inicio_criticas'),
                numero: criticas,
                texto: 'Críticas',
                icono: Icons.priority_high,
                colores: estados.paraNivel(NivelEstado.critico),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: _Contador(
                key: const Key('inicio_atencion'),
                numero: atencion,
                texto: 'Atención',
                icono: Icons.schedule,
                colores: estados.paraNivel(NivelEstado.atencion),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: _Contador(
                key: const Key('inicio_bien'),
                numero: bien,
                texto: 'Bien',
                icono: Icons.eco,
                colores: estados.paraNivel(NivelEstado.optimo),
              ),
            ),
          ],
        ),
        if (necesitan > 0) ...[
          const SizedBox(height: 20),
          Text('Necesitan atención', style: tema.textTheme.titleMedium),
          const SizedBox(height: 8),
          for (final p in conEstado.where(
            (p) => p.estado.nivel != NivelEstado.optimo,
          ))
            _FilaUrgente(
              planta: p.planta,
              nivel: p.estado.nivel,
              motivo: p.estado.motivo,
            ),
        ],
        const SizedBox(height: 12),
        _TarjetaAlertas(pendientes: plantas.alertasPendientes),
        const SizedBox(height: 12),
        // Accesos rápidos. Wrap: en pantallas angostas se acomodan en dos
        // renglones en lugar de desbordar.
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            FilledButton.tonalIcon(
              key: const Key('inicio_ir_agregar'),
              onPressed: () => context.go(Rutas.nuevaPlanta),
              icon: const Icon(Icons.add),
              label: const Text('Agregar planta'),
            ),
            FilledButton.tonalIcon(
              key: const Key('inicio_ir_escanear'),
              onPressed: () => context.go(Rutas.escanear),
              icon: const Icon(Icons.qr_code_scanner),
              label: const Text('Escanear etiqueta'),
            ),
          ],
        ),
      ],
    );
  }
}

class _Contador extends StatelessWidget {
  const _Contador({
    super.key,
    required this.numero,
    required this.texto,
    required this.icono,
    required this.colores,
  });

  final int numero;
  final String texto;
  final IconData icono;
  final ColoresNivel colores;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Semantics(
      label: '$numero $texto',
      excludeSemantics: true,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 8),
        decoration: BoxDecoration(
          color: colores.fondo,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          children: [
            Icon(icono, color: colores.color),
            const SizedBox(height: 4),
            Text(
              '$numero',
              style: tema.textTheme.headlineMedium?.copyWith(
                color: colores.texto,
                fontWeight: FontWeight.w700,
              ),
            ),
            Text(
              texto,
              style: tema.textTheme.bodySmall?.copyWith(color: colores.texto),
            ),
          ],
        ),
      ),
    );
  }
}

/// Una planta que necesita algo: su color, su nombre y el motivo.
class _FilaUrgente extends StatelessWidget {
  const _FilaUrgente({
    required this.planta,
    required this.nivel,
    required this.motivo,
  });

  final Planta planta;
  final NivelEstado nivel;
  final String motivo;

  @override
  Widget build(BuildContext context) {
    final colores = ColoresEstado.de(context).paraNivel(nivel);
    return Card(
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: colores.color, width: 2),
      ),
      child: ListTile(
        key: Key('inicio_urgente_${planta.id}'),
        leading: CircleAvatar(
          backgroundColor: colores.fondo,
          child: Icon(
            nivel == NivelEstado.critico ? Icons.priority_high : Icons.schedule,
            color: colores.texto,
          ),
        ),
        title: Text(planta.apodo, maxLines: 1, overflow: TextOverflow.ellipsis),
        subtitle: Text(
          motivo,
          style: TextStyle(color: colores.color, fontWeight: FontWeight.w600),
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => context.go(Rutas.detallePlanta(planta.id)),
      ),
    );
  }
}

class _TarjetaAlertas extends StatelessWidget {
  const _TarjetaAlertas({required this.pendientes});

  final int pendientes;

  @override
  Widget build(BuildContext context) {
    final colores = ColoresEstado.de(context);
    final hay = pendientes > 0;
    return Card(
      child: ListTile(
        key: const Key('inicio_alertas'),
        leading: CircleAvatar(
          backgroundColor: hay ? colores.criticoFondo : colores.optimoFondo,
          child: Icon(
            hay ? Icons.notifications_active : Icons.notifications_none,
            color: hay ? colores.criticoTexto : colores.optimoTexto,
          ),
        ),
        title: Text(
          hay
              ? (pendientes == 1
                    ? '1 alerta pendiente'
                    : '$pendientes alertas pendientes')
              : 'Sin alertas pendientes',
        ),
        subtitle: const Text('Avisos de humedad, temperatura y riego'),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => context.go(Rutas.alertas),
      ),
    );
  }
}

/// Un consejo de cuidado distinto cada día.
class _Consejo extends StatelessWidget {
  const _Consejo({required this.ahora});

  final DateTime ahora;

  static const _consejos = [
    'Riega temprano en la mañana: el agua se evapora menos y las hojas se '
        'secan antes de la noche.',
    'Antes de regar, mete un dedo 2 cm en la tierra: si sale húmedo, '
        'espera un día más.',
    'Gira tus macetas un cuarto de vuelta cada semana para que crezcan '
        'parejas hacia la luz.',
    'Las hojas amarillas y la tierra siempre mojada suelen ser exceso de '
        'riego, no falta.',
    'Limpia el polvo de las hojas con un paño húmedo: así respiran y '
        'aprovechan mejor la luz.',
    'Usa macetas con agujeros en la base: el agua que sobra debe poder salir.',
    'En invierno casi todas las plantas necesitan menos agua: crecen más '
        'despacio.',
    'Agrupa plantas que piden la misma humedad: se ayudan entre ellas.',
  ];

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final diaDelAnio = ahora.difference(DateTime(ahora.year)).inDays;
    final consejo = _consejos[diaDelAnio % _consejos.length];
    return Card(
      color: tema.colorScheme.tertiaryContainer,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.lightbulb_outline,
              color: tema.colorScheme.onTertiaryContainer,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Consejo del día',
                    style: tema.textTheme.titleSmall?.copyWith(
                      color: tema.colorScheme.onTertiaryContainer,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    consejo,
                    key: const Key('inicio_consejo'),
                    style: TextStyle(
                      color: tema.colorScheme.onTertiaryContainer,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
