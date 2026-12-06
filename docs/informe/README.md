# Reporte técnico del proyecto (T1)

Equipo 01 «Los Skibidis». Los lineamientos (sección IX, punto b) piden un documento técnico con **un apartado por materia** (presentación, introducción, contenido, conclusiones y bibliografía) y **un apartado de uso de IA** que resuma qué se usó, qué funcionó, qué falló y cómo se verificó.

## Estado de cada apartado

| Archivo | Materia o apartado | Quién lo escribe y firma | Estado |
|---|---|---|---|
| [`datos.md`](datos.md) | Ingeniería de Datos I | Alexa | Esqueleto vacío |
| [`python.md`](python.md) | Programación Python | Andrea | **Borrador de la IA.** Andrea debe leerlo, corregirlo y reescribir las conclusiones con sus palabras |
| [`moviles.md`](moviles.md) | Programación de Dispositivos Móviles | Chris | Esqueleto vacío |
| [`seguridad.md`](seguridad.md) | Seguridad en Sistemas de Cómputo I | Andrea (aplicación, riesgos, marco legal, hackeo ético) y Chris (infraestructura) | **Borrador de la IA** de la parte de Andrea; la parte de Chris está como lista de hechos del repositorio para que la escriba él |
| [`uso-de-ia.md`](uso-de-ia.md) | Uso de IA | Los tres | **Borrador de la IA** con lo que consta en la bitácora; cada quien debe agregar lo que falte de lo suyo |

## Reglas que este reporte debe cumplir

- Los lineamientos (V, 5.2) **no permiten** redactar con IA las conclusiones ni el marco legal **sin revisión**. Por eso cada borrador dice quién debe revisarlo, y las conclusiones están marcadas hasta que su autor/a las reescriba o las apruebe.
- Todo lo que se afirma aquí tiene que poder comprobarse en el repositorio. Cada afirmación lleva el archivo donde se ve. Lo que **no** se hizo o **no** se probó está escrito como tal.
- Cada integrante debe poder explicar **su** apartado sin IA en la defensa.

## Cómo se entrega

Los apartados están en Markdown para que pasen por pull request y queden en el historial. El documento final es la unión de estos cinco archivos, en este orden: presentación general (abajo), Datos, Python, Móviles, Seguridad y Uso de IA. Quién lo junta y en qué formato (PDF o Word) lo deciden entre los tres; en VS Code se puede exportar con la extensión «Markdown PDF», o abrir cada archivo y pegarlo en Word.

## Presentación general del proyecto

Sistema casero de cuidado de plantas. Cada persona registra sus plantas; sensores de humedad mandan lecturas; el sistema avisa cuándo regar. Los datos de las personas se reparten en tres nodos por región (Norte, Centro y Sur) con réplica; las lecturas de los sensores viven en MongoDB, una por región; una API en Python (FastAPI) conecta todo; una app de Flutter (Android, Windows y web) la usa; una máquina virtual de Azure sirve la API por HTTPS y es el centro de una VPN WireGuard con la que se conectan las computadoras del equipo.

| Persona | Componente | Materia principal |
|---|---|---|
| Alexa Yalee Sánchez Tejeda | Base de datos: esquema, fragmentación y réplica, MongoDB, datos sintéticos | Ingeniería de Datos I |
| Andrea Guadalupe Pérez Jiménez | API en Python, análisis con pandas, roles, criptografía, hackeo ético, riesgos y marco legal | Programación Python y Seguridad |
| Christopher Orlando Jáuregui Rangel | App en Flutter, VPN, SSH, firewall, detección de intrusos, integración continua | Dispositivos Móviles y Seguridad |

La arquitectura, las decisiones con sus alternativas y los datos medidos están en `docs/registro-decisiones.md`; la guía para levantar todo, en `README.md` y `docs/despliegue.md`.
