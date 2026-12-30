import { CLIENTES, dibujar } from './dibujos.js';
import * as guia from './guia.js';
import * as libreta from './libreta.js';
import * as ranking from './ranking.js';
import * as anuncio from './anuncio.js';
import * as cuenta from './cuenta.js';
import './instalar.js';
import { contar, entrada } from './metricas.js';
import { pedir } from './red.js';
import { alternar, despertar, estaActivo, sonar } from './sonido.js';

const $ = (id) => document.getElementById(id);
const quieto = matchMedia('(prefers-reduced-motion: reduce)');
const COLORES = ['#ffc42e', '#cf2a2e', '#ffffff', '#a5dac8'];

let reglas, apodo, celdas = [];
let e = null;            // estado visible; el servidor manda
let vence = 0;           // momento de la próxima carga
let elegida = null;      // celda elegida con toque o teclado
let arrastre = null;

// ---------- ítems ----------
const partir = (item) => { const [cadena, n] = item.split(':'); return { cadena, nivel: +n }; };
const nombre = (item) => { const { cadena, nivel } = partir(item); return reglas.cadenas[cadena][nivel - 1]; };
const fusionable = (a, b) => a !== null && a === b && partir(a).nivel < reglas.nivel_max;
function subir(item) { const { cadena, nivel } = partir(item); return `${cadena}:${nivel + 1}`; }

// ---------- dibujo ----------
/** Cambia el texto solo si hace falta: tocar el DOM en medio de un toque pierde el clic. */
function escribir(el, texto) { if (el.textContent !== String(texto)) el.textContent = texto; }

function pintarCelda(i) {
  const b = celdas[i], item = e.tablero[i];
  if (b.dataset.item === (item ?? '')) return;
  b.dataset.item = item ?? '';
  b.innerHTML = item ? `${dibujar(item)}<i>${partir(item).nivel}</i>` : '';
  b.setAttribute('aria-label', item ? `${nombre(item)}, nivel ${partir(item).nivel}` : 'Celda vacía');
}

function animar(i, clase) {
  const b = celdas[i];
  b.classList.remove(clase);
  void b.offsetWidth;
  b.classList.add(clase);
  setTimeout(() => b.classList.remove(clase), 1100);
}

/** Celdas que cubre un pedido, o null si falta algo. Mismo orden que el servidor. */
function cubrir(pedido) {
  const usadas = [];
  for (const item of pedido.items) {
    const i = e.tablero.findIndex((x, n) => x === item && !usadas.includes(n));
    if (i < 0) return null;
    usadas.push(i);
  }
  return usadas;
}

function pintarPedidos() {
  const caja = $('pedidos');
  e.pedidos.forEach((p, lugar) => {
    let b = caja.children[lugar];
    if (!b || b.dataset.id !== String(p.id)) {
      const nueva = document.createElement('button');
      const { nombre: quien, cara } = CLIENTES[p.cliente];
      nueva.type = 'button';
      nueva.className = 'comanda nueva';
      nueva.dataset.id = p.id;
      nueva.innerHTML = `<span class="quien">${cara}<span>${quien}</span></span><span class="papel"><span class="pide">${
        p.items.map((x) => `<span>${dibujar(x)}</span>`).join('')}</span><span class="paga"></span></span>`;
      alTocar(nueva, () => entregar(p.id));
      b ? b.replaceWith(nueva) : caja.append(nueva);
      b = nueva;
    }
    const lista = cubrir(p) !== null;
    b.disabled = false;
    b.classList.toggle('lista', lista);
    escribir(b.querySelector('.paga'), lista ? 'Entregar' : `$${p.monedas}`);
    const cuenta = {};
    [...b.querySelectorAll('.pide > span')].forEach((s, n) => {
      const item = p.items[n];
      cuenta[item] = (cuenta[item] || 0) + 1;
      s.classList.toggle('esta', e.tablero.filter((x) => x === item).length >= cuenta[item]);
    });
    b.setAttribute('aria-label', `${CLIENTES[p.cliente].nombre} pide ${p.items.map(nombre).join(' y ')}. Paga ${p.monedas} monedas.${lista ? ' Entregar.' : ' Tocá para ver cómo se prepara.'}`);
  });
}

