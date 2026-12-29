// Libreta: premio diario, misiones, logros y decoración.
import { contar } from './metricas.js';

const $ = (id) => document.getElementById(id);
const CADENA = { carnes: 'carnes', panaderia: 'panadería', mate: 'mate' };
const plata = (n) => `$${n.toLocaleString('es-AR')}`;

let solapa = 'hoy', e, reglas, acciones, dibujado = '', ofrecido = 0;

const lista = (m) => !m.cobrada && m.valor >= m.meta;
const logroListo = (l, estado) => !estado.logros[l.id].cobrado && estado.logros[l.id].valor >= l.meta;

/** Cuántos premios esperan. */
export function pendientes(estado, r) {
  return (estado.racha.cobrada ? 0 : 1) + estado.misiones.lista.filter(lista).length
    + r.logros.filter((l) => logroListo(l, estado)).length;
}

/** Qué se habilita al llegar a un nivel. */
export function novedades(nivel, r) {
  const cadenas = Object.keys(r.nivel_cadena).filter((c) => r.nivel_cadena[c] === nivel);
  const adornos = r.adornos.filter((a) => a.nivel === nivel && a.precio > 0).map((a) => a.nombre);
  const partes = [];
  if (cadenas.length) partes.push(`La heladera suma ${cadenas.map((c) => CADENA[c]).join(' y ')}.`);
  if (adornos.length) partes.push(`Para decorar: ${adornos.join(' y ')}.`);
  return partes.join(' ');
}

function textoMision(m) {
  switch (m.tipo) {
    case 'fusionar': return m.cadena ? `Juntá ${m.meta} pares de ${CADENA[m.cadena]}` : `Juntá ${m.meta} pares`;
    case 'entregar': return `Entregá ${m.meta} pedidos`;
    case 'sacar': return `Sacá ${m.meta} cosas de la heladera`;
    case 'crear': return `Prepará ${m.meta} cosas de nivel ${m.nivel}`;
    default: return `Ganá ${plata(m.meta)} con pedidos`;
  }
}

function textoLogro(l) {
  switch (l.que) {
    case 'fusiones': return l.meta === 1 ? 'Juntá tu primer par' : `Juntá ${l.meta.toLocaleString('es-AR')} pares`;
    case 'pedidos': return l.meta === 1 ? 'Entregá un pedido' : `Entregá ${l.meta} pedidos`;
    case 'nivel': return `Llegá a nivel ${l.meta}`;
    case 'racha': return `Cobrá el premio ${l.meta} días seguidos`;
    case 'descubiertos': return `Prepará las ${l.meta} cosas de la carta`;
    case 'adornos': return `Comprá ${l.meta} adornos`;
    default: return `Prepará ${reglas.cadenas[l.que][l.meta - 1].toLowerCase()}`;
  }
}

function renglon({ titulo, nota, valor, meta, cobrado, clave, monedas, xp }) {
  const premio = cobrado ? '<span class="premio hecho">Cobrado</span>'
    : valor >= meta ? `<button type="button" class="cobrar" data-cobrar="${clave}" aria-label="Cobrar ${plata(monedas)}: ${titulo}">Cobrar ${plata(monedas)}</button>`
      : `<span class="premio">${plata(monedas)}${xp ? `<small>${xp} XP</small>` : ''}</span>`;
  return `<li><div><strong>${titulo}</strong><span class="nota">${nota}</span>${cobrado ? '' : `<div class="avance-barra"><i data-parte="${valor / meta}"></i></div>`}</div>${premio}</li>`;
}

/** Tras cobrar un premio: verlo doble a cambio de un anuncio. */
function duplicar() {
  const { duplicable: n, quedan, sin_anuncios: directo } = e.tienda;
  if (!n || quedan.duplicar < 1) return '';
  return `<div class="oferta"><p><strong>Cobraste ${plata(n)}</strong><span class="nota">${directo ? 'Podés llevarte otro tanto.' : 'Mirá un anuncio y llevate otro tanto.'}</span></p><button type="button" class="cobrar" data-mirar="duplicar">Sumar ${plata(n)}</button></div>`;
}

