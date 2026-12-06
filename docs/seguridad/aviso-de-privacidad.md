# Aviso de privacidad (B20)

Responsable del documento: Andrea Guadalupe Pérez Jiménez · Issue #40 · Borrador generado con IA, revisado y aprobado por el equipo. Ver `docs/bitacora-ia.md`.

Este aviso se escribe como si el equipo operara el sistema de verdad, porque así lo exige el ejercicio. Lo que no se sabe se marca como **PENDIENTE** y no se inventa. Los datos de cada campo salen de la sección 6 de `docs/datos/requerimientos.md`.

## Cómo está organizado

La ley (art. 15 y 16) pide un aviso **integral** (todo) y uno **simplificado** (lo esencial, con un lugar donde consultar el integral). Aquí van los dos: el simplificado es lo que la app debe mostrar al registrarse, y el integral es lo de abajo.

## Aviso simplificado (lo que se muestra en la pantalla de registro)

> **Quién trata tus datos:** Equipo 01 «Los Skibidis», proyecto académico de la Universidad Autónoma de Aguascalientes. Contacto para tus derechos: al388527@edu.uaa.mx
> 
>
> **Qué datos recogemos:** nombre, apellidos, correo, contraseña (solo guardamos una huella de ella), estado donde vives, y los datos de tus plantas y cuidados. Las notas que escribas en tus cuidados pueden contener lo que tú decidas poner: **no escribas datos de salud, creencias ni otros datos íntimos**. También guardamos tu dirección IP y tu identificador de cuenta en un registro de seguridad.
>
> **Para qué:** crear tu cuenta, mostrarte tus plantas, cuidados y alertas, proteger el sistema de abusos y calcular estadísticas internas sin identificarte. No usamos tus datos para publicidad ni los compartimos con nadie más.
>
> **Tus derechos:** puedes pedir ver, corregir o cancelar tus datos, u oponerte a su uso.
>
> **Aviso completo:** se muestra desde la pantalla de registro de la app (con un enlace) y está publicado en el repositorio del proyecto, en `docs/seguridad/aviso-de-privacidad.md`.

## Aviso integral

### 1. Identidad y domicilio de quien trata los datos

Equipo 01 «Los Skibidis»: Andrea Guadalupe Pérez Jiménez, Alexa Yalee Sánchez Tejeda y Christopher Orlando Jauregui Rangle. Proyecto integrador del 7.º semestre de Ingeniería en Sistemas Computacionales, UAA. Domicilio: Universidad Autónoma de Aguascalientes, Av. Universidad 940, Ciudad Universitaria, Aguascalientes, Aguascalientes. Correo de contacto: al388527@edu.uaa.mx.

### 2. Datos personales que se tratan

| Dato | Cuándo se pide o se genera |
|---|---|
| Nombre y apellidos | Al registrarte |
| Correo | Al registrarte |
| Contraseña | Al registrarte. **No la guardamos**: solo una huella irreversible (scrypt con sal) |
| Estado de la república | Al registrarte (sirve para elegir el servidor que guarda tu información) |
| Tipo de espacio y descripción de la ubicación de cada planta | Cuando das de alta una planta (texto corto; **no pongas tu dirección**) |
| Cuidados (fecha, hora y notas) | Cuando registras un riego u otro cuidado |
| Lecturas de sensores de humedad (fecha, hora y valor) | Si tienes un sensor asociado a una planta |
| Dirección IP e identificador de cuenta | Automáticamente, en cada petición, para el registro de seguridad |
| Una huella corta de tu correo | Automáticamente al iniciar sesión o registrarte, para ver si alguien insiste con la misma cuenta sin guardar tu correo |

**Datos personales sensibles:** el sistema **no los pide**. Sin embargo, las notas de cuidados son texto libre y podrías escribir algo íntimo (por ejemplo, de salud o de tus creencias). **No lo hagas.** Las notas se guardan cifradas (B18) para limitar el daño si alguien accediera a la base, pero eso no nos permite tratar datos sensibles: para ellos la ley exige tu consentimiento expreso y por escrito (art. 8), y no lo pedimos porque no los necesitamos.

### 3. Para qué usamos tus datos

Finalidades **necesarias** (sin ellas el servicio no funciona; no requieren que las acepte por separado):

1. Crear y administrar tu cuenta e iniciar tu sesión.
2. Mostrarte tus plantas, cuidados, lecturas y alertas.
3. Calcular recordatorios y alertas de riego.
4. Mantener la seguridad del sistema: detectar intentos repetidos de acceso, abusos y fallas (registro de accesos y auditoría).

Finalidad **adicional** (el servicio funciona sin ella): estadísticas internas, es decir, las gráficas de humedad, alertas y especies por región de B16. Se calculan con los datos de plantas, cuidados y alertas, **sin tus notas** y con nombre, apellidos y correo enmascarados (la cuenta que las lee solo ve vistas enmascaradas, `db/06_roles.sql`). No identifican a nadie. Se declara aquí para que no quede oculta.

Finalidades que **no existen**: no usamos tus datos para publicidad ni perfiles comerciales, y no los vendemos ni los cedemos.

### 4. Con quién se comparten