function pintar() {
  celdas.forEach((_, i) => pintarCelda(i));
  const pedidos = new Set(e.pedidos.flatMap((p) => p.items));
  celdas.forEach((b, i) => b.classList.toggle('pedida', pedidos.has(e.tablero[i])));
  pintarPedidos();
  escribir($('nivel'), e.nivel);
  $('medalla').setAttribute('aria-label', `Nivel ${e.nivel}`);
  $('aro').style.strokeDasharray = `${(100 * e.xp) / e.xp_meta} 100`;
  escribir($('xp'), `${e.xp} de ${e.xp_meta} XP`);
  escribir($('monedas').lastElementChild, e.monedas.toLocaleString('es-AR'));
  $('monedas').setAttribute('aria-label', `${e.monedas} monedas`);
  escribir($('nombre'), `Lo de ${apodo}`);
  vestir();
  libreta.pintar(e, reglas);
  if (!relojAyuda) escribir($('ayuda'), objetivo());
  pintarHeladera();
}

/** Aplica la decoración elegida. */
function vestir() {
  const { parrilla, pared, guirnalda } = e.puesto;
  if ($('tablero').className !== `p-${parrilla}`) $('tablero').className = `p-${parrilla}`;
  if (document.body.className !== `w-${pared}`) {
    document.body.className = `w-${pared}`;
    const color = getComputedStyle(document.body).getPropertyValue('--esmalte').trim();
    document.querySelector('meta[name=theme-color]').content = color;
  }
  if ($('guirnalda').className !== `g-${guirnalda}`) $('guirnalda').className = `g-${guirnalda}`;
}

let premiosAntes = null;
function avisarPremios() {
  const ahora = libreta.pendientes(e, reglas);
  if (premiosAntes === null ? !e.racha.cobrada && !guia.pendiente() : ahora > premiosAntes) decir('¡Tenés un premio en la libreta!', true);
  premiosAntes = ahora;
}

function pintarHeladera() {
  const llena = e.cargas >= reglas.heladera_max;
  escribir($('cargas'), `${e.cargas}/${reglas.heladera_max}`);
  escribir($('proxima'), llena ? 'llena' : `+1 en ${Math.max(1, Math.ceil((vence - performance.now()) / 1000))} s`);
  $('carga-barra').style.transform = `scaleX(${e.cargas / reglas.heladera_max})`;
  $('heladera').classList.toggle('vacia', e.cargas < 1);
  ofrecerLlenar();
  $('heladera').setAttribute('aria-label', `Sacar de la heladera. Quedan ${e.cargas} cargas.`);
}

/** Con la heladera casi vacía, ofrece llenarla. */
function ofrecerLlenar() {
  const hay = e.cargas <= 20 && e.tienda.quedan.llenar > 0, b = $('llenar');
  if (b.hidden === !hay) return;
  b.hidden = !hay;
  $('mesada').classList.toggle('con-oferta', hay);
  b.classList.toggle('directo', e.tienda.sin_anuncios);
  b.setAttribute('aria-label', e.tienda.sin_anuncios ? 'Llenar la heladera' : 'Mirar un anuncio y llenar la heladera');
  if (hay && !e.tienda.sin_anuncios) contar('anuncio_ofrecido', { motivo: 'llenar' });
}

/** Pide el anuncio, lo muestra y cobra el premio. */
let mirando = false;
function mirar(motivo) {
  if (mirando) return;
  mirando = true;
  enviar('anuncio/pedir', { motivo }, async (r) => {
    try {
      if (!r) return;
      const { boleto, segundos } = r.resultado;
      if (segundos && !await anuncio.mostrar(segundos)) return;
      enviar('anuncio/cobrar', { boleto }, (p) => {
        if (!p) return;
        sonar('entrega');
        decir(motivo === 'llenar' ? '¡Heladera llena!' : `¡$${p.resultado.monedas} más!`, true);
      });
    } finally { mirando = false; }
  });
}

/** Renglón de abajo: qué conviene hacer ahora, contado como en el local. */
function objetivo() {
  if (!e) return '';
  const listo = e.pedidos.find(cubrir);
  const quien = (p) => CLIENTES[p.cliente].nombre;
  if (listo) return `Lo de ${quien(listo)} está listo. Entregalo.`;
  const p = [...e.pedidos].sort((a, b) => a.xp - b.xp)[0];
  return `${quien(p)} espera ${p.items.map((x) => nombre(x).toLowerCase()).join(' y ')}.`;
}
function bajar(item) { const { cadena, nivel } = partir(item); return `${cadena}:${nivel - 1}`; }

