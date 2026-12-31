# Buscador de streamers · LTM Partners

Busca streams **en vivo** de slots/casino en español en Kick, guarda el historial y exporta un CSV para Google Sheets.
Usa solo la [API oficial de Kick](https://docs.kick.com). **Solo lee datos públicos: no envía mensajes a nadie.**

## Instalarlo en Windows (una vez)
1. **Navegador:** instala Python desde https://www.python.org/downloads/ (3.10 o superior). No hay que instalar nada más.
2. **Navegador:** en Kick → Ajustes → Desarrollador, crea una app y copia su Client ID y Client Secret.
3. **PowerShell**, dentro de la carpeta `buscador-streamers`:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
4. **Bloc de notas:** pega cada clave después del `=`, guarda y cierra. El archivo `.env` no se sube a GitHub.

## Usarlo (PowerShell)
```powershell
py buscador.py --limite 10   # prueba con 10 canales
py buscador.py               # búsqueda completa
py buscador.py --exportar    # rehace el CSV sin consultar a Kick
```
Deberías ver "Mediciones nuevas guardadas: …" y la ruta de `datos/streamers.csv`.

**Google Sheets:** Archivo → Importar → Subir → elige `streamers.csv` → "Reemplazar hoja actual".
Si anotas cosas a mano, hazlo en otra pestaña: esta se reemplaza en cada importación.

## Ejecutarlo cada hora
Kick no entrega historial, así que el programa solo conoce lo que mide. Una búsqueda por hora da un promedio mucho mejor que una al día.
En PowerShell, dentro de la carpeta:
```powershell
$a = New-ScheduledTaskAction -Execute (Get-Command py).Source -Argument "buscador.py" -WorkingDirectory (Get-Location).Path
$t = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Buscador LTM" -Action $a -Trigger $t
```
El PC debe estar encendido y con tu sesión iniciada. Para quitarlo: `Unregister-ScheduledTask -TaskName "Buscador LTM"`.

## Reglas
| Regla | Cómo se calcula |
|---|---|
| Candidato | 3 días o más con el **promedio de ese día** entre 50 y 300 viewers |
| Día | El día en que **empezó** el stream, hora de Ciudad de México. Cruzar la medianoche no suma dos días |
| Promedio | Todas las mediciones del canal, redondeado a entero |
| Sin duplicados | Un canal es una fila, aunque cambie de nombre. Dos búsquedas en el mismo tramo de 10 minutos cuentan una vez |
| País probable | El streamer lo dice directamente: bandera, país, gentilicio, ciudad clara o prefijo telefónico. Ej.: "Streamer de Ciudad de México" |
| País posible | Pista débil: moneda ("300K MXN"), casino con versión local ("Stake MX") o nombre del canal terminado en `cl`, `mx`, etc. |
| País por confirmar | Sin evidencia, si menciona varios países o si solo cuenta que está de viaje ahí |
| Telegram | Solo si lo publicó en el título o la descripción. Si se repite en varios canales, se avisa: suele ser del casino |
| Otros contactos | Correos y comandos de su chat (`!ig`, `!wpp`, `!telegram`…) que muestran el contacto al escribirlos |

La moneda sola no prueba el país: en las pruebas apareció un streamer ruso jugando en pesos argentinos. La columna `evidencia_pais` muestra el texto exacto.

**Seguidores:** la API oficial de Kick no los entrega. Hay que mirarlos en el perfil del canal (columna `enlace`).

## Archivos
- `buscador.py`: programa principal
- `kick_api.py`: consultas a Kick
- `historial.py`: base de datos, promedios, candidatos y CSV
- `pais.py`: evidencia de país
- `contactos.py`: Telegram y otros contactos publicados
- `test_buscador.py`: pruebas sin internet (`py -m unittest`)
- `datos/`: historial y CSV. No se sube a GitHub. **Haz una copia de `historial.db`:** si se borra, se pierde el historial
