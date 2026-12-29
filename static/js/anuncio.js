// Anuncio SIMULADO. Para usar una red real, reemplazá `mostrar`: recibe los
// segundos y devuelve una promesa con true si se vio entero.
const $ = (id) => document.getElementById(id);
const AFICHES = [
  ['Pinturería El Rulo', 'Esta semana, dos rodillos al precio de uno.'],
  ['Gomería Don Aldo', 'Parches al toque. Mate mientras esperás.'],
  ['Ferretería La Tuerca', 'Si no lo tenemos, te lo inventamos.'],
];

export function mostrar(segundos) {
  return new Promise((listo) => {
    const caja = $('anuncio'), boton = $('anuncio-cobrar');
    const [titulo, texto] = AFICHES[Math.floor(Math.random() * AFICHES.length)];
    $('anuncio-titulo').textContent = titulo;
    $('anuncio-texto').textContent = texto;
    const fin = performance.now() + segundos * 1000;
    let visto = false;
    const contar = () => {
      const falta = Math.ceil((fin - performance.now()) / 1000);
      visto = falta <= 0;
      boton.disabled = !visto;
      boton.textContent = visto ? 'Cobrar premio' : `Premio en ${falta}`;
      if (visto) clearInterval(reloj);
    };
    const reloj = setInterval(contar, 200);
    contar();
    let cobrado = false;
    boton.onclick = () => { cobrado = visto; caja.close(); };
    $('anuncio-salir').onclick = () => caja.close();
    caja.addEventListener('close', () => { clearInterval(reloj); listo(cobrado); }, { once: true });
    caja.showModal();
  });
}