/** Cómo se prepara lo primero que falta de un pedido. */
function explicar(pedido) {
  const falta = pedido.items.find((x) => !e.tablero.includes(x)) ?? pedido.items[0];
  decir(partir(falta).nivel === 1 ? `${nombre(falta)}: sale de la heladera.`
    : `${nombre(falta)}: juntá dos de ${nombre(bajar(falta)).toLowerCase()}.`, true);
}

let relojAyuda;
function decir(texto, aviso = false) {
  $('ayuda').textContent = texto;
  $('ayuda').classList.toggle('aviso', aviso);
  clearTimeout(relojAyuda);
  relojAyuda = setTimeout(() => { relojAyuda = null; $('ayuda').classList.remove('aviso'); escribir($('ayuda'), objetivo()); }, 4500);
}

function describir(item) {
  const { nivel } = partir(item);
  decir(nivel < reglas.nivel_max ? `${nombre(item)}. Dos hacen ${nombre(subir(item)).toLowerCase()}.` : `${nombre(item)}. Nivel máximo.`);
}

// ---------- efectos ----------
const centro = (el) => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };

function efecto(clase, x, y, cuadros, dura, armar) {
  const d = document.createElement('div');
  d.className = clase;
  d.style.left = `${x}px`; d.style.top = `${y}px`;
  armar?.(d);
  $('efectos').append(d);
  d.animate(cuadros, { duration: dura, easing: 'cubic-bezier(.2,.7,.4,1)', fill: 'forwards' }).onfinish = () => d.remove();
}

function chispas(i, nivel) {
  if (quieto.matches) return;
  const [x, y] = centro(celdas[i]), n = 6 + nivel * 2;
  for (let k = 0; k < n; k++) {
    const a = (k / n) * 2 * Math.PI + Math.random() * .4, r = 34 + Math.random() * 14 + nivel * 4;
    efecto('chispa', x, y, [
      { transform: `rotate(${a + 2.4}rad) scale(1.1)` },
      { transform: `translate(${Math.cos(a) * r}px, ${Math.sin(a) * r}px) rotate(${a + 2.4}rad) scale(0)` },
    ], 480, (d) => { d.style.background = COLORES[k % COLORES.length]; });
  }
}

function sumar(x, y, texto) {
  efecto('suma', x, y, [{ transform: 'translate(-50%, 0)' }, { transform: 'translate(-50%, 0)', offset: .5 }, { transform: 'translate(-50%, -34px)', opacity: 0 }], 1100, (d) => { d.textContent = texto; });
}

/** Doña Rosa sugiere guardar la partida, una sola vez y sin cortar una jugada. */
let relojCuenta;
function ofrecerCuenta() {
  clearTimeout(relojCuenta);
  if (!e || !cuenta.conviene(e.nivel)) return;
  relojCuenta = setTimeout(() => {
    if (arrastre || enVuelo || document.hidden || document.querySelector('dialog[open]')) return ofrecerCuenta();
    cuenta.ofrecer();
  }, 3500);
}

function festejarNivel(nivel) { ofrecerCuenta(); cartel(`¡Nivel ${nivel}!`, libreta.novedades(nivel, reglas)); }

function avisarLiga({ puesto, resultado, liga }) {
  const titulo = { sube: `¡Subiste a ${liga}!`, baja: `Bajaste a ${liga}`, queda: `Seguís en ${liga}` }[resultado];
  cartel(titulo, `La semana pasada saliste ${puesto}.º en tu grupo.`, resultado === 'sube');
}

function cartel(titulo, nuevo, festejo = true) {
  $('libreta').close();
  $('ranking').close();
  const c = $('subida');
  c.hidden = true; void c.offsetWidth;
  c.textContent = titulo;
  if (nuevo) {
    const s = document.createElement('small');
    s.textContent = nuevo;
    c.append(s);
  }
  c.hidden = false;
  if (festejo) sonar('nivel');
  clearTimeout(relojSubida);
  relojSubida = setTimeout(() => { c.hidden = true; }, 2600);
}

let relojSubida;

// ---------- servidor ----------
// Las jugadas se ven al instante y viajan en fila. Con la fila vacía
// se adopta el estado del servidor; ante un rechazo, se vuelve a pedir.
let fila = Promise.resolve(), enVuelo = 0, desfasado = false, sacando = 0, reintento;

