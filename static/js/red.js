export class ErrorJuego extends Error {
  constructor(codigo, mensaje) { super(mensaje); this.codigo = codigo; }
}

export async function pedir(ruta, datos = {}) {
  let r;
  try {
    r = await fetch('/api/' + ruta, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(datos),
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    throw new ErrorJuego('red', 'Sin conexión. Reintentamos solos.');
  }
  const cuerpo = await r.json().catch(() => null);
  if (!r.ok || !cuerpo) {
    if (r.status >= 500 || !cuerpo) throw new ErrorJuego('red', 'El servidor no responde. Reintentamos solos.');
    throw new ErrorJuego(cuerpo.error, cuerpo.mensaje);
  }
  return cuerpo;
}
