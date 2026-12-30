// Guía inicial: Doña Rosa explica el local señalando cada parte.
import { CLIENTES, dibujar } from './dibujos.js';

const $ = (id) => document.getElementById(id);
const CLAVE = 'parrilla-guia';
let vista = false;
try { vista = localStorage.getItem(CLAVE) === 'si'; } catch { /* modo privado */ }

const PASOS = [
  { texto: '¡Abriste tu parrilla de barrio! Yo soy tu primera clienta. Te cuento cómo es.' },
  { en: '#mostrador', texto: 'Acá esperamos los vecinos. El papelito dice qué quiere cada uno.' },
  { en: '#fuego', texto: 'Esta es tu parrilla. Arrastrá una cosa sobre otra igual y sale algo mejor.', dibujo: ['carnes:1', 'carnes:1', 'carnes:2'] },
  { en: '#heladera', texto: '¿Te falta mercadería? Tocá la heladera. Se repone sola.' },
  { en: '#mostrador', texto: 'Cuando tengas mi pedido, entregámelo. Cobrás, subís de nivel y el local crece.' },
];
let paso = 0, alTerminar, recuperable = false;

export const pendiente = () => !vista;

function mostrar() {
  const { en, texto, dibujo } = PASOS[paso], foco = $('foco'), globo = $('globo');
  $('globo-texto').textContent = texto;
  $('globo-dibujo').innerHTML = dibujo ? `${dibujar(dibujo[0])}<b>+</b>${dibujar(dibujo[1])}<b>=</b>${dibujar(dibujo[2])}` : '';
  $('guia-seguir').textContent = paso === PASOS.length - 1 ? '¡A cocinar!' : 'Seguir';
  $('guia-recuperar').hidden = paso > 0 || !recuperable;
  $('guia-saltar').hidden = paso === PASOS.length - 1;
  const r = en ? document.querySelector(en).getBoundingClientRect() : null;
  const alto = innerHeight, m = 6;
  foco.style.cssText = r
    ? `left:${r.left - m}px;top:${r.top - m}px;width:${r.width + 2 * m}px;height:${r.height + 2 * m}px`
    : `left:50%;top:${alto / 2}px;width:0;height:0`;
  // El globo va donde sobra lugar; si nada alcanza, encima de lo señalado.
  const g = globo.offsetHeight;
  let y = (alto - g) / 2;
  if (r && alto - r.bottom > g + 24) y = r.bottom + 16;
  else if (r && r.top > g + 24) y = r.top - g - 16;
  else if (r) y = Math.max(8, Math.min(alto - g - 12, r.bottom - g - 12));
  globo.style.top = `${y}px`;
}

function cerrar() {
  vista = true;
  try { localStorage.setItem(CLAVE, 'si'); } catch { /* modo privado */ }
  if ($('guia').open) $('guia').close();
}

export function abrir(luego, conRecuperar = false) {
  recuperable = conRecuperar;
  paso = 0;
  alTerminar = luego;
  $('globo-cara').innerHTML = CLIENTES.rosa.cara;
  $('guia').showModal();
  mostrar();
  $('guia-seguir').focus();
}

$('guia-seguir').addEventListener('click', () => {
  paso++;
  if (paso < PASOS.length) mostrar(); else $('guia').close();
});
$('guia-saltar').addEventListener('click', () => $('guia').close());
$('guia').addEventListener('close', () => { cerrar(); alTerminar?.(); });
addEventListener('resize', () => { if ($('guia').open) mostrar(); });