function adoptar(estado) {
  e = estado;
  vence = performance.now() + estado.proxima_carga * 1000;
  if (arrastre && e.tablero[arrastre.desde] !== arrastre.item) soltarArrastre();
  if (elegida !== null && !e.tablero[elegida]) elegir(null);
  pintar();
  avisarPremios();
}

function enviar(ruta, datos, alVolver) {
  enVuelo++;
  fila = fila.then(async () => {
    let r = null;
    try {
      if (desfasado) return;      // lo que sigue partía de un tablero viejo
      r = await pedir(ruta, datos);
    } catch (error) {
      desfasado = true;
      sonar('error');
      decir(error.message, true);
    } finally {
      enVuelo--;
      if (r) {
        if (enVuelo === 0) adoptar(r.estado);
        else {
          const { tablero, cargas, proxima_carga, ...resto } = r.estado;
          Object.assign(e, resto);
        }
      }
      alVolver?.(r);
      if (r && enVuelo > 0) pintar();
      if (desfasado && enVuelo === 0) sincronizar();
    }
  });
}

async function sincronizar() {
  clearTimeout(reintento);
  try {
    const r = await pedir('entrar', entrada);
    if (enVuelo > 0) { desfasado = false; return true; }
    ({ apodo, reglas } = r);
    desfasado = false;
    if (!celdas.length) armarTablero();
    adoptar(r.estado);
    cuenta.actualizar(r.google);
    if (r.aviso_liga) avisarLiga(r.aviso_liga);
    $('juego').setAttribute('aria-busy', 'false');
    if (guia.pendiente() && !document.querySelector('dialog[open]')) guia.abrir(pista, cuenta.sirve());
    ofrecerCuenta();
    return true;
  } catch (error) {
    if (e) decir(error.message, true); else $('xp').textContent = 'Sin conexión. Reintentamos solos.';
    reintento = setTimeout(sincronizar, 3000);
    return false;
  }
}

// ---------- botones de juego ----------
// Tras un arrastre rápido el navegador puede tragarse el próximo clic, así que
// se responde al levantar el dedo. El clic queda para teclado y lectores.
let ultimoToque = -1000;
function alTocar(boton, accion) {
  let puntero = null;
  boton.addEventListener('pointerdown', (ev) => { if (ev.button === 0) puntero = ev.pointerId; });
  boton.addEventListener('pointercancel', () => { puntero = null; });
  boton.addEventListener('pointerup', (ev) => {
    if (puntero !== ev.pointerId) return;
    puntero = null;
    const r = boton.getBoundingClientRect();
    if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) return;
    ultimoToque = ev.timeStamp;
    accion();
  });
  boton.addEventListener('click', (ev) => { if (ev.timeStamp - ultimoToque > 500) accion(); });
}

// ---------- jugadas ----------
function sacar() {
  actividad();
  if (!e) return;
  if (e.cargas < 1) { sonar('error'); return decir('Heladera vacía. Esperá unos segundos.', true); }
  if (e.tablero.filter((x) => x === null).length - sacando < 1) {
    sonar('error');
    return decir('Parrilla llena. Juntá iguales o entregá.', true);
  }
  if (e.cargas === reglas.heladera_max) vence = performance.now() + reglas.heladera_segundos * 1000;
  e.cargas--; sacando++;
  pintarHeladera();
  sonar('heladera');
  enviar('generar', {}, (r) => {
    sacando--;
    if (!r) return;
    const { celda, item } = r.resultado;
    if (e.tablero[celda] === null) e.tablero[celda] = item;
    pintar();
    if (e.tablero[celda] === item) animar(celda, 'aparece');
  });
}

function mover(desde, hasta) {
  const t = e.tablero, a = t[desde], b = t[hasta];
  if (desde === hasta || a === null) return;
  const datos = { desde, hasta, item_desde: a, item_hasta: b };
  if (fusionable(a, b)) {
    t[desde] = null;
    t[hasta] = subir(a);
    const { cadena, nivel } = partir(t[hasta]);
    pintar();
    animar(hasta, 'fundida');
    chispas(hasta, nivel);
    sonar('fusion', cadena, nivel);
    decir(`¡${nombre(t[hasta])}!`);
  } else {
    t[desde] = b; t[hasta] = a;
    pintar();
    sonar('soltar');
  }
  enviar('mover', datos);
}

