// Guardar la partida con Google: ofrecer, recuperar, elegir, desvincular.
import { CLIENTES } from './dibujos.js';
import { pedir } from './red.js';

const $ = (id) => document.getElementById(id);
const CLAVE = 'parrilla-cuenta';
const NIVEL = 3;                 // antes no hay mucho que perder
let estado = { disponible: false, vinculada: false, elegir: null };
let ofrecida = false, decir = () => {}, sonar = () => {};
try { ofrecida = localStorage.getItem(CLAVE) === 'si'; } catch { /* modo privado */ }

// Se lee al cargar y se limpia la dirección.
let vuelta = new URLSearchParams(location.search).get('google');
if (vuelta) history.replaceState(null, '', '/');

export const sirve = () => estado.disponible && !estado.vinculada;
export const conviene = (nivel) => sirve() && !estado.elegir && !ofrecida && nivel >= NIVEL;

function abrir({ titulo, texto, nota = '', google = false, cerrar = 'Ahora no', partidas = [] }) {
  $('cuenta-cara').innerHTML = CLIENTES.rosa.cara;
  $('cuenta-titulo').textContent = titulo;
  $('cuenta-texto').textContent = texto;
  $('cuenta-nota').textContent = nota;
  $('cuenta-nota').hidden = !nota;
  $('cuenta-error').textContent = '';
  $('cuenta-google').hidden = !google;
  $('cuenta-cerrar').textContent = cerrar;
  $('cuenta-cerrar').hidden = !cerrar;
  $('cuenta-partidas').hidden = !partidas.length;
  $('cuenta-partidas').replaceChildren(...partidas);
  $('cuenta').querySelectorAll('button').forEach((b) => { b.disabled = false; });
  if (!$('cuenta').open) $('cuenta').showModal();
}

export function ofrecer() {
  ofrecida = true;
  try { localStorage.setItem(CLAVE, 'si'); } catch { /* modo privado */ }
  abrir({
    titulo: 'Guardá tu parrilla', google: true,
    texto: 'Si cambiás de celular o borrás el navegador, se pierde todo. Con Google la recuperás.',
    nota: 'No vemos tu mail, tu nombre ni tu foto.',
  });
}

export function recuperar() {
  abrir({
    titulo: 'Recuperá tu parrilla', google: true,
    texto: 'Entrá con la misma cuenta de Google que usaste para guardarla.',
    nota: 'No vemos tu mail, tu nombre ni tu foto.',
  });
}

function boton(texto, clase, accion) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = clase;
  b.textContent = texto;
  b.addEventListener('click', accion);
  return b;
}

async function mandar(ruta, datos, luego) {
  const todos = $('cuenta').querySelectorAll('button');
  todos.forEach((b) => { b.disabled = true; });
  try { luego(await pedir(ruta, datos)); } catch (error) {
    $('cuenta-error').textContent = error.message;
    todos.forEach((b) => { b.disabled = false; });
  }
}

function verGuardada() {
  abrir({
    titulo: 'Tu parrilla está guardada', cerrar: 'Cerrar',
    texto: 'En otro celular tocá "Lo de…" y entrá con la misma cuenta de Google.',
    partidas: [boton('Dejar de usar Google', 'quitar', (ev) => {
      if (!ev.target.dataset.seguro) {
        ev.target.dataset.seguro = 'si';
        ev.target.textContent = '¿Seguro? No vas a poder recuperarla';
        return;
      }
      mandar('google/desvincular', {}, () => {
        actualizar({ ...estado, vinculada: false });
        $('cuenta').close();
        decir('Listo. Ya no usa Google.', true);
      });
    })],
  });
}

/** Dos partidas y una sola cuenta: el jugador decide cuál sigue. */
function elegir({ guardada, esta }) {
  const tarjeta = (cual, rotulo, p, otra) => {
    const b = boton('', 'partida', () => {
      if (!b.dataset.seguro) {
        document.querySelectorAll('.partida').forEach((x) => { delete x.dataset.seguro; x.querySelector('em').textContent = 'Seguir con esta'; });
        b.dataset.seguro = 'si';
        b.querySelector('em').textContent = `¿Seguro? Lo de ${otra.apodo} no vuelve`;
        return;
      }
      mandar('google/elegir', { cual }, () => location.replace('/?google=elegida'));
    });
    for (const [etiqueta, texto] of [['small', rotulo], ['strong', `Lo de ${p.apodo}`],
      ['span', `Nivel ${p.nivel}, $${p.monedas.toLocaleString('es-AR')}`], ['em', 'Seguir con esta']]) {
      const x = document.createElement(etiqueta);
      x.textContent = texto;
      b.append(x);
    }
    return b;
  };
  abrir({
    titulo: 'Tenés dos parrillas', cerrar: '',
    texto: 'Tu cuenta guarda una sola. ¿Con cuál seguís?',
    partidas: [tarjeta('guardada', 'La guardada en Google', guardada, esta), tarjeta('esta', 'La de este aparato', esta, guardada)],
  });
}

export function actualizar(nuevo) {
  estado = nuevo;
  $('ver-cuenta').hidden = !estado.disponible;
  $('ver-cuenta').textContent = estado.vinculada ? 'Guardada con Google' : 'Guardar o recuperar con Google';
  $('iphone-aviso').textContent = estado.disponible
    ? 'Antes guardá tu parrilla con Google: la app arranca de cero y ahí la recuperás.'
    : 'La app instalada puede arrancar con una partida nueva.';
  if (estado.elegir) { if (!$('cuenta').open) elegir(estado.elegir); }
  else if (vuelta) {
    const [texto, bien] = {
      listo: ['¡Tu parrilla quedó guardada!', true],
      recuperada: ['¡Recuperaste tu parrilla!', true],
      elegida: ['Listo. Seguís con esta parrilla.', true],
      cancelado: ['No se guardó. Podés probar cuando quieras.', false],
      fallo: ['Google no respondió bien. Probá de nuevo.', false],
    }[vuelta] ?? [];
    if (texto) setTimeout(() => { decir(texto, true); sonar(bien ? 'entrega' : 'error'); }, 50);
  }
  vuelta = null;
}

export function iniciar(herramientas) {
  ({ decir, sonar } = herramientas);
  $('ver-cuenta').addEventListener('click', () => {
    $('cambio').close();
    if (estado.vinculada) verGuardada(); else recuperarOGuardar();
  });
  $('guia-recuperar').addEventListener('click', () => { $('guia').close(); recuperar(); });
  $('cuenta-cerrar').addEventListener('click', () => $('cuenta').close());
  $('cuenta').addEventListener('cancel', (ev) => { if (estado.elegir) ev.preventDefault(); });
  $('cuenta-google').addEventListener('click', () => mandar('google/empezar', {}, ({ ir }) => location.assign(ir)));
  // Volver atrás desde Google deja los botones apagados: se prenden de nuevo.
  addEventListener('pageshow', (ev) => { if (ev.persisted) $('cuenta').querySelectorAll('button').forEach((b) => { b.disabled = false; }); });
}

function recuperarOGuardar() {
  abrir({
    titulo: 'Tu parrilla, con Google', google: true,
    texto: 'Guardás la partida de este aparato. Si ya tenías una guardada, la recuperás.',
    nota: 'No vemos tu mail, tu nombre ni tu foto.',
  });
}
