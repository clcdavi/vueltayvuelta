// Ranking: liga, semana, global y amigos.
import { contar } from './metricas.js';
import { pedir } from './red.js';

const $ = (id) => document.getElementById(id);
const LIGAS = ['Bronce', 'Plata', 'Oro', 'Maestro'];
const COLOR = [['#c77b43', '#8a4c22'], ['#dbe5ee', '#8d9db0'], ['#ffc42e', '#c98a10'], ['#cf2a2e', '#ffc42e']];
const limpio = (t) => t.replace(/[&<>"']/g, (x) => `&#${x.charCodeAt(0)};`);

const escudo = (n) => `<svg viewBox="0 0 32 36" role="img" aria-label="${LIGAS[n]}" stroke="#1b2340" stroke-width="2" stroke-linejoin="round"><path d="M3 4c5 1 9 0 13-3 4 3 8 4 13 3v13c0 9-5 14-13 18C8 31 3 26 3 17z" fill="${COLOR[n][1]}"/><path d="M7 8c4 0 6-1 9-3 3 2 5 3 9 3v9c0 6-3 10-9 13-6-3-9-7-9-13z" fill="${COLOR[n][0]}" stroke="none"/><path d="M12 12v11M16 11v13M20 12v11" stroke="${n === 3 ? '#ffe9a8' : '#1b2340'}" stroke-width="2.4" stroke-linecap="round"/></svg>`;

const VACIO = {
  liga: 'Entregá un pedido y entrás en la liga de esta semana.',
  semana: 'Nadie sumó esta semana. Entregá un pedido y quedás primero.',
  global: 'Entregá un pedido para aparecer acá.',
};

let tabla = 'liga', turno = 0, codigoInvitado = '';

function falta(seg) {
  const d = Math.floor(seg / 86400), h = Math.floor((seg % 86400) / 3600);
  if (d) return `${d} ${d === 1 ? 'día' : 'días'} y ${h} h`;
  return h ? `${h} h` : `${Math.max(1, Math.floor(seg / 60))} min`;
}

function filasHtml(r) {
  const n = r.filas.length;
  return `<ol class="tabla">${r.filas.map((f, i) => {
    let corte = '';
    if (r.tipo === 'liga') {
      if (i === 0 && r.suben) corte = `<li class="corte sube">Suben a ${LIGAS[r.liga + 1]}</li>`;
      else if (r.suben && i === r.suben && n - i > r.bajan) corte = `<li class="corte">Siguen en ${LIGAS[r.liga]}</li>`;
      if (r.bajan && i === n - r.bajan) corte = `<li class="corte baja">Bajan a ${LIGAS[r.liga - 1]}</li>`;
    }
    const sacar = r.tipo === 'amigos' ? `<button type="button" class="sacar" data-sacar="${f.codigo}" aria-label="Sacar a ${limpio(f.apodo)}">Sacar</button>` : '<span></span>';
    return `${corte}<li class="${f.yo ? 'yo' : ''}"><span class="n">${f.puesto}</span>${escudo(f.liga)}<span class="quien">Lo de ${limpio(f.apodo)}</span><span class="pts">${f.puntos.toLocaleString('es-AR')}</span>${sacar}</li>`;
  }).join('')}</ol>`;
}

function hoja(r) {
  const cierra = `Cierra en ${falta(r.cierra_en)}.`;
  const cuerpo = r.filas.length ? filasHtml(r) : `<p>${VACIO[r.tipo]}</p>`;
  switch (r.tipo) {
    case 'liga': return `<div class="cabeza-liga">${escudo(r.liga)}<h2>Liga ${LIGAS[r.liga]}</h2><p class="nota">${cierra} En grupos de 30 suben 5 y bajan 5.</p></div>${cuerpo}`;
    case 'semana': return `<h2>Todas las ligas</h2><p class="nota">Puntos de esta semana. ${cierra}</p>${cuerpo}`;
    case 'global': return `<h2>Desde siempre</h2><p class="nota">Todos los puntos desde el primer pedido.</p>${cuerpo}`;
    default: return `<h2>Tu código</h2><div class="codigo"><b>${r.codigo}</b><button type="button" class="cobrar" data-compartir="${r.codigo}">Compartir</button></div>
      <form class="sumar"><input name="codigo" maxlength="10" placeholder="Código de tu amigo" aria-label="Código de tu amigo" autocomplete="off" spellcheck="false" value="${limpio(codigoInvitado)}"><button class="cobrar">Agregar</button></form>
      <p class="respuesta" role="status"></p><h2>Esta semana</h2>${cuerpo}`;
  }
}

async function mostrar(mensaje = '') {
  const mio = ++turno;
  document.querySelectorAll('[data-tabla]').forEach((b) => b.setAttribute('aria-selected', b.dataset.tabla === tabla));
  try {
    const r = await pedir('ranking', { tipo: tabla });
    if (mio !== turno) return;
    $('pizarra').innerHTML = hoja(r);
    if (mensaje) responder(mensaje);
  } catch (error) {
    if (mio === turno) $('pizarra').innerHTML = `<p>${limpio(error.message.replace(' Reintentamos solos.', ''))}</p><p><button type="button" class="cobrar" data-reintentar>Probar de nuevo</button></p>`;
  }
}

function responder(texto) {
  const p = $('pizarra').querySelector('.respuesta');
  if (p) p.textContent = texto;
}

async function compartir(codigo) {
  const url = `${location.origin}/?amigo=${codigo}`;
  const texto = `Jugá conmigo a ${document.title}. Mi código: ${codigo}`;
  if (navigator.share) {
    try { await navigator.share({ title: document.title, text: texto, url }); contar('compartir', { canal: 'menu' }); } catch { /* cerró el menú */ }
    return;
  }
  try {
    await navigator.clipboard.writeText(`${texto} ${url}`);
    contar('compartir', { canal: 'copiar' });
    responder('Copiado. Pegalo en un mensaje.');
  } catch { responder('No se pudo copiar. Pasale el código.'); }
}

function abrir(cual) {
  if (cual) tabla = cual;
  $('pizarra').innerHTML = '<p>Cargando</p>';
  $('ranking').showModal();
  mostrar();
}

export function iniciar() {
  $('abrir-ranking').addEventListener('click', () => abrir());
  $('cerrar-ranking').addEventListener('click', () => $('ranking').close());
  $('ranking').addEventListener('click', async (ev) => {
    if (ev.target === $('ranking')) return $('ranking').close();
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.dataset.tabla) { tabla = b.dataset.tabla; $('pizarra').scrollTop = 0; mostrar(); }
    else if (b.dataset.compartir) compartir(b.dataset.compartir);
    else if ('reintentar' in b.dataset) mostrar();
    else if (b.dataset.sacar) {
      if (!b.dataset.seguro) { b.dataset.seguro = 'si'; b.textContent = '¿Seguro?'; return; }
      b.disabled = true;
      try { await pedir('amigos/quitar', { codigo: b.dataset.sacar }); mostrar('Listo, ya no está en tu lista.'); }
      catch (error) { b.disabled = false; responder(error.message); }
    }
  });
  $('ranking').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const codigo = new FormData(ev.target).get('codigo').trim();
    if (!codigo) return responder('Escribí el código de tu amigo.');
    try {
      const { apodo } = await pedir('amigos/agregar', { codigo });
      codigoInvitado = '';
      mostrar(`Sumaste a Lo de ${apodo}.`);
    } catch (error) { responder(error.message); }
  });

  // Enlace de invitación: deja el código cargado, la persona confirma.
  const invitado = new URLSearchParams(location.search).get('amigo');
  if (invitado) {
    codigoInvitado = invitado.slice(0, 10);
    history.replaceState(null, '', '/');
    const espera = setInterval(() => {
      if ($('juego').getAttribute('aria-busy') === 'true') return;
      clearInterval(espera);
      abrir('amigos');
    }, 200);
  }
}
