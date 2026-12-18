/* The PC dashboard is restricted to loopback by the server. */
let token = '', currentUrl = '', urls = [], selectedEmulator = 'cemu', emulatorChanging = false;
const $ = id => document.getElementById(id);
const names = {up:'↑',down:'↓',left:'←',right:'→',a:'A',b:'B',x:'X',y:'Y',l:'L',r:'R',z:'Z',start:'START',walk:'SUAVE',c_up:'C ↑',c_down:'C ↓',c_left:'C ←',c_right:'C →'};
const emulators = {
  cemu: {label:'Cemu', game:'Super Smash Bros. for Wii U', profilesPath:'', slot:'Controller 2', help:'Reabre Input settings o reinicia Cemu. Para instalarlos manualmente, copia los XML de profiles/cemu a la carpeta indicada abajo. Usa la API Keyboard.'},
  dolphin: {label:'Dolphin', game:'Melee (GameCube) o Brawl (Wii)', profilesPath:'', slot:'el puerto 2', help:'Reabre Mandos o reinicia Dolphin. Para instalarlos manualmente, copia los INI de profiles/dolphin a la carpeta indicada abajo. Si usas Dolphin portátil, abre su carpeta de usuario y busca Config/Profiles/GCPad. Usa DInput/0/Keyboard Mouse.'}
};