function hojaHoy() {
  const r = e.racha;
  const sellos = reglas.premios_racha.map((p, i) => {
    const puesto = i < r.lugar || (i === r.lugar && r.cobrada);
    return `<li class="${puesto ? 'puesto' : i === r.lugar ? 'hoy' : ''}" aria-label="Día ${i + 1}: ${plata(p)}${puesto ? ', cobrado' : ''}">${puesto ? '✓' : plata(p)}</li>`;
  }).join('');
  const nota = r.cobrada ? `Llevás ${r.dias} ${r.dias === 1 ? 'día' : 'días'}. Volvé mañana.`
    : r.dias ? `Llevás ${r.dias} ${r.dias === 1 ? 'día' : 'días'}. No cortes la racha.` : 'Volvé cada día. El premio crece.';
  const misiones = e.misiones.lista.map((m) => renglon({
    titulo: textoMision(m), nota: `${m.valor} de ${m.meta}`, valor: m.valor, meta: m.meta,
    cobrado: m.cobrada, clave: `mision:${m.id}`, monedas: m.monedas, xp: m.xp,
  })).join('');
  let sigue = '';
  for (let n = e.nivel + 1; n < e.nivel + 12 && !sigue; n++) {
    const nuevo = novedades(n, reglas);
    if (nuevo) sigue = `<h2>En nivel ${n}</h2><p class="nota">${nuevo}</p>`;
  }
  return `${duplicar()}<h2>Premio del día</h2><p class="nota">${nota}</p><ol class="sellos">${sellos}</ol>${
    r.cobrada ? '' : `<button type="button" class="cobrar" data-cobrar="racha">Cobrar ${plata(r.premio)}</button>`
  }<h2>Misiones de hoy</h2><ul class="renglones">${misiones}</ul>${sigue}`;
}

function hojaLogros() {
  const orden = (l) => (logroListo(l, e) ? 0 : e.logros[l.id].cobrado ? 2 : 1);
  const hechos = reglas.logros.filter((l) => e.logros[l.id].cobrado).length;
  const filas = [...reglas.logros].sort((a, b) => orden(a) - orden(b)).map((l) => {
    const { valor, cobrado } = e.logros[l.id];
    const cadena = reglas.cadenas[l.que];
    const avance = cadena ? (valor ? `Vas por ${cadena[valor - 1].toLowerCase()}` : 'Sin empezar') : `${valor} de ${l.meta}`;
    return renglon({ titulo: l.nombre, nota: `${textoLogro(l)}${cobrado || valor >= l.meta ? '' : `. ${avance}`}`, valor, meta: l.meta, cobrado, clave: `logro:${l.id}`, monedas: l.monedas });
  }).join('');
  return `${duplicar()}<h2>${hechos} de ${reglas.logros.length} logros</h2><ul class="renglones">${filas}</ul>`;
}

function muestra(a) {
  const clase = { parrilla: 'p', pared: 'w', guirnalda: 'g' }[a.tipo];
  const fila = `<span class="fila">${'<span class="celda"></span>'.repeat(4)}</span>`;
  return `<span class="muestra m-${a.tipo} ${clase}-${a.id}">${a.tipo === 'parrilla' ? fila + fila : ''}</span>`;
}

function hojaDecorar() {
  const grupo = (tipo, titulo) => `<h2>${titulo}</h2><div class="catalogo">${
    [...reglas.adornos, ...reglas.especiales.filter((a) => e.adornos.includes(a.id))].filter((a) => a.tipo === tipo).map((a) => {
      const mio = e.adornos.includes(a.id), puesto = e.puesto[tipo] === a.id;
      const nivel = mio || e.nivel >= a.nivel, alcanza = nivel && e.monedas >= a.precio;
      const texto = puesto ? 'En uso' : mio ? 'Usar' : !nivel ? `Nivel ${a.nivel}` : alcanza ? `Comprar ${plata(a.precio)}` : `Cuesta ${plata(a.precio)}`;
      return `<button type="button" class="adorno${mio ? '' : alcanza ? ' alcanza' : ' falta'}" data-adorno="${a.id}" aria-pressed="${puesto}" aria-disabled="${puesto || (!mio && !alcanza)}">${muestra(a)}<span class="nom">${a.nombre}</span><span class="est">${texto}</span></button>`;
    }).join('')}</div>`;
  return `<p class="nota">Tenés ${plata(e.monedas)} para gastar.</p>${grupo('parrilla', 'Parrilla')}${grupo('pared', 'Pared')}${grupo('guirnalda', 'Guirnalda')}`;
}

