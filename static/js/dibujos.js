// Arte del juego: SVG propio, igual en todos los teléfonos.
const T = '#1b2340';
const svg = (dentro) =>
  `<svg viewBox="0 0 64 64" fill="none" stroke="${T}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${dentro}</svg>`;
const brillo = (d, ancho = 2.6) => `<path d="${d}" stroke="#fff" stroke-opacity=".7" stroke-width="${ancho}"/>`;

const ITEMS = {
  carnes: [
    // Salchicha
    `<g transform="rotate(-35 32 32)"><rect x="9" y="24" width="46" height="16" rx="8" fill="#f08a6b"/>${brillo('M17 28.500h20')}</g>`,
    // Chorizo
    `<g transform="rotate(-28 32 32)"><path d="M4 32h5M55 32h5"/><rect x="9" y="21" width="46" height="22" rx="11" fill="#c8402f"/><path d="M22 27l-3 10M33 27l-3 10M44 27l-3 10" stroke="#7c1f1c"/>${brillo('M19 25h9')}</g>`,
    // Morcilla
    `<g transform="translate(5 5) scale(.84)"><path d="M12 17c-1 26 14 37 38 33" stroke="${T}" stroke-width="22"/><path d="M12 17c-1 26 14 37 38 33" stroke="#5b2a3c" stroke-width="16"/><path d="M8 2l4 5M15 1l-3 6M64 47l-4 2M63 55l-4-4"/>${brillo('M10 20c1 13 7 22 16 26')}</g>`,
    // Choripán
    `<path d="M7 37c0-12 11-19 25-19s25 7 25 19z" fill="#e9a94f"/><path d="M5 37c0-5 5-6 8-6h38c3 0 8 1 8 6s-5 6-8 6H13c-3 0-8-1-8-6z" fill="#c8402f"/><path d="M10 35c4 5 7-2 11 2s7-2 11 1 8-2 11 1 7 0 10-3" stroke="#3f9a49" stroke-width="4"/><path d="M8 42h48c0 7-5 11-12 11H20C13 53 8 49 8 42z" fill="#f3c273"/>${brillo('M18 27c3-3 7-4 11-4')}`,
    // Bife
    `<path d="M10 25c3-13 19-17 31-13s17 15 13 26-15 17-25 13c-6-2-5-8-10-11S8 33 10 25z" fill="#fbe3d0"/><path d="M15 26c3-9 15-12 24-9s13 11 10 19-11 12-18 9c-5-2-4-7-9-10s-8-5-7-9z" fill="#c43a38"/><path d="M33 23c-2 5 2 9-1 14M32 30l8-3M33 33l6 3" stroke="#fbe3d0" stroke-width="3"/><circle cx="24" cy="26" r="3.500" fill="#fff"/>`,
    // Vacío
    `<path d="M6 30c2-9 13-14 27-14 15 0 25 6 25 16 0 11-12 17-27 17S4 42 6 30z" fill="#7e3427"/><path d="M8 27c5-8 14-11 25-11 14 0 24 6 25 15-7-6-15-8-25-8-11 0-19 1-25 4z" fill="#f2c98c"/><path d="M17 31l-4 9M27 30l-4 12M37 30l-4 13M47 32l-4 10" stroke="#3f1713" stroke-width="3.200"/>${brillo('M22 20c5-1 11-1 15 0')}`,
    // Tira de asado
    `<path d="M6 19c9-4 43-4 52 0v26c-9 5-43 5-52 0z" fill="#a33b2b"/><path d="M6 19c9-4 43-4 52 0v5c-9-3-43-3-52 0z" fill="#f2c98c"/><g fill="#fff6e4"><rect x="10" y="29" width="10" height="13" rx="4.500"/><rect x="27" y="29" width="10" height="13" rx="4.500"/><rect x="44" y="29" width="10" height="13" rx="4.500"/></g><g fill="#d9a184" stroke="none"><circle cx="15" cy="35.500" r="2"/><circle cx="32" cy="35.500" r="2"/><circle cx="49" cy="35.500" r="2"/></g>`,
    // Parrillada completa
    `<path d="M17 47l-5 12M47 47l5 12"/><path d="M4 33h56c0 10-9 16-28 16S4 43 4 33z" fill="#3b4664"/><path d="M14 43c4-3 5 2 9-1s5 3 9 0 6 2 9-1 5 1 8-1" stroke="#ff8a2a" stroke-width="3.500"/><rect x="7" y="21" width="22" height="11" rx="5.500" fill="#c8402f"/><path d="M31 32c-2-10 5-16 13-16s14 7 12 16z" fill="#8a3527"/><path d="M38 23l-2 6M45 21l-2 8M52 23l-1 6" stroke="#3f1713"/><path d="M14 24v5M21 24v5" stroke="#7c1f1c"/><path d="M3 33h58" stroke-width="4"/><path d="M17 15c-3-4 3-5 0-9M27 13c-3-3 2-5 0-8" stroke="#7d93ab"/>`,
  ],
  panaderia: [
    // Harina
    `<path d="M16 17h32l5 36c0 3-2 5-5 5H16c-3 0-5-2-5-5z" fill="#fff"/><path d="M14 8h36l-2 9H16z" fill="#8fc3e8"/><path d="M32 52V30M32 36c-5 0-7-3-7-6 4 0 7 2 7 6zM32 36c5 0 7-3 7-6-4 0-7 2-7 6zM32 45c-5 0-7-3-7-6 4 0 7 2 7 6zM32 45c5 0 7-3 7-6-4 0-7 2-7 6z" fill="#f3b63c" stroke-width="2"/>`,
    // Bollo
    `<ellipse cx="32" cy="50" rx="27" ry="7" fill="#c9dde0"/><path d="M9 44c0-15 10-25 23-25s23 10 23 25c0 5-10 8-23 8S9 49 9 44z" fill="#fbe8c0"/><path d="M27 30c4 3 8 3 12 0" stroke="#cfa765"/>${brillo('M17 37c2-6 5-9 9-11', 3.500)}`,
    // Pan
    `<g transform="rotate(-24 32 32)"><rect x="4" y="19" width="56" height="26" rx="13" fill="#d98a35"/><g fill="#fbdf9f"><path d="M14 38c1-6 4-11 9-14 2 5-2 12-9 14z"/><path d="M28 40c1-7 4-12 9-15 2 5-2 13-9 15z"/><path d="M42 38c1-6 4-11 8-13 3 5-1 11-8 13z"/></g></g>`,
    // Medialuna
    `<path d="M5 45C4 24 16 11 32 11s28 13 27 34c0 5-7 6-9 1-3-9-9-14-18-14s-15 5-18 14c-2 5-9 4-9-1z" fill="#e79a3a"/><path d="M12 24c5 1 8 4 10 10M23 14c1 6 1 12 2 19M41 14c-1 6-1 12-2 19M52 24c-5 1-8 4-10 10" stroke="#9a5418"/>${brillo('M28 17h8', 3.200)}`,
    // Bola de fraile
    `<circle cx="32" cy="36" r="23" fill="#c9762c"/><path d="M10 33c8 5 36 5 44 0-1 7-1 5-3 8-8 4-30 4-38 0-2-3-3-3-3-8z" fill="#f4cd83" stroke="none"/><path d="M20 19c3-7 9-10 14-8 7 0 10 4 11 8-4 6-21 7-25 0z" fill="#ffe08a"/><path d="M23 19c5 2 8-3 12-2" stroke="#dca12d"/><g stroke="#fff" stroke-width="3"><path d="M17 28v.1M26 30v.1M40 29v.1M47 30v.1M21 48v.1M32 51v.1M43 48v.1"/></g><circle cx="32" cy="36" r="23"/>`,
    // Alfajor
    `<path d="M7 43h50v5c0 6-11 10-25 10S7 54 7 48z" fill="#f0cf95"/><path d="M7 32h50v12c0 6-11 10-25 10S7 50 7 44z" fill="#a9581f"/><g stroke="#fff" stroke-width="3"><path d="M12 45v3M20 48v3M28 50v2M36 50v2M44 48v3M52 45v3M16 42v1M25 45v1M39 45v1M48 42v1"/></g><path d="M7 25v9c0 6 11 10 25 10s25-4 25-10v-9z" fill="#f0cf95"/><ellipse cx="32" cy="24" rx="25" ry="11" fill="#fbe6bd"/><path d="M22 25c4-5 7 4 11-1s6 1 9-1" stroke="#cf9f57"/>`,
    // Pastafrola
    `<circle cx="32" cy="32" r="26" fill="#e7b260"/><circle cx="32" cy="32" r="19.500" fill="#a51f2f"/><path d="M22 15v34M32 12v40M42 15v34M15 22h34M12 32h40M15 42h34" stroke="${T}" stroke-width="7"/><path d="M22 15.500v33M32 13v38M42 15.500v33M15.500 22h33M13 32h38M15.500 42h33" stroke="#f3c878" stroke-width="3.600"/><path d="M32 6a26 26 0 1 1-.1 0" stroke-dasharray="1 7" stroke="#a8702a"/><circle cx="32" cy="32" r="26"/>`,
    // Torta rogel
    `<ellipse cx="32" cy="54" rx="28" ry="6" fill="#c9dde0"/><path d="M10 28h44v23c0 6-44 6-44 0z" fill="#f3d69b"/><path d="M10 34c8 4 36 4 44 0M10 41c8 4 36 4 44 0M10 48c8 4 36 4 44 0" stroke="#a9581f" stroke-width="4"/><path d="M8 28c-3-7 4-9 6-8 0-7 8-8 10-5 2-7 13-8 16-1 5-2 10 1 9 6 5-1 9 3 7 8-3 5-45 5-48 0z" fill="#fff"/><path d="M21 22c2 2 5 1 5-1M36 21c1 2 5 2 6-1" stroke="#b7c9d6"/><circle cx="32" cy="9" r="4.500" fill="#cf2a2e"/>`,
  ],
  mate: [
    // Hoja de yerba
    `<path d="M12 54C6 28 22 9 53 9c1 30-14 47-37 41" fill="#5cae4c"/><path d="M9 58C17 42 28 29 43 19M22 40l-1-13M30 31l0-12M22 40l14 1M30 31l14 1" stroke="#24653a"/>`,
    // Yerba
    `<path d="M14 15h36v39c0 2-2 4-4 4H18c-2 0-4-2-4-4z" fill="#2f8a4a"/><path d="M14 15l5-9h26l5 9z" fill="#f6d447"/><circle cx="32" cy="36" r="11.500" fill="#fff"/><path d="M27 43c-2-9 3-14 12-14 0 9-4 14-10 12M27 43c2-4 4-7 8-10" fill="#5cae4c" stroke-width="2.200"/>${brillo('M19 21v13')}`,
    // Bombilla
    `<path d="M50 8c-7-3-11 0-14 7L20 47" stroke="${T}" stroke-width="9"/><path d="M50 8c-7-3-11 0-14 7L20 47" stroke="#dbe5ee" stroke-width="4.400"/><path d="M12 55c-3-6 2-14 8-12s7 9 2 14c-3 3-8 2-10-2z" fill="#f2b92f"/><g stroke-width="2.800"><path d="M17 49v.1M21 51v.1M17 54v.1"/></g><path d="M29 24l8 4" stroke="#f2b92f" stroke-width="4"/>`,
    // Mate
    `<path d="M39 20l8-13 8-2" stroke="${T}" stroke-width="7"/><path d="M39 20l8-13 8-2" stroke="#dbe5ee" stroke-width="2.800"/><path d="M17 23c-10 9-10 34 15 34s25-25 15-34z" fill="#a5602c"/><ellipse cx="32" cy="21" rx="17" ry="6.500" fill="#dbe5ee"/><ellipse cx="32" cy="20.500" rx="11.500" ry="3.500" fill="#5cae4c"/>${brillo('M17 34c-2 5-1 11 2 14', 3.200)}`,
    // Pava
    `<path d="M20 20C18 3 46 3 44 20" stroke="${T}" stroke-width="7"/><path d="M20 20C18 3 46 3 44 20" stroke="#cf2a2e" stroke-width="2.400"/><path d="M47 37c6-1 6-11 13-14l-3-4c-8 2-9 8-14 9z" fill="#8fa9bf"/><path d="M15 27c2-6 32-6 34 0 5 10 5 20 3 28H12c-2-8-2-18 3-28z" fill="#b9ccdb"/><path d="M19 23c3-4 23-4 26 0z" fill="#8fa9bf"/><circle cx="32" cy="17.500" r="3" fill="#cf2a2e"/>${brillo('M19 32c-2 5-2 10-2 15', 3.500)}`,
    // Termo
    `<path d="M45 25h7c4 0 4 21 0 21h-7" stroke-width="5"/><rect x="18" y="19" width="28" height="40" rx="5" fill="#2c7a5b"/><path d="M18 27h28M18 51h28" stroke="#dbe5ee" stroke-width="3.500"/><path d="M22 19l2-8h16l2 8z" fill="#dbe5ee"/><rect x="26" y="5" width="12" height="7" rx="2" fill="#3b4664"/>${brillo('M24 32v13', 3.200)}<rect x="18" y="19" width="28" height="40" rx="5"/>`,
    // Canasta matera
    `<path d="M14 32C14 2 50 2 50 32" stroke="${T}" stroke-width="7"/><path d="M14 32C14 2 50 2 50 32" stroke="#a5602c" stroke-width="2.400"/><rect x="18" y="13" width="13" height="25" rx="3" fill="#2c7a5b"/><path d="M18 20h13" stroke="#dbe5ee"/><path d="M42 22l5-10"/><path d="M35 38c-3-14 17-14 14 0z" fill="#a5602c"/><path d="M7 32h50l-4 24c0 2-2 3-4 3H15c-2 0-4-1-4-3z" fill="#e3a857"/><path d="M9 41h46M10 50h43M20 33l2 25M32 33v25M44 33l-2 25" stroke="#9c6425"/><path d="M7 32h50l-4 24c0 2-2 3-4 3H15c-2 0-4-1-4-3z"/>`,
    // Mate imperial
    `<path d="M39 17l6-10 9-3" stroke="${T}" stroke-width="7"/><path d="M39 17l6-10 9-3" stroke="#ffd95e" stroke-width="2.800"/><path d="M24 50l-6 9h28l-6-9z" fill="#f2b92f"/><path d="M15 21c-7 13-2 32 17 32s24-19 17-32z" fill="#4a2430"/><path d="M14 23c5 5 31 5 36 0l1 8c-7 5-31 5-38 0z" fill="#f2b92f"/><ellipse cx="32" cy="19" rx="18" ry="6.500" fill="#ffd95e"/><ellipse cx="32" cy="18.500" rx="12" ry="3.500" fill="#5cae4c"/><path d="M32 34l2.400 4.600 5 .8-3.600 3.600.8 5-4.600-2.300-4.600 2.300.8-5-3.600-3.600 5-.8z" fill="#ffd95e" stroke-width="1.800"/><g stroke="#cf2a2e" stroke-width="3.400"><path d="M21 29.500v.1M32 31v.1M43 29.500v.1"/></g>`,
  ],
};