function entregar(id) {
  actividad();
  const lugar = e.pedidos.findIndex((p) => p.id === id);
  const pedido = e.pedidos[lugar], usadas = pedido && cubrir(pedido);
  if (!pedido) return;
  if (!usadas) return explicar(pedido);
  const boton = $('pedidos').children[lugar], [x, y] = centro(boton);
  usadas.forEach((i) => {
    const [cx, cy] = centro(celdas[i]), dibujo = dibujar(e.tablero[i]);
    if (!quieto.matches) efecto('vuela', cx, cy, [{ transform: 'none' }, { transform: `translate(${x - cx}px, ${y - cy}px) scale(.6)` }], 320, (d) => { d.innerHTML = dibujo; });
    e.tablero[i] = null;
  });
  elegir(null);
  pintar();
  boton.disabled = true;
  sonar('entrega');
  enviar('entregar', { pedido: id }, (r) => {
    if (!r) return;
    sumar(x, y, `+$${r.resultado.monedas}`);
    if (r.resultado.subio_nivel) festejarNivel(r.estado.nivel);
  });
}

libreta.iniciar({
  mirar,
  comprar(producto) {
    enviar('comprar', { producto }, (r) => {
      if (!r) return;
      cartel(`¡${r.resultado.nombre}!`, 'Ya es tuyo.');
    });
  },
  cobrar(ruta, datos) {
    enviar(ruta, datos, (r) => {
      if (!r) return;
      sonar('entrega');
      if (r.resultado.subio_nivel) festejarNivel(r.estado.nivel);
    });
  },
});

ranking.iniciar();

// ---------- toque y teclado ----------
function elegir(i) {
  if (elegida !== null) celdas[elegida].classList.remove('elegida');
  elegida = i;
  if (i !== null) { celdas[i].classList.add('elegida'); describir(e.tablero[i]); }
}

function tocar(i) {
  const item = e.tablero[i];
  if (elegida === i) return elegir(null);
  if (elegida !== null && (item === null || fusionable(e.tablero[elegida], item))) {
    const desde = elegida;
    elegir(null);
    return mover(desde, i);
  }
  elegir(item === null ? null : i);
}

function flechas(ev) {
  const paso = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -reglas.columnas, ArrowDown: reglas.columnas }[ev.key];
  const i = celdas.indexOf(ev.target);
  if (i < 0) return;
  if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); actividad(); return tocar(i); }
  if (!paso) return;
  ev.preventDefault();
  const j = i + paso;
  if (j < 0 || j >= celdas.length) return;
  if (Math.abs(paso) === 1 && Math.floor(i / reglas.columnas) !== Math.floor(j / reglas.columnas)) return;
  celdas[i].tabIndex = -1;
  celdas[j].tabIndex = 0;
  celdas[j].focus();
}

// ---------- arrastre ----------
const UMBRAL = 7;

function celdaEn(x, y) {
  const r = $('tablero').getBoundingClientRect(), borde = 6;
  const col = Math.floor((x - r.left - borde) / ((r.width - 2 * borde) / reglas.columnas));
  const fil = Math.floor((y - r.top - borde) / ((r.height - 2 * borde) / reglas.filas));
  if (col < 0 || fil < 0 || col >= reglas.columnas || fil >= reglas.filas) return null;
  return fil * reglas.columnas + col;
}

function agarrar(ev) {
  if (arrastre || !e || ev.button !== 0) return;
  const i = celdaEn(ev.clientX, ev.clientY);
  if (i === null) return;
  actividad();
  arrastre = { id: ev.pointerId, desde: i, item: e.tablero[i], x: ev.clientX, y: ev.clientY, activo: false, sobre: null, dedo: ev.pointerType === 'touch' };
  try { $('tablero').setPointerCapture(ev.pointerId); } catch { /* puntero ya suelto */ }
}