function hojaTienda() {
  const t = e.tienda, especial = (id) => reglas.especiales.find((a) => a.id === id);
  const filas = reglas.productos.map((p) => {
    const mio = p.id === 'pase' ? t.pase_dias > 0 : p.id === 'sin_anuncios' ? t.sin_anuncios : p.adornos.every((a) => e.adornos.includes(a));
    const estado = p.id === 'pase' && mio ? `Quedan ${t.pase_dias} ${t.pase_dias === 1 ? 'día' : 'días'}` : 'Ya es tuyo';
    return `<li>${p.adornos.length ? `<div class="muestras">${p.adornos.map((a) => muestra(especial(a))).join('')}</div>` : ''}<div><strong>${p.nombre}</strong><span class="nota">${p.detalle}</span></div>${
      mio ? `<span class="premio hecho">${estado}</span>` : `<button type="button" class="cobrar" data-producto="${p.id}" aria-label="Comprar ${p.nombre}, ${plata(p.precio)} pesos">${plata(p.precio)}</button>`}</li>`;
  }).join('');
  return `<p class="nota">Precios en pesos. Tienda de prueba: no se cobra nada. Nada de acá suma puntos en el ranking.</p><ul class="renglones tienda">${filas}</ul>`;
}

function abrirCaja(id) {
  const p = reglas.productos.find((x) => x.id === id);
  $('caja-titulo').textContent = p.nombre;
  $('caja-detalle').textContent = p.detalle;
  $('caja-comprar').textContent = `Comprar ${plata(p.precio)}`;
  $('caja-comprar').onclick = () => { $('caja').close(); acciones.comprar(id); };
  $('caja').showModal();
}

export function pintar(estado, r) {
  e = estado; reglas = r;
  const n = pendientes(e, r), marca = $('premios');
  if (marca.textContent !== String(n)) marca.textContent = n;
  marca.hidden = n === 0;
  $('abrir-libreta').setAttribute('aria-label', n ? `Libreta, ${n} ${n === 1 ? 'premio' : 'premios'} para cobrar` : 'Libreta');
  if ($('libreta').open) hojear();
}

function hojear() {
  document.querySelectorAll('[data-solapa]').forEach((b) => b.setAttribute('aria-selected', b.dataset.solapa === solapa));
  const html = { hoy: hojaHoy, logros: hojaLogros, decorar: hojaDecorar, tienda: hojaTienda }[solapa]();
  if (html === dibujado) return;
  const oferta = html.includes('data-mirar') ? e.tienda.duplicable : 0;
  if (oferta && oferta !== ofrecido && !e.tienda.sin_anuncios) contar('anuncio_ofrecido', { motivo: 'duplicar' });
  ofrecido = oferta;
  const foco = document.activeElement?.dataset?.adorno;
  dibujado = html;
  $('hoja').innerHTML = html;
  $('hoja').querySelectorAll('[data-parte]').forEach((i) => { i.style.transform = `scaleX(${i.dataset.parte})`; });
  if (foco) $('hoja').querySelector(`[data-adorno="${foco}"]`)?.focus({ preventScroll: true });
}

export function iniciar(opciones) {
  acciones = opciones;
  $('caja-salir').addEventListener('click', () => $('caja').close());
  $('abrir-libreta').addEventListener('click', () => {
    if (!e) return;
    $('libreta').showModal();
    dibujado = '';
    hojear();
    $('hoja').scrollTop = 0;
  });
  $('cerrar-libreta').addEventListener('click', () => $('libreta').close());
  $('libreta').addEventListener('click', (ev) => {
    if (ev.target === $('libreta')) return $('libreta').close();   // toque fuera de la hoja
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.dataset.solapa) {
      solapa = b.dataset.solapa;
      hojear();
      $('hoja').scrollTop = 0;
    } else if (b.dataset.cobrar) {
      b.disabled = true;
      const [que, id] = b.dataset.cobrar.split(':');
      const datos = { racha: {}, logro: { id }, mision: { id: +id, dia: e.misiones.dia } }[que];
      acciones.cobrar(`cobrar/${que}`, datos);
    } else if (b.dataset.mirar) {
      acciones.mirar(b.dataset.mirar);
    } else if (b.dataset.producto) {
      abrirCaja(b.dataset.producto);
    } else if (b.dataset.adorno && b.getAttribute('aria-disabled') !== 'true') {
      acciones.cobrar('adorno', { id: b.dataset.adorno });
    }
  });
}
