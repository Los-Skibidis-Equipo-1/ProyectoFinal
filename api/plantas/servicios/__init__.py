"""Casos de uso de la API (B10): registrar, iniciar sesión, cuidar plantas.

Cada servicio junta varias piezas de las capas de abajo (dominio, seguridad y
datos) para hacer una cosa completa. No saben nada de HTTP: reciben datos y
lanzan las excepciones de ``plantas.dominio.excepciones``. La capa web
(``plantas.web``) las convierte en respuestas.
"""
