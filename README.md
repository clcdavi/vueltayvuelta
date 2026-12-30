# Vuelta y Vuelta

Atendés una parrilla de barrio: los vecinos esperan bajo el toldo con su pedido, vos juntás
cosas iguales sobre las brasas para prepararlo, y la heladera repone mercadería.

Juego web móvil en español argentino. Flask, SQLite y JavaScript puro.

**Estado: Fase 5 de 5.** Juego completo. Anuncios y tienda simulados.

## Correr

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env        # poné tu clave del panel
./arrancar.sh
```

Abrí `http://localhost:5050`. El panel está en `http://localhost:5050/admin`.
Desde el celular, en la misma wifi: arrancá con `HOST=0.0.0.0 ./arrancar.sh` y abrí `http://IP-DE-TU-COMPU:5050`.

| Variable | Para qué | Por defecto |
|---|---|---|
| `PARRILLA_ADMIN_CLAVE` | Clave de `/admin` | sin clave, panel apagado |
| `PORT` | Puerto | `5050` con `arrancar.sh`, `5000` con `app.py` |
| `PARRILLA_PROXY` | `1` si hay un proxy con HTTPS delante | apagado |
| `PARRILLA_DB` | Archivo SQLite | `instance/parrilla.db` |

Las dos formas usan el servidor de desarrollo. Para publicar, ver Deploy.
El nombre del juego está en `NOMBRE`, en `juego/config.py`.

## Tests

```bash
.venv/bin/pytest
```

## Reglas

- Tablero de 6 × 7. Dos iguales hacen uno del nivel siguiente. Nivel máximo: 8.
- Arrastrar a una celda vacía mueve; sobre otro distinto, intercambia.
- También se juega tocando origen y destino, o con flechas y Enter.
- Heladera: 100 cargas, +1 cada 6 s. Saca nivel 1; a veces (12 %), nivel 2.
- Siempre hay 3 pedidos. Piden ítems más altos a medida que subís.
- Un ítem de nivel *n* vale 2ⁿ⁻¹ cargas. Cada carga paga $5 y 4 XP.
- XP para pasar del nivel *n* al siguiente: `50 * n^1.5`.

- Cadenas: carnes desde el nivel 1, panadería desde el 2, mate desde el 4.
- Tres misiones por día. Cambian a medianoche de Argentina.
- Premio diario que crece hasta el día 7 y vuelve a empezar. Saltear un día corta la racha.
- 17 logros. Las monedas compran parrillas, paredes y guirnaldas: solo estética.

Todos esos números están en `juego/config.py`.

Las partidas de la Fase 1 se migran solas y conservan las tres cadenas.

## Ranking

- Puntos = XP ganada con pedidos y misiones. Las monedas y la decoración no suman.
- Semana: de lunes 0 h a domingo, hora argentina. Se cierra sola con la primera visita posterior.
- Se entra en un grupo de 30 de la propia liga con el primer punto de la semana.
- Suben 5 y bajan 5. Con menos de 30 es proporcional: sube 1 cada 6 (redondeo para arriba), baja 1 cada 6 (para abajo).
- Empate: gana quien llegó antes.
- Amigos: por código o enlace. La amistad es mutua; cualquiera la corta.

## Anti-trampa

- El servidor sortea, valida cada jugada y calcula los puntos.
- Más de 150 jugadas en 10 s se rechazan (429).
- Los apodos ofensivos más comunes no se aceptan. La lista está en `config.py`.
- No impide que alguien juegue con varias cuentas de invitado o con un programa lento.

## Métricas

Tabla `events`: `user_id, session_id, tipo, datos (JSON), fecha`.

| Tipo | Datos |
|---|---|
| `instalacion` | origen, dispositivo |
| `sesion_inicio` / `sesion_fin` | dispositivo, origen, instalada / duración en segundos |
| `fusion` | item resultante |
| `pedido`, `mision` | monedas y XP / tipo y monedas |
| `nivel` | nivel alcanzado |
| `compra` | producto, moneda, monto |
| `compartir` | canal |
| `error` | mensaje, lugar |
| `anuncio_ofrecido` / `anuncio_visto` | motivo: `llenar` o `duplicar` |

- El servidor registra todo salvo compartir, anuncio ofrecido y errores de pantalla.
- `instalacion` = primera visita, no app agregada al inicio.
- La sesión termina tras 30 minutos sin jugar. Su duración llega hasta el último uso.
- Retención D1/D7/D30: jugó exactamente ese día. Cuenta días terminados del período elegido.
- Origen: `?utm_source=`, enlace de amigo, sitio de procedencia o `directo`.
- Ingresos suma solo compras en pesos (`moneda: ars`).
- No se guardan IP, navegador completo ni apodo.
- Quienes jugaban antes de la Fase 4 figuran con origen "sin dato".

Panel: cinco claves erradas en 5 minutos bloquean esa conexión. La entrada dura 12 horas;
cambiar la clave cierra todas. Detrás de un proxy, poné `PARRILLA_PROXY=1` para que cuente la IP real.

