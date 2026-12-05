import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/formularios/validadores.dart';

void main() {
  group('validarCorreo', () {
    test('acepta un correo normal y con espacios alrededor', () {
      expect(validarCorreo('chris@ejemplo.com'), isNull);
      expect(validarCorreo('  chris@ejemplo.com  '), isNull);
    });

    test('rechaza vacío', () {
      expect(validarCorreo(''), 'Escribe tu correo.');
      expect(validarCorreo('   '), 'Escribe tu correo.');
      expect(validarCorreo(null), 'Escribe tu correo.');
    });

    test('rechaza formatos inválidos', () {
      for (final malo in ['chris', 'chris@', '@ejemplo.com', 'a b@c.com', 'a@b']) {
        expect(validarCorreo(malo), contains('correo válido'), reason: malo);
      }
    });

    test('rechaza más de 254 caracteres', () {
      final largoDeMas = '${'a' * 245}@ejemplo.com';
      expect(validarCorreo(largoDeMas), 'Máximo 254 caracteres.');
    });
  });

  group('validarNombre y validarApellidos', () {
    test('aceptan texto normal con acentos', () {
      expect(validarNombre('José'), isNull);
      expect(validarApellidos('Jáuregui Rangel'), isNull);
    });

    test('rechazan vacío', () {
      expect(validarNombre('  '), 'Escribe tu nombre.');
      expect(validarApellidos(''), 'Escribe tus apellidos.');
    });

    test('respetan el máximo de la API', () {
      expect(validarNombre('a' * 80), isNull);
      expect(validarNombre('a' * 81), 'Máximo 80 caracteres.');
      expect(validarApellidos('a' * 121), 'Máximo 120 caracteres.');
    });

    test('rechazan caracteres de control', () {
      expect(validarNombre('Ana\u0000'), 'Tiene caracteres no permitidos.');
    });
  });

  group('largo', () {
    test('cuenta un emoji como un carácter, igual que Python', () {
      expect(largo('🌱'), 1);
      expect('🌱'.length, 2); // por eso no se usa String.length
    });
  });

  group('validarPasswordNueva', () {
    test('acepta 8 o más caracteres', () {
      expect(validarPasswordNueva('12345678'), isNull);
    });

    test('rechaza vacía, corta y demasiado larga', () {
      expect(validarPasswordNueva(''), 'Escribe una contraseña.');
      expect(
        validarPasswordNueva('1234567'),
        'Debe tener al menos 8 caracteres.',
      );
      expect(validarPasswordNueva('a' * 129), 'Máximo 128 caracteres.');
    });
  });

  group('validarPasswordSesion', () {
    test('no exige el mínimo, solo que no esté vacía', () {
      expect(validarPasswordSesion('123'), isNull);
      expect(validarPasswordSesion(''), 'Escribe tu contraseña.');
    });
  });

  group('validarConfirmacion y validarEstado', () {
    test('la confirmación debe coincidir', () {
      expect(validarConfirmacion('abc12345', 'abc12345'), isNull);
      expect(validarConfirmacion('', 'abc12345'), 'Repite la contraseña.');
      expect(
        validarConfirmacion('otra1234', 'abc12345'),
        'Las contraseñas no coinciden.',
      );
    });

    test('el estado es obligatorio', () {
      expect(validarEstado(null), 'Elige tu estado.');
      expect(validarEstado(1), isNull);
    });
  });
}
