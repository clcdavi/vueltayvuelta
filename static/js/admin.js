// Panel. Todo texto que llega de afuera entra con textContent.
const $ = (id) => document.getElementById(id);
const num = (n) => Number(n).toLocaleString('es-AR');
const plata = (n) => `$${num(n)}`;
const dia = (iso) => { const [, m, d] = iso.split('-'); return `${+d}/${+m}`; };
const minutos = (s) => (s === null ? 'Sin datos' : s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`);

function el(tipo, clase, ...hijos) {
  const e = document.createElement(tipo);
  if (clase) e.className = clase;
  e.append(...hijos.map((h) => (h instanceof Node ? h : String(h))));
  return e;
}
const vacio = (texto) => el('p', 'vacio', texto);

function tabla(titulos, filas, numericas) {
  const clase = (i) => (numericas.includes(i) ? 'num' : '');
  const cabeza = titulos.map((t, i) => { const th = el('th', clase(i), t); th.scope = 'col'; return th; });
  return el('table', '', el('thead', '', el('tr', '', ...cabeza)),
    el('tbody', '', ...filas.map((f) => el('tr', '', ...f.map((v, i) => el('td', clase(i), v))))));
}

function barras(filas, total) {
  const tope = Math.max(...filas.map((f) => f.cantidad));
  return el('ul', 'barras', ...filas.map((f) => {
    const barra = el('i');
    barra.style.width = `${(100 * f.cantidad) / tope}%`;
    const valor = el('span', 'valor', num(f.cantidad));
    if (total) valor.append(el('span', '', `${Math.round((100 * f.cantidad) / total)} %`));
    return el('li', '', el('span', 'nombre', f.nombre), el('span', 'via', barra), valor);
  }));
}

function medidor(titulo, parte, base, nota) {
  const pct = base ? Math.round((100 * parte) / base) : null;
  const barra = el('i');
  barra.style.width = `${pct ?? 0}%`;
  return el('div', '', el('span', '', titulo), el('b', '', pct === null ? '–' : `${pct} %`),
    el('small', '', nota), el('div', 'via', barra));
}

// ---------- línea por día ----------

const svg = (tipo, atributos) => {
  const e = document.createElementNS('http://www.w3.org/2000/svg', tipo);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  return e;
};

function escala(max) {
  if (max <= 4) return { tope: 4, paso: 1 };
  const base = 10 ** Math.floor(Math.log10(max / 4));
  const paso = [1, 2, 5, 10].map((n) => n * base).find((p) => p * 4 >= max);
  return { tope: paso * Math.ceil(max / paso), paso };
}

function linea(caja, dias) {
  const ancho = caja.clientWidth, alto = 220, izq = 36, der = 10, arr = 10, aba = 26;
  const { tope, paso } = escala(Math.max(...dias.map((d) => d.activos)));
  const x = (i) => izq + (i * (ancho - izq - der)) / (dias.length - 1);
  const y = (v) => arr + (1 - v / tope) * (alto - arr - aba);
  const s = svg('svg', { viewBox: `0 0 ${ancho} ${alto}`, tabindex: 0, role: 'img',
    'aria-label': 'Personas que jugaron cada día. Con flechas recorrés los días. Abajo está la tabla.' });
  for (let v = 0; v <= tope; v += paso) {
    s.append(svg('line', { class: 'reja', x1: izq, x2: ancho - der, y1: y(v), y2: y(v) }));
    const t = svg('text', { x: izq - 8, y: y(v) + 4, 'text-anchor': 'end' });
    t.textContent = num(v);
    s.append(t);
  }
  const cada = Math.ceil((dias.length - 1) / Math.max(2, Math.floor((ancho - izq) / 90)));
  for (let i = dias.length - 1; i >= 0; i -= cada) {
    const t = svg('text', { x: x(i), y: alto - 6, 'text-anchor': i === dias.length - 1 ? 'end' : 'middle' });
    t.textContent = dia(dias[i].dia);
    s.append(t);
  }
  const guia = svg('line', { class: 'guia', y1: arr, y2: alto - aba, visibility: 'hidden' });
  const punto = svg('circle', { class: 'punto', r: 5 });
  s.append(guia, svg('polyline', { class: 'serie', points: dias.map((d, i) => `${x(i)},${y(d.activos)}`).join(' ') }), punto);

  let actual = dias.length - 1;
  const poner = (i) => { punto.setAttribute('cx', x(i)); punto.setAttribute('cy', y(dias[i].activos)); };
  const mostrar = (i) => {
    actual = Math.max(0, Math.min(dias.length - 1, i));
    const d = dias[actual], r = s.getBoundingClientRect(), globo = $('globo');
    poner(actual);
    guia.setAttribute('x1', x(actual)); guia.setAttribute('x2', x(actual));
    guia.setAttribute('visibility', 'visible');
    globo.replaceChildren(el('b', '', `${num(d.activos)} ${d.activos === 1 ? 'persona' : 'personas'}`),
      `${dia(d.dia)}, ${num(d.sesiones)} ${d.sesiones === 1 ? 'sesión' : 'sesiones'}`);
    globo.hidden = false;
    const medio = r.left + x(actual) - globo.offsetWidth / 2;
    globo.style.left = `${Math.max(8, Math.min(innerWidth - globo.offsetWidth - 8, medio))}px`;
    globo.style.top = `${Math.max(8, r.top + y(d.activos) - globo.offsetHeight - 14)}px`;
  };
  const ocultar = () => {
    $('globo').hidden = true;
    guia.setAttribute('visibility', 'hidden');
    actual = dias.length - 1;
    poner(actual);
  };
  const señalar = (ev) => mostrar(Math.round(((ev.clientX - s.getBoundingClientRect().left - izq) * (dias.length - 1)) / (ancho - izq - der)));
  s.addEventListener('pointermove', señalar);
  s.addEventListener('pointerdown', señalar);
  s.addEventListener('pointerleave', ocultar);
  s.addEventListener('focus', () => { if (s.matches(':focus-visible')) mostrar(actual); });
  s.addEventListener('blur', ocultar);
  s.addEventListener('keydown', (ev) => {
    const salto = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
    if (!salto) return;
    ev.preventDefault();
    mostrar(actual + salto);
  });
  poner(actual);
  caja.replaceChildren(s);
}

// ---------- pintar ----------

let datos;

function pintar() {
  const d = datos;
  $('dau').textContent = num(d.dau);
  const cifra = (titulo, valor, nota) => el('div', '', el('dt', '', titulo), el('dd', '', valor, el('small', '', nota)));
  $('cifras').replaceChildren(
    cifra('Jugaron en 30 días (MAU)', num(d.mau), 'personas distintas'),
    cifra('Jugadores nuevos', num(d.nuevos), `en ${d.dias} días`),
    cifra('Duración típica', minutos(d.duracion), `mediana de ${num(d.sesiones_cerradas)} sesiones`),
    cifra('Sesiones por persona', d.sesiones_usuario === null ? '–' : num(d.sesiones_usuario), `en ${d.dias} días`),
    cifra('Ingresos', plata(d.ingresos), d.simulado ? 'simulados, no es plata real' : `en ${d.dias} días`),
  );
  linea($('g-dias'), d.por_dia);
  $('tabla-dias').replaceChildren(tabla(
    ['Día', 'Jugaron', 'Nuevos', 'Sesiones', 'Juntadas', 'Pedidos', 'Errores'],
    [...d.por_dia].reverse().map((f) => [dia(f.dia), ...['activos', 'instalaciones', 'sesiones', 'juntadas', 'pedidos', 'errores'].map((k) => num(f[k]))]),
    [1, 2, 3, 4, 5, 6]));

  $('retencion').replaceChildren(el('div', 'tres', ...d.retencion.map((r) => medidor(
    r.dia === 1 ? 'Al otro día' : `A los ${r.dia} días`, r.vuelven, r.base,
    r.base ? `${num(r.vuelven)} de ${num(r.base)}` : 'Todavía sin datos'))));

  $('embudo').replaceChildren(d.embudo.length
    ? barras(d.embudo.map((f) => ({ nombre: `Nivel ${f.nivel}`, cantidad: f.cantidad })), d.embudo[0].cantidad)
    : vacio('Sin jugadores nuevos en este período.'));
  $('origenes').replaceChildren(d.origenes.length
    ? barras(d.origenes.map((f) => ({ ...f, nombre: { directo: 'Directo', amigo: 'Invitación', 'sin dato': 'Sin dato' }[f.nombre] ?? f.nombre })))
    : vacio('Sin jugadores nuevos en este período.'));
  $('dispositivos').replaceChildren(d.dispositivos.length ? barras(d.dispositivos) : vacio('Sin sesiones en este período.'));

  const a = d.anuncios;
  $('anuncios').replaceChildren(a.ofrecidos
    ? el('div', 'tres', medidor('Vistos', a.vistos, a.ofrecidos, `${num(a.vistos)} de ${num(a.ofrecidos)} ofrecidos`))
    : vacio('Sin anuncios en este período.'));
  $('compras').replaceChildren(d.compras.length
    ? tabla(['Producto', 'Compras', 'Total'], d.compras.map((c) => [c.producto, num(c.cantidad),
      c.moneda === 'ars' ? plata(c.monto) : `${num(c.monto)} monedas`]), [1, 2])
    : vacio('Sin compras en este período.'));
  $('errores').replaceChildren(d.errores.length
    ? tabla(['Error', 'Dónde', 'Veces', 'Personas', 'Último'], d.errores.map((e) => [e.mensaje, e.lugar, num(e.cantidad), num(e.usuarios),
      new Date(e.ultima * 1000).toLocaleString('es-AR', { timeZone: 'America/Argentina/Buenos_Aires', day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false })]), [2, 3, 4])
    : vacio('Ningún error en este período.'));
}

let pedido = 0;
async function cargar(dias) {
  const este = ++pedido;
  $('panel').setAttribute('aria-busy', 'true');
  for (const b of $('periodos').children) b.setAttribute('aria-pressed', String(+b.dataset.dias === dias));
  for (const que of ['diario', 'eventos']) $(`csv-${que}`).href = `/admin/${que}.csv?dias=${dias}`;
  try {
    const r = await fetch(`/admin/datos?dias=${dias}`);
    if (r.status === 401) { location.reload(); return; }
    if (!r.ok) throw new Error(r.status);
    const nuevos = await r.json();
    if (este !== pedido) return;
    datos = nuevos;
    $('panel').hidden = false;
    pintar();
    $('aviso').hidden = true;
  } catch {
    if (este !== pedido) return;
    $('aviso').textContent = 'No se pudieron cargar los datos. Tocá el período para reintentar.';
    $('aviso').hidden = false;
  }
  $('panel').removeAttribute('aria-busy');
}

$('periodos').addEventListener('click', (ev) => { if (ev.target.dataset.dias) cargar(+ev.target.dataset.dias); });
let ancho = innerWidth;
addEventListener('resize', () => {
  if (!datos || innerWidth === ancho) return;
  ancho = innerWidth;
  linea($('g-dias'), datos.por_dia);
});
cargar(30);