## Anuncios y tienda (simulados)

- Llenar la heladera: aparece con 20 cargas o menos. 3 por día.
- Duplicar premio: tras cobrar misión, racha o logro. 5 por día. Duplica monedas, nunca XP.
- El servidor da un boleto por anuncio, controla los 5 segundos y paga una sola vez.
- Quitar anuncios: mismos premios y mismo tope, sin mirar.
- Pase: 30 días de premio diario doble en monedas, más dos decoraciones que quedan.
- Ninguna compra da XP ni cargas. Los anuncios de heladera sí permiten jugar más, igual para todos.

Para pasar a reales se cambian dos archivos: `juego/proveedores.py` (servidor) y
`static/js/anuncio.js` (pantalla). Un cobro real debe entregar el producto recién con la
confirmación del medio de pago, y la CSP de `app.py` debe admitir los dominios del proveedor.

## Instalar en el celular

Requiere HTTPS (o `localhost`). Android y Chrome: tocar "Lo de…" y después "Instalar en el teléfono".
iPhone: Compartir, Agregar a inicio. Sin señal abre la pantalla y reintenta; para jugar hace falta conexión.
En iPhone la app instalada puede no compartir la cookie con Safari y arrancar otra partida.

## Deploy

Con Docker y un túnel de Cloudflare. No hace falta abrir puertos.

1. Cloudflare Zero Trust, Networks, Tunnels: crear un túnel y copiar su token.
2. En ese túnel, agregar la ruta: tu subdominio hacia `http://juego:8000`.
3. En el servidor:

```bash
git clone https://github.com/clcdavi/vueltayvuelta.git && cd vueltayvuelta
cp .env.example .env && nano .env      # clave del panel y token del túnel
docker compose up -d --build
docker compose ps                      # juego debe decir healthy
```

Actualizar: `git pull && docker compose up -d --build`.

Con otro proxy HTTPS delante: `gunicorn --workers 1 --threads 8 --bind 127.0.0.1:8000 "app:create_app()"`.

- `PARRILLA_PROXY=1` solo si el puerto no se ve desde afuera: confía en lo que dice el proxy.
- Elegí bien el dominio: mudarlo después deja a cada jugador sin su partida.
- Un solo proceso y disco persistente. No sirve un hosting que borre archivos al reiniciar.
- `/salud` responde `ok`.
- Respaldo diario en el volumen, se guardan 14. Bajarlos: `docker compose cp juego:/datos/respaldos .`. Conviene copiarlos fuera del servidor.
- Tope: 60 partidas nuevas por hora y por conexión.

## Archivos

```
app.py               rutas, sesión de invitado
juego/config.py      balance y catálogo
juego/logica.py      reglas puras, sin red ni base
juego/ranking.py     puntos, ligas, amigos
juego/tienda.py      anuncios con premio y compras
juego/proveedores.py anuncios y cobros simulados, reemplazable
juego/metricas.py    eventos, sesiones, cálculos
juego/admin.py       panel, clave y CSV
juego/base.py        SQLite
juego/google.py      guardar y recuperar partida con Google
static/js/juego.js   pantalla, arrastre, fila de jugadas
static/js/guia.js     guía inicial de Doña Rosa
static/js/libreta.js  premio diario, misiones, logros, decoración
static/js/ranking.js  pantalla de ranking
static/js/dibujos.js los 24 ítems y los clientes, en SVG
static/js/sonido.js  sonidos sintetizados y vibración
static/js/anuncio.js  anuncio simulado, reemplazable
static/js/instalar.js instalación
static/js/cuenta.js   ofrecer, recuperar y elegir partida
templates/sw.js       copia para abrir sin señal
static/js/metricas.js origen, salida, errores
static/js/admin.js   gráficos del panel
tests/               lógica y API
```

## Cómo viajan las jugadas

El navegador muestra la jugada al instante y la manda en fila. El servidor
sortea, valida y guarda; el cliente nunca envía monedas, XP ni resultados.
Al mover, manda qué cree que hay en cada celda: si no coincide, el servidor
rechaza (409) y el navegador vuelve a pedir el estado.

El invitado se identifica con una cookie HttpOnly. La base guarda solo su hash.
Borrar las cookies pierde la partida, salvo que la haya guardado con Google.

## Guardar con Google

Opcional. Se pide solo `openid`: Google no manda mail, nombre ni foto. La base
guarda una huella (SHA-256) del identificador. Sin `GOOGLE_CLIENTE` y
`GOOGLE_SECRETO` en `.env`, el botón no aparece.

- Credencial: [Google Auth Platform](https://console.cloud.google.com/auth/clients), tipo aplicación web.
- Dirección de regreso: `https://TU-DOMINIO/google/volver`.
- Si la cuenta ya tiene otra partida, el jugador elige cuál sigue.
- No cambiar de proyecto de Google: el identificador se compara entre entradas.

## Límites conocidos

- iPhone no permite vibración desde la web.

Fuentes: Sansita Swashed y Archivo (Omnibus-Type), licencia OFL en `static/fonts`.