A nadie, salvo quien aloja el servicio por cuenta nuestra: **Microsoft Azure** (máquina virtual donde corre la API y se guarda su registro de accesos). La máquina virtual está en la región **Chile Central**, es decir, **fuera de México** (`docs/red.md`, `docs/evidencias/c21_vm.txt`): tus datos viajan a ese servidor y se guardan allí solo para operar el servicio.

### 5. Cuánto tiempo conservamos tus datos

| Dato | Plazo |
|---|---|
| Datos de tu cuenta, plantas y cuidados | Mientras tengas la cuenta |
| Lecturas de sensores | 90 días (configurable; es el valor por defecto) |
| Registro de accesos (IP, identificador de cuenta, huella de correo) | Hasta que la rotación lo reemplace (5 archivos de 5 MiB); el tiempo real depende del uso |
| Auditoría | Se depura (se borran los datos personales de las copias) al suprimir tu cuenta, con el procedimiento de D-07 |
| Respaldos cifrados | Hasta que el último respaldo que contenga tus datos sea reemplazado: unas 4 semanas: un respaldo por semana y se guardan los últimos 4 (D-07) |

Al cancelar tu cuenta se aplica el procedimiento de **D-07** (`docs/registro-decisiones.md`): primero se bloquean tus datos durante **30 días** (tu cuenta se desactiva y puedes arrepentirte) y después se suprimen.

### 6. Cómo ejercer tus derechos (acceso, rectificación, cancelación y oposición)

Escríbenos a al388527@edu.uaa.mx con tu nombre, el correo de tu cuenta y qué quieres hacer. Te responderemos en un máximo de 20 días hábiles y, si procede, lo haremos efectivo en los 15 días hábiles siguientes (art. 31).

**Hoy la aplicación no tiene una opción para dar de baja la cuenta**: lo haría una persona del equipo con el procedimiento de D-07. Eso debe decirse con claridad hasta que exista la opción en la app.

Si crees que se violaron tus derechos, puedes acudir a la autoridad, que desde 2025 es la **Secretaría Anticorrupción y Buen Gobierno** (sustituyó al INAI).

### 7. Cómo limitar el uso de tus datos

Puedes pedirnos que **dejemos de usar tus datos** para cualquiera de las finalidades que no sean indispensables: hoy no hay ninguna, porque no existen finalidades adicionales (sección 3). Puedes también pedir que **desactivemos tu cuenta** mientras decides si cancelarla.

### 8. Cómo te avisaremos de cambios

Publicaremos la versión nueva en el mismo lugar del aviso y la app mostrará un aviso en el siguiente inicio de sesión. Si el cambio es para usar tus datos con una finalidad distinta, te pediremos tu consentimiento de nuevo.

### 9. Si hubiera una vulneración de seguridad

Si una vulneración afectara de forma significativa tus derechos patrimoniales o morales, te lo informaremos de forma inmediata (art. 19).

### 10. Menores de edad

La ley no trae una regla específica sobre menores (solo las generales de consentimiento). Decidimos que la aplicacion no tiene restricciones de edad al no contar con interaccion entre usuarios, cosa que podria poner en peligro a los menores si fuera el caso. únicamente se pide la supervisión y permiso de un adulto si son meenores de 13 años.

## Qué falta para poder publicarlo

1. Que la app muestre el aviso simplificado en el registro (es trabajo de Chris, en la pantalla de registro de C4) y que enlace al integral.

Ya no queda nada marcado **PENDIENTE** en este aviso: el correo y el domicilio de contacto están en la sección 1 y los artículos citados se confirmaron (tabla siguiente).

## Verificación de los artículos citados

Abrir el PDF oficial de la ley vigente (<https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPDPPP.pdf>) y confirmar:

| Dónde se cita | Qué dice este borrador | Artículo | Confirmado por |
|---|---|---|---|
| Definiciones | Qué es dato personal y qué es dato sensible; qué es bloqueo | 2, fr. III, V y VI | Andrea, 2026-12-06 |
| Consentimiento | Los datos sensibles piden consentimiento expreso y por escrito | 7 y 8 | Andrea, 2026-12-06 |
| Supresión | Los datos se suprimen al cumplirse el fin, previo bloqueo | 10 | Andrea, 2026-12-06 |
| Contenido del aviso | Qué debe llevar el aviso integral y el simplificado | 15 y 16 | Andrea, 2026-12-06 |
| Seguridad y vulneraciones | Avisar a la persona de una vulneración significativa | 18 y 19 | Andrea, 2026-12-06 |
| Cancelación | Primero bloqueo y luego supresión; excepciones | 24 y 25 | Andrea, 2026-12-06 |
| Plazos | 20 días hábiles para contestar y 15 para ejecutar | 31 | Andrea, 2026-12-06 |
| Transferencias | Informar y pedir aceptación si se comparten datos con un tercero | 35 | Andrea, 2026-12-06 |

Los números salieron primero de leer el texto vigente con una herramienta que resume, no del PDF completo. Andrea los confirmó el 2026-12-06 y dijo que están bien; si alguno cambiara con una reforma, se corrige aquí y en la sección 6 de `docs/datos/requerimientos.md`.