function arrastrar(ev) {
  const a = arrastre;
  if (!a || ev.pointerId !== a.id || a.item === null) return;
  if (!a.activo) {
    if (Math.hypot(ev.clientX - a.x, ev.clientY - a.y) < UMBRAL) return;
    a.activo = true;
    elegir(null);
    describir(a.item);
    celdas[a.desde].classList.add('origen');
    $('fantasma').innerHTML = dibujar(a.item);
    $('fantasma').hidden = false;
  }
  const lado = $('fantasma').offsetWidth;
  // Con el dedo, el ítem va un poco más arriba para que se vea.
  $('fantasma').style.transform = `translate(${ev.clientX - lado / 2}px, ${ev.clientY - lado / 2 - (a.dedo ? lado * .35 : 0)}px) scale(1.18)`;
  const i = celdaEn(ev.clientX, ev.clientY);
  if (i === a.sobre) return;
  marcar(null);
  a.sobre = i;
  if (i !== null && i !== a.desde) marcar(i, fusionable(a.item, e.tablero[i]));
}

function marcar(i, fusiona) {
  celdas.forEach((c) => c.classList.remove('sobre', 'fusiona'));
  if (i !== null) celdas[i].classList.add(fusiona ? 'fusiona' : 'sobre');
}

function soltarArrastre() {
  if (!arrastre) return;
  celdas[arrastre.desde].classList.remove('origen');
  marcar(null);
  $('fantasma').hidden = true;
  arrastre = null;
}

function soltar(ev) {
  const a = arrastre;
  if (!a || ev.pointerId !== a.id) return;
  const i = celdaEn(ev.clientX, ev.clientY);
  soltarArrastre();
  if (a.activo) { if (i !== null) mover(a.desde, i); } else if (i === a.desde) tocar(i);
}

// ---------- pista ----------
let relojPista;
function actividad() {
  clearTimeout(relojPista);
  relojPista = setTimeout(pista, 7000);
}
function pista() {
  clearTimeout(relojPista);
  relojPista = setTimeout(pista, 7000);
  if (!e || arrastre || e.nivel > 5 || document.hidden) return;
  for (let i = 0; i < e.tablero.length; i++) {
    const j = e.tablero.findIndex((x, n) => n > i && fusionable(e.tablero[i], x));
    if (j > 0) { animar(i, 'pista'); animar(j, 'pista'); return; }
  }
}

// ---------- arranque ----------
function armarTablero() {
  const t = $('tablero');
  for (let f = 0; f < reglas.filas; f++) {
    const fila = document.createElement('div');
    fila.className = 'fila';
    fila.setAttribute('role', 'row');
    for (let c = 0; c < reglas.columnas; c++) {
      const b = document.createElement('div');
      b.className = 'celda';
      b.setAttribute('role', 'gridcell');
      b.tabIndex = celdas.length ? -1 : 0;
      celdas.push(b);
      fila.append(b);
    }
    t.append(fila);
  }
  t.addEventListener('pointerdown', agarrar);
  t.addEventListener('pointermove', arrastrar);
  t.addEventListener('pointerup', soltar);
  t.addEventListener('pointercancel', soltarArrastre);
  t.addEventListener('keydown', flechas);
  t.addEventListener('contextmenu', (ev) => ev.preventDefault());
}

addEventListener('pointerup', despertar);
addEventListener('keydown', despertar);
alTocar($('heladera'), sacar);
alTocar($('llenar'), () => { actividad(); mirar('llenar'); });

const botonSonido = $('sonido');
botonSonido.setAttribute('aria-pressed', estaActivo());
botonSonido.addEventListener('click', () => {
  botonSonido.setAttribute('aria-pressed', alternar());
  sonar('soltar');
});

$('nombre').addEventListener('click', () => {
  if (!e) return;
  $('apodo').value = apodo;
  $('error-apodo').textContent = '';
  $('cambio').showModal();
  $('apodo').select();
});
$('ver-guia').addEventListener('click', () => { $('cambio').close(); guia.abrir(pista); });
cuenta.iniciar({ decir, sonar });
$('cancelar').addEventListener('click', () => $('cambio').close());
$('cambio').querySelector('form').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  try {
    apodo = (await pedir('apodo', { apodo: $('apodo').value })).apodo;
    pintar();
    $('cambio').close();
  } catch (error) { $('error-apodo').textContent = error.message; }
});

setInterval(() => {
  if (!e) return;
  const ahora = performance.now();
  while (e.cargas < reglas.heladera_max && ahora >= vence) { e.cargas++; vence += reglas.heladera_segundos * 1000; }
  pintarHeladera();
}, 250);

document.addEventListener('visibilitychange', () => { if (!document.hidden && enVuelo === 0) sincronizar(); });
window.addEventListener('online', () => { if (enVuelo === 0) sincronizar(); });

sincronizar();
actividad();
