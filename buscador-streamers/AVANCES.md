# Registro de avances · Buscador de streamers

## 2026-12-31 · Claude Code

**Qué entrega la API (docs.kick.com)**
- `GET /public/v2/livestreams`: canal, viewers, título, etiquetas, idioma, categoría e inicio. Hasta 1000 por página.
- `GET /public/v1/channels`: descripción del canal. Hasta 50 canales por consulta.
- `GET /public/v2/categories`: categorías y sus etiquetas.
- **No entrega** país, historial ni promedio de viewers. El promedio sale de nuestras propias mediciones.
- `/public/v1/livestreams` está obsoleto desde el 23/06/2026: no usarlo.
- La documentación no publica un límite de velocidad. Si Kick responde 429 o 5xx, el programa espera y reintenta.

**Hecho**
- Búsqueda, historial en SQLite, promedio, candidatos, evidencia de país y CSV. Python sin dependencias.

**Prueba real: 10 canales (31/12, 05:21 UTC)**
- 40 streams en vivo en español en "Slots & Casino". Se guardaron 10, todos entre 112 y 257 viewers.
- Al repetir la búsqueda enseguida: 0 mediciones nuevas, sin duplicados.
- 0 candidatos: es lo esperado, hacen falta 3 días.
- Los 10 quedaron "por confirmar". Al revisar los 40 sin guardarlos, 4 tenían evidencia de México.
- 35 de 40 canales no tienen descripción y ninguno usaba etiquetas: el país saldrá casi siempre del título.

**Corregido gracias a la prueba real**
- Buscar por nombre traía videojuegos ("Slots & Daggers", "Casino Simulator"). Ahora se exige la etiqueta `Gambling` de Kick.
- El idioma se filtra en el programa para incluir variantes como `es-MX`.

**Verificado:** 15 pruebas automáticas (`python -m unittest`) y la prueba real, en Linux.

**Sin probar**
- Windows, la tarea programada, la lectura de un `.env` con claves reales y la importación en Google Sheets.
- La regla de 3 días con datos reales: solo se probó con datos simulados.
- Los términos para desarrolladores de Kick no se revisaron (están en kick.com, no en docs.kick.com).

**Pendiente**
- Instalarlo en el PC, dejarlo corriendo cada hora y revisar los candidatos después de 3 días.

**Para quien continúe:** el repo es público. No subir `.env`, `datos/` ni nombres de canales.

## 2026-12-31 · Claude Code (2): lista para México, Colombia, Argentina y Chile

**Pedido:** streamers de slots de esos 4 países, con 1.000 a 2.000 seguidores, su Telegram si lo publican, viewers y algo distintivo.

**Límite encontrado**
- **La API oficial no entrega seguidores**: no aparecen en la especificación, en las guías ni en las respuestas reales. El filtro de 1.000 a 2.000 seguidores no se puede automatizar con ella; hay que mirarlo en cada perfil.
- Lo más cercano es `active_subscribers_count` (suscriptores de pago y regalados) de `/v1/channels`. No es lo mismo.
- La API tampoco entrega los enlaces de redes del perfil. El Telegram solo aparece si está en el título o la descripción.

**Hecho**
- `pais.py`: ahora distingue México, Colombia, Argentina y Chile, en tres niveles: probable, posible y por confirmar.
- La moneda bajó de "probable" a "posible": apareció un streamer ruso jugando en pesos argentinos.
- `contactos.py`: extrae Telegram, correos y comandos del chat. Avisa si un Telegram se repite en varios canales, porque suele ser del casino.
- Lista de 36 canales entregada en privado, revisada a mano. No está en el repo.

**Verificado:** 20 pruebas automáticas y una búsqueda completa real (34 streams guardados, sin repetidos).

**Resultado:** 1 México probable, 3 México posible y 3 Chile posible. Ninguno escribió Colombia ni Argentina. Solo 2 publicaron su Telegram.

**Pendiente:** completar los seguidores mirando cada perfil, y medir en más horarios para encontrar Colombia y Argentina.

## 2026-12-31 · Claude Code (3): lista ampliada

**Hecho**
- Medición de 9 rondas, una cada 5 minutos, de 02:29 a 03:10 de Chile. Aparecieron 8 canales nuevos: la lista pasa de 36 a 44. Se entregó en privado.
- `pais.py`: estar de viaje en un país ya no cuenta como evidencia ("en Uruguay pasando año nuevo").

**Aprendido:** una sola medición engaña. Un canal medido a los 8 minutos de empezar tenía 1 viewer y llegó a 347 en la media hora siguiente. Hay que decidir con varias mediciones.

**Verificado:** 21 pruebas automáticas. Al repasar 243 canales reales con la regla nueva, cambió solo el caso equivocado.

**Pendiente:** completar los seguidores mirando cada perfil y medir en otros horarios. Sigue sin haber evidencia escrita de Colombia ni Argentina.