export function dibujar(item) {
  const [cadena, nivel] = item.split(':');
  return svg(ITEMS[cadena][nivel - 1]);
}

const cara = (piel, atras, adelante) => svg(
  `${atras}<path d="M14 61c1-9 8-12 18-12s17 3 18 12z" fill="#fff"/><circle cx="32" cy="33" r="17" fill="${piel}"/>` +
  `<g stroke-width="4"><path d="M25.500 33v.1M38.500 33v.1"/></g><path d="M27 41c3 3 7 3 10 0"/>${adelante}`);

export const CLIENTES = {
  rosa: { nombre: 'Doña Rosa', cara: cara('#f3c6a0', '<circle cx="32" cy="10" r="7" fill="#d7dde6"/>', '<path d="M15 32c-1-24 35-24 34 0-5-3-9-8-11-11-6 5-15 6-23 11z" fill="#d7dde6"/><g stroke-width="2"><circle cx="25" cy="33" r="5.500"/><circle cx="39" cy="33" r="5.500"/></g>') },
  tano: { nombre: 'El Tano', cara: cara('#e6ab7c', '', '<path d="M15 30c0-20 34-20 34 0-4-6-10-9-17-9s-13 3-17 9z" fill="#2c2a33"/><path d="M20 42c4-6 9-5 12-2 3-3 8-4 12 2-5 2-9 1-12-1-3 2-7 3-12 1z" fill="#2c2a33"/>') },
  nico: { nombre: 'Nico', cara: cara('#c98d5e', '', '<path d="M14 28c0-20 36-20 36 0z" fill="#2f8a4a"/><path d="M32 28h27c0-5-5-6-10-6" fill="#2f8a4a"/>') },
  marta: { nombre: 'Marta', cara: cara('#d9a074', '<path d="M11 48C5 4 59 4 53 48z" fill="#7a3a22"/>', '<path d="M15 32c1-17 33-17 34 0-9-1-15-5-18-10-3 5-8 9-16 10z" fill="#7a3a22"/>') },
  sofi: { nombre: 'Sofi', cara: cara('#f3c6a0', '<circle cx="12" cy="20" r="8" fill="#f2b92f"/><circle cx="52" cy="20" r="8" fill="#f2b92f"/>', '<path d="M15 31c0-20 34-20 34 0-8-7-26-7-34 0z" fill="#f2b92f"/>') },
  julio: { nombre: 'Don Julio', cara: cara('#eab991', '', '<path d="M13 26c-4-14 37-22 41-5 1 5-19 2-41 5z" fill="#3b4664"/><path d="M24 42c3-4 13-4 16 0-5 3-11 3-16 0z" fill="#d7dde6"/>') },
};