function showEmulator(emulator) {
  if (!Object.hasOwn(emulators, emulator)) return;
  const changed = selectedEmulator !== emulator;
  selectedEmulator = emulator;
  const selected = emulators[emulator];
  $('emulator-select').value = emulator;
  $('emulator-game').textContent = selected.game;
  $('setup-label').textContent = `UNA SOLA VEZ · ${selected.label.toUpperCase()}`;
  $('setup-cemu').hidden = emulator !== 'cemu';
  $('setup-dolphin').hidden = emulator !== 'dolphin';
  $('profile-help-title').textContent = `Si ${selected.label} no ve los perfiles`;
  $('profile-help-text').textContent = selected.help;
  $('profile-path').textContent = selected.profilesPath ? `Carpeta de perfiles: ${selected.profilesPath}` : '';
  if (changed) {
    $('profile-result').textContent = '';
    $('install-profiles').disabled = false;
    $('install-profiles').textContent = 'Instalar perfiles ↗';
  }
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json', ...options.headers } });
  if (!response.ok) throw new Error(await response.text());
  return response;
}
function toast(message) {
  $('toast').textContent = message; $('toast').hidden = false;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => $('toast').hidden = true, 3000);
}
async function showUrl(url) {
  const parsed = new URL(url);
  currentUrl = parsed.host;
  $('phone-url').textContent = currentUrl;
  $('preview-link').href = parsed.origin + '/download/smash-pad.apk';
  const ip = new URL(url).hostname;
  const response = await api(`/api/qr?kind=apk&ip=${encodeURIComponent(ip)}`);
  $('qr').src = 'data:image/svg+xml;base64,' + btoa(await response.text());
}
async function refresh() {
  try {
    const state = await (await api('/api/status')).json();
    if (!emulatorChanging) showEmulator(state.emulator);
    const emulator = emulators[selectedEmulator];
    $('phone-name').textContent = state.connected ? `${state.client} conectado` : 'Tu Android';
    $('phone-pill').textContent = state.connected ? (state.fresh ? 'CONECTADO' : 'SIN SEÑAL') : 'ESPERANDO';
    $('phone-pill').className = `pill${state.connected && state.fresh ? '' : ' waiting'}`;
    $('connection-detail').textContent = state.connected ? (state.fresh ? `Mando listo para ${emulator.slot}` : 'Recuperando la conexión…') : 'Esperando al segundo jugador…';
    $('focus-note').textContent = state.error || (state.mode === 'test' ? `Modo prueba: los botones se ven aquí. Cambia a Jugar para controlar ${emulator.label}.` : state.active ? `Todo listo en ${emulator.label}. El celular ya controla al jugador 2.` : `Deja ${emulator.label} seleccionado para activar el mando.`);
    $('focus-note').classList.toggle('is-active', state.active);
    $('game-mode').classList.toggle('selected', state.mode === 'game');
    $('test-mode').classList.toggle('selected', state.mode === 'test');
    $('live-inputs').replaceChildren();
    if (!state.buttons.length) $('live-inputs').textContent = 'Pulsa botones en el celular para verlos aquí.';
    for (const action of state.buttons) {
      const badge = document.createElement('span'); badge.textContent = names[action] || action; $('live-inputs').append(badge);
    }
  } catch {
    $('phone-pill').textContent = 'SIN SERVIDOR'; $('phone-pill').className = 'pill waiting';
    $('connection-detail').textContent = 'Vuelve a abrir INICIAR.cmd en la PC.';
    $('focus-note').textContent = 'El servidor está desconectado.';
  }
}
async function init() {
  $('emulator-select').disabled = true;
  try {
    const response = await fetch('/api/bootstrap');
    if (!response.ok) throw new Error('Abre este panel en http://127.0.0.1:8765/ desde la PC.');
    const bootstrap = await response.json(); token = bootstrap.token; urls = bootstrap.urls;
    for (const emulator of Object.keys(emulators)) {
      if (typeof bootstrap.emulators?.[emulator]?.profilesPath === 'string') emulators[emulator].profilesPath = bootstrap.emulators[emulator].profilesPath;
    }
    if (typeof bootstrap.profilesPath === 'string' && Object.hasOwn(emulators, bootstrap.emulator)) emulators[bootstrap.emulator].profilesPath = bootstrap.profilesPath;
    showEmulator(bootstrap.emulator || 'cemu');
    $('emulator-select').disabled = false;
    $('pair-code').textContent = bootstrap.pairCode.slice(0,3) + ' ' + bootstrap.pairCode.slice(3);
    if (!urls.length) throw new Error('Conecta la PC a una red Wi-Fi y reinicia INICIAR.cmd.');
    await showUrl(urls[0]);
    if (urls.length > 1) {
      $('network').hidden = false;
      urls.forEach((url, i) => { const option = document.createElement('option'); option.value = i; option.textContent = `Red: ${new URL(url).hostname}`; $('network').append(option); });
      $('network').addEventListener('change', () => showUrl(urls[Number($('network').value)]).catch(error => toast(error.message)));
    }
    await refresh(); setInterval(refresh, 350);
  } catch (error) { $('phone-url').textContent = error.message; $('focus-note').textContent = error.message; }
}
$('copy-url').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(currentUrl); toast('Enlace copiado'); }
  catch { toast('Selecciona el enlace para copiarlo.'); }
});
for (const mode of ['game','test']) $('' + mode + '-mode').addEventListener('click', async () => {
  try { await api('/api/mode', { method:'POST', body:JSON.stringify({mode}) }); await refresh(); }
  catch (error) { toast(error.message); }
});
$('emulator-select').addEventListener('change', async () => {
  const emulator = $('emulator-select').value;
  const previous = selectedEmulator;
  emulatorChanging = true;
  $('emulator-select').disabled = true;
  $('install-profiles').disabled = true;
  try {
    await api('/api/emulator', {method:'POST', body:JSON.stringify({emulator})});
    showEmulator(emulator);
    toast(`Listo para ${emulators[emulator].label}. Carga sus perfiles antes de jugar.`);
  } catch (error) {
    showEmulator(previous);
    toast(error.message);
  } finally {
    emulatorChanging = false;
    $('emulator-select').disabled = false;
    $('install-profiles').disabled = false;
    await refresh();
  }
});
$('install-profiles').addEventListener('click', async () => {
  const button = $('install-profiles'); button.disabled = true;
  $('emulator-select').disabled = true;
  const emulator = selectedEmulator;
  try {
    const result = await (await api('/api/profiles', {method:'POST', body:'{}'})).json();
    const slots = emulator === 'dolphin' ? 'los puertos 1 y 2' : 'Controller 1 y Controller 2';
    const folder = result.files[0].replace(/[^\\/]+$/, '');
    emulators[emulator].profilesPath = folder;
    showEmulator(emulator);
    $('profile-result').textContent = `Perfiles instalados. Ahora cárgalos en ${slots} de ${emulators[emulator].label}. Carpeta: ${folder}`;
    button.textContent = 'Perfiles instalados ✓';
  } catch (error) { $('profile-result').textContent = error.message; button.disabled = false; }
  finally { $('emulator-select').disabled = false; }
});
init();
