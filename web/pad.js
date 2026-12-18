/* Full snapshots + heartbeat mean dropped connections cannot leave keys held. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const fragment = location.hash.slice(1);
  if (fragment) sessionStorage.setItem('smash-pad-key', fragment);
  const token = fragment || sessionStorage.getItem('smash-pad-key');
  const sources = new Map();
  let socket, sequence = 0, retryTimer, reconnects = 0, stopped = false;
  let vibration = localStorage.getItem('smash-pad-vibration') === 'yes', wakeLock;
  const sticks = [];

  function allButtons() { return [...new Set([...sources.values()].flat())].sort(); }
  function sendState() {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type:'state', seq:++sequence, buttons:allButtons()}));
  }
  function setSource(id, buttons) {
    if (buttons.length) sources.set(id, buttons); else sources.delete(id);
    sendState();
  }
  function clearControls() {
    sources.clear();
    document.querySelectorAll('.pressed').forEach(button => button.classList.remove('pressed'));
    sticks.forEach(stick => stick.reset());
    sendState();
  }
  function buzz() { if (vibration && navigator.vibrate) navigator.vibrate(8); }
  function overlay(title, message) {
    $('overlay-title').textContent = title; $('overlay-message').textContent = message;
    $('connection-overlay').hidden = false;
  }
  function updateStatus(data) {
    $('connection-light').className = 'online';
    $('pad-status').textContent = data.mode === 'test' ? 'Modo prueba' : data.active ? 'Listo para jugar' : 'Conectado';
    const emulator = data.emulator === 'dolphin' ? 'Dolphin' : 'Cemu';
    $('game-hint').textContent = data.error ? 'Revisa el panel de la PC.' : data.mode === 'test' ? 'Prueba los botones y míralos en la PC.' : data.active ? 'Jugador 2 activo · ¡A jugar!' : `Deja ${emulator} seleccionado en la PC.`;
  }
  function connect() {
    clearTimeout(retryTimer);
    if (!token) { stopped = true; overlay('Escanea el QR', 'Abre el panel en tu PC y escanea su QR para conectar este mando.'); return; }
    if (socket && socket.readyState < WebSocket.CLOSING) return;
    stopped = false;
    $('pad-status').textContent = 'Conectando…';
    socket = new WebSocket(`ws://${location.host}/ws?key=${encodeURIComponent(token)}`);
    socket.addEventListener('open', () => {
      reconnects = 0; sequence = 0; clearControls();
      $('connection-overlay').hidden = true;
      sendState();
    });
    socket.addEventListener('message', event => {
      let data; try { data = JSON.parse(event.data); } catch { return; }
      if (data.type === 'busy') { stopped = true; overlay('Mando ocupado', data.message); return; }
      if (data.type === 'ready' || data.type === 'pong') updateStatus(data);
      if (data.type === 'pong' && typeof data.t === 'number') $('latency').textContent = `${Math.max(0, Math.round(performance.now() - data.t))} ms`;
    });
    socket.addEventListener('close', () => {
      clearControls(); $('connection-light').className = ''; $('latency').textContent = '— ms';
      $('pad-status').textContent = 'Desconectado';
      if (stopped) return;
      overlay('Buscando la PC…', 'Mantén la zona Wi-Fi encendida y la PC conectada a ella. El mando se reconectará solo.');
      retryTimer = setTimeout(connect, Math.min(4000, 700 * ++reconnects));
    });
    socket.addEventListener('error', () => {});
  }

  document.querySelectorAll('.control-button').forEach(button => {
    const pointers = new Set();
    button.addEventListener('pointerdown', event => {
      event.preventDefault(); button.setPointerCapture(event.pointerId);
      pointers.add(event.pointerId); button.classList.add('pressed');
      setSource(`button:${event.pointerId}`, [button.dataset.key]); buzz();
    });
    const release = event => {
      pointers.delete(event.pointerId);
      if (!pointers.size) button.classList.remove('pressed');
      setSource(`button:${event.pointerId}`, []);
    };
    for (const name of ['pointerup','pointercancel','lostpointercapture']) button.addEventListener(name, release);
  });

  function joystick(elementId, knobId, prefix) {
    const element = $(elementId), knob = $(knobId);
    let pointer = null;
    function move(event) {
      if (event.pointerId !== pointer) return;
      const rect = element.getBoundingClientRect(), radius = rect.width / 2;
      const rawX = (event.clientX - rect.left - radius) / radius;
      const rawY = (event.clientY - rect.top - radius) / radius;
      const distance = Math.hypot(rawX, rawY);
      const scale = Math.min(1, distance) / (distance || 1);
      knob.style.transform = `translate(${rawX * scale * radius * .56}px, ${rawY * scale * radius * .56}px)`;
      const keys = [];
      if (distance > .18) {
        // Keyboard bindings use eight digital directions and a center dead zone.
        const angle = Math.atan2(rawY, rawX), x = Math.cos(angle), y = Math.sin(angle);
        if (x > .38) keys.push(`${prefix}right`);
        if (x < -.38) keys.push(`${prefix}left`);
        if (y > .38) keys.push(`${prefix}down`);
        if (y < -.38) keys.push(`${prefix}up`);
      }
      setSource(elementId, keys);
    }
    const stick = {reset() {pointer = null; knob.style.transform = 'translate(0px, 0px)'; element.classList.remove('engaged');}};
    sticks.push(stick);
    element.addEventListener('pointerdown', event => {
      event.preventDefault();
      if (pointer !== null) return;
      pointer = event.pointerId; element.setPointerCapture(pointer); element.classList.add('engaged'); move(event); buzz();
    });
    element.addEventListener('pointermove', move);
    const release = event => {
      if (event.pointerId !== pointer) return;
      stick.reset(); setSource(elementId, []);
    };
    for (const name of ['pointerup','pointercancel','lostpointercapture']) element.addEventListener(name, release);
  }
  joystick('main-stick','main-knob',''); joystick('c-stick','c-knob','c_');

  function showVibration() { $('vibration').textContent = `VIBRACIÓN: ${vibration ? 'SÍ' : 'NO'}`; }
  showVibration();
  $('vibration').addEventListener('click', () => {vibration = !vibration; localStorage.setItem('smash-pad-vibration', vibration ? 'yes' : 'no'); showVibration(); buzz();});
  $('fullscreen').addEventListener('click', async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
        if (screen.orientation?.lock) await screen.orientation.lock('landscape').catch(() => {});
      } else await document.exitFullscreen();
    } catch { $('game-hint').textContent = 'Gira el celular y oculta la barra de Chrome para tener más espacio.'; }
  });
  $('reconnect').addEventListener('click', () => {
    stopped = false;
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
    else connect();
  });
  async function keepAwake() {
    if ('wakeLock' in navigator && !document.hidden) {
      try { wakeLock = await navigator.wakeLock.request('screen'); } catch { /* LAN HTTP may not support this. */ }
    }
  }
  document.addEventListener('pointerdown', keepAwake, {once:true});
  document.addEventListener('contextmenu', event => event.preventDefault());
  document.addEventListener('visibilitychange', () => { clearControls(); if (!document.hidden) { keepAwake(); connect(); } });
  window.addEventListener('blur', clearControls);
  window.addEventListener('pagehide', () => { clearControls(); socket?.close(); wakeLock?.release(); });
  window.addEventListener('resize', clearControls);
  setInterval(() => { if (!document.hidden) sendState(); }, 200);
  setInterval(() => { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type:'ping', t:performance.now()})); }, 1000);
  connect();
})();
