// Guarda la pantalla del juego en el teléfono. Primero la red, así nunca
// queda una versión vieja; sin señal, lo guardado. Las jugadas van siempre al servidor.
const GUARDADO = 'juego-{{ version }}';
const ARCHIVOS = ['/', '/manifest.webmanifest'{% for a in archivos %}, '/static/{{ a }}'{% endfor %}];

addEventListener('install', (ev) => {
  ev.waitUntil(caches.open(GUARDADO).then((c) => c.addAll(ARCHIVOS)).then(() => skipWaiting()));
});
addEventListener('activate', (ev) => {
  ev.waitUntil(caches.keys()
    .then((todos) => Promise.all(todos.filter((k) => k.startsWith('juego-') && k !== GUARDADO).map((k) => caches.delete(k))))
    .then(() => clients.claim()));
});
addEventListener('fetch', (ev) => {
  const url = new URL(ev.request.url);
  if (ev.request.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname !== '/' && !ARCHIVOS.includes(url.pathname)) return;
  ev.respondWith(fetch(ev.request).catch(async () => (await caches.match(url.pathname)) ?? Response.error()));
});
