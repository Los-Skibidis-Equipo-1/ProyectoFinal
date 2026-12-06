import 'package:flutter/material.dart';

import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

/// Perfil: datos de la cuenta, un resumen y el cierre de sesión.
///
/// Stateless: no guarda nada propio; todo lo lee de los controladores.
///
/// Adaptativo: en teléfono ocupa todo el ancho; en pantallas anchas se centra
/// con un máximo de 600 px.
class PantallaPerfil extends StatelessWidget {
  const PantallaPerfil({super.key});

  Future<void> _confirmarCierre(BuildContext context) async {
    // La sesión se toma ANTES del await: después de esperar el diálogo, el
    // context podría ya no ser válido.
    final sesion = AlcanceSesion.de(context);
    final confirmar = await showDialog<bool>(
      context: context,
      builder: (contextoDialogo) => AlertDialog(
        title: const Text('¿Cerrar sesión?'),
        content: const Text(
          'Tendrás que volver a iniciar sesión para ver tus plantas.',
        ),
        actions: [
          TextButton(
            key: const Key('cancelar_cerrar_sesion'),
            onPressed: () => Navigator.pop(contextoDialogo, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            key: const Key('confirmar_cerrar_sesion'),
            onPressed: () => Navigator.pop(contextoDialogo, true),
            child: const Text('Cerrar sesión'),
          ),
        ],
      ),
    );
    // Al cerrar la sesión, el router manda a /login solo.
    if (confirmar == true) await sesion.cerrarSesion();
  }

  @override
  Widget build(BuildContext context) {
    final sesion = AlcanceSesion.de(context);
    final plantas = AlcancePlantas.de(context);
    final tema = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Perfil')),
      body: Align(
        alignment: Alignment.topCenter,
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Card(
                  child: ListTile(
                    leading: const CircleAvatar(
                      child: Icon(Icons.account_circle),
                    ),
                    // Si la API mandó el nombre, va como título y el correo
                    // abajo; si no, solo el correo.
                    title: Text(
                      sesion.usuario?.nombre ??
                          sesion.correo ??
                          'Usuario de prueba',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    subtitle: sesion.usuario?.nombre == null
                        ? const Text('Sesión iniciada')
                        : Text(
                            sesion.correo ?? '',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                  ),
                ),
                const SizedBox(height: 8),
                Card(
                  child: Column(
                    children: [
                      ListTile(
                        leading: const Icon(Icons.local_florist_outlined),
                        title: const Text('Plantas registradas'),
                        trailing: Text(
                          '${plantas.plantas.length}',
                          style: tema.textTheme.titleMedium,
                        ),
                      ),
                      ListTile(
                        leading: const Icon(
                          Icons.notifications_active_outlined,
                        ),
                        title: const Text('Alertas pendientes'),
                        trailing: Text(
                          '${plantas.alertasPendientes}',
                          style: tema.textTheme.titleMedium,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                FilledButton.tonalIcon(
                  key: const Key('perfil_cerrar_sesion'),
                  onPressed: () => _confirmarCierre(context),
                  icon: const Icon(Icons.logout),
                  label: const Text('Cerrar sesión'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
