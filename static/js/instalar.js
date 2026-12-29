// Instalación en el teléfono (PWA).
const $ = (id) => document.getElementById(id);
const instalada = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
let invitacion = null;

if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => { /* sin https no hay instalación */ });

addEventListener('beforeinstallprompt', (ev) => {
  ev.preventDefault();
  invitacion = ev;
  $('instalar').hidden = false;
});
addEventListener('appinstalled', () => { $('instalar').hidden = true; });
$('instalar').addEventListener('click', async () => {
  await invitacion?.prompt();
  invitacion = null;
  $('instalar').hidden = true;
});
const esIphone = /iPhone|iPad/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
$('instalar-iphone').hidden = instalada || !esIphone;
