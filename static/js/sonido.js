// Sonidos sintetizados: sin archivos que descargar.
let ctx, salida;
const CLAVE = 'parrilla-sonido';
let activo = true;
try { activo = localStorage.getItem(CLAVE) !== 'no'; } catch { /* modo privado */ }

export const estaActivo = () => activo;
export function alternar() {
  activo = !activo;
  try { localStorage.setItem(CLAVE, activo ? 'si' : 'no'); } catch { /* modo privado */ }
  return activo;
}

// El navegador exige un toque antes de sonar.
export function despertar() {
  const Audio = window.AudioContext || window.webkitAudioContext;
  if (!Audio) return;
  if (!ctx) {
    ctx = new Audio();
    salida = ctx.createGain();
    salida.gain.value = .5;
    salida.connect(ctx.destination);
  }
  if (ctx.state === 'suspended') ctx.resume();
}

function nota(freq, { en = 0, dura = .15, tipo = 'triangle', vol = .3, hasta } = {}) {
  const t = ctx.currentTime + en;
  const o = ctx.createOscillator(), g = ctx.createGain();
  o.type = tipo;
  o.frequency.setValueAtTime(freq, t);
  if (hasta) o.frequency.exponentialRampToValueAtTime(hasta, t + dura);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(vol, t + .012);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dura);
  o.connect(g).connect(salida);
  o.start(t);
  o.stop(t + dura + .02);
}

function ruido({ dura, desde, hasta, vol, q = .8 }) {
  const t = ctx.currentTime, n = Math.floor(ctx.sampleRate * dura);
  const buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n) ** 1.5;
  const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
  s.buffer = buf;
  f.type = 'bandpass'; f.Q.value = q;
  f.frequency.setValueAtTime(desde, t);
  f.frequency.exponentialRampToValueAtTime(hasta, t + dura);
  g.gain.value = vol;
  s.connect(f).connect(g).connect(salida);
  s.start(t);
}

const ESCALA = [262, 294, 330, 392, 440, 523, 587, 659];
const efectos = {
  heladera() { nota(190, { hasta: 420, dura: .11, vol: .25 }); },
  soltar() { nota(240, { hasta: 170, dura: .07, vol: .16 }); },
  error() { nota(150, { hasta: 105, dura: .18, tipo: 'square', vol: .1 }); },
  fusion(cadena, nivel) {
    const f = ESCALA[nivel - 1];
    nota(f, { dura: .2 });
    nota(f * 1.5, { en: .07, dura: .28 });
    if (cadena === 'carnes') ruido({ dura: .5, desde: 5200, hasta: 3200, vol: .28 });      // chirrido
    if (cadena === 'panaderia') nota(f * 4, { en: .1, dura: .5, tipo: 'sine', vol: .12 }); // campanita
    if (cadena === 'mate') ruido({ dura: .32, desde: 500, hasta: 2300, vol: .5, q: 5 });   // sorbo
  },
  entrega() { [784, 988, 1319].forEach((f, i) => nota(f, { en: i * .075, dura: .22, vol: .22 })); },
  nivel() { [392, 523, 659, 784, 1047].forEach((f, i) => nota(f, { en: i * .1, dura: .32 })); },
};

const VIBRA = { heladera: 8, error: [25, 40, 25], entrega: [20, 30, 40], nivel: [40, 50, 40, 50, 90] };

export function sonar(cual, ...datos) {
  if (!activo) return;
  const patron = cual === 'fusion' ? 14 + datos[1] * 6 : VIBRA[cual];
  if (patron && navigator.vibrate && navigator.userActivation?.hasBeenActive !== false) navigator.vibrate(patron);
  if (ctx && ctx.state === 'running') efectos[cual](...datos);
}
