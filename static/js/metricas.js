// Lo que solo el navegador sabe: de dónde vino, cuándo se fue y qué falló.
import { pedir } from './red.js';

function origen() {
  const p = new URLSearchParams(location.search);
  if (p.get('google')) return 'directo';
  if (p.get('amigo')) return 'amigo';
  if (p.get('utm_source')) return p.get('utm_source');
  try {
    const host = new URL(document.referrer).hostname;
    if (host && host !== location.hostname) return host;
  } catch { /* sin referencia */ }
  return 'directo';
}

// Se calcula al cargar, antes de que se limpie la dirección.
export const entrada = {
  origen: origen(),
  instalada: matchMedia('(display-mode: standalone)').matches || navigator.standalone === true,
};

export const contar = (tipo, datos = {}) => pedir('evento', { tipo, datos }).catch(() => {});

let avisados = 0;
function error(mensaje, lugar) {
  if (avisados++ >= 5) return;
  contar('error', { mensaje: String(mensaje).slice(0, 200), lugar: String(lugar).slice(0, 100) });
}
addEventListener('error', (ev) => {
  if (ev.message) error(ev.message, `${(ev.filename || '').split('/').pop()}:${ev.lineno}`);
});
addEventListener('unhandledrejection', (ev) => error(ev.reason?.message ?? ev.reason, 'promesa'));

document.addEventListener('visibilitychange', () => {
  if (!document.hidden) return;
  fetch('/api/salir', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});
});
