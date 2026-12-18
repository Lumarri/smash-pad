# Smash Pad

App **Flutter para Android** que controla al jugador 2 en una PC Windows con **Cemu o Dolphin**. El jugador 1 usa su teclado y ambos miran la pantalla de la PC. Elige el emulador en el panel de Windows; la misma app Android sirve para los dos.

| Juego | Consola | Emulador |
|---|---|---|
| Super Smash Bros. Melee | GameCube | Dolphin |
| Super Smash Bros. Brawl | Wii | Dolphin |
| Super Smash Bros. for Wii U | Wii U | Cemu |

## Descargar o clonar

En [Releases](https://github.com/Lumarri/smash-pad/releases/latest) están el APK Android y **SmashPad-Windows-Portable-v1.1.0.zip**. El ZIP contiene el panel y la consola como ejecutables, Python/Tk y sus dependencias, servidor local, perfiles Cemu/Dolphin, archivos CMD y el APK Android. Extráelo completo y abre **INICIAR.cmd** o **SmashPad.exe**; no necesitas instalar Python.

Para trabajar con el código fuente puedes clonar el repositorio. En ese caso, descarga `SmashPad-Android.apk`, crea la carpeta `releases` y guarda el APK dentro para que el servidor también pueda ofrecerlo al teléfono.

```powershell
git clone https://github.com/Lumarri/smash-pad.git
cd smash-pad
.\INICIAR.cmd
```

El panel de PC requiere Python 3.11 o superior con Tk en Windows; el lanzador prepara las dependencias automáticamente. Para desarrollar o compilar el APK también necesitas Flutter y Android SDK, como se explica en `android_app/README.md`.

## Usar la zona Wi-Fi del Android

1. Activa **Zona Wi-Fi / Compartir Internet** en el Android y conecta la PC a esa zona. El teléfono puede seguir compartiendo sus datos móviles: los botones viajan directamente por la red local.
2. En la PC, ejecuta **INICIAR.cmd**. Se abre un panel de escritorio ligero, sin navegador, que muestra la IP, el código de seis dígitos, el emulador y la conexión del celular. Puedes cerrar Brave y minimizar este panel mientras juegas.
3. Instala `releases/SmashPad-Android.apk` en **ese mismo Android**. También puedes descargarlo desde `http://IP-DE-LA-PC:8765/download/smash-pad.apk` en el teléfono. Android puede pedirte permitir la instalación desde ese navegador.
4. Abre **Smash Pad**, escribe la IP de la PC y el código del panel, y pulsa **Conectar como jugador 2**. La app cambia a horizontal y mantiene la pantalla encendida.
5. Si no conecta, ejecuta **PERMITIR-RED.cmd** en la PC y acepta el aviso de administrador de Windows. Este archivo agrega una regla de Firewall para TCP 8765, solo desde la red local, incluyendo las zonas Wi-Fi que Windows clasifica como red pública. El asistente no ejecuta esa elevación automáticamente.
6. En **Emulador**, selecciona **Cemu** o **Dolphin**. El panel muestra la carpeta de perfiles del emulador elegido. La selección se conserva al reiniciar el servidor.
7. Pulsa **Instalar perfiles** y configúralos como se explica abajo. Usa **Probar mando** para ver las pulsaciones; luego vuelve a **Jugar**.

El código se regenera al reiniciar el servidor. Si cambia la IP al reconectar la zona Wi-Fi, detén y vuelve a iniciar Smash Pad y vuelve a emparejar en la app. Elige la dirección de Wi-Fi si el panel muestra varias redes.

## Panel ligero y consola

- **INICIAR.cmd:** panel nativo de Windows con selector de emulador, Jugar/Probar mando, pulsaciones en vivo, instalación de perfiles y botones para copiar IP/código. Usa Tk, incluido con Python; no carga Chromium ni una WebView. Si inicia el servidor, ambos comparten un proceso.
- **CONSOLA.cmd:** alternativa de texto. Pulsa **1** para Cemu, **2** para Dolphin, **3** para Jugar, **4** para Probar mando, **5** para instalar perfiles y **Q** para detener y salir. También puedes usar Ctrl+C.
- Minimiza el panel o la consola para seguir jugando. **Cerrar el panel o detener la consola apaga el servidor y libera las teclas.** `DETENER.cmd` también permite detenerlo desde fuera del panel.
- El paquete portátil incluye sus ejecutables y el runtime de Python. Conserva todos sus archivos juntos al moverlo. En una copia del código fuente, los lanzadores usan el Python de `.venv`. La app Android y la conexión por zona Wi-Fi siguen siendo las mismas.
- El panel web sigue disponible como respaldo en `http://127.0.0.1:8765/`, pero no hace falta abrirlo ni mantener un navegador activo. Para abrirlo de forma explícita, ejecuta `.venv\Scripts\python.exe launcher.py --web`.

## Configurar Cemu una sola vez

1. Selecciona **Cemu** en el panel y pulsa **Instalar perfiles**. El servidor busca Cemu mediante su acceso directo del escritorio e instala los perfiles XML en su carpeta de datos `controllerProfiles`. Conserva una copia si reemplaza un perfil de Smash Pad modificado.
2. En Cemu abre **Options → Input settings** y selecciona **Controller 1**. Carga el perfil `SmashPad-P1-Teclado`.
3. Selecciona **Controller 2** y carga `SmashPad-P2-Android`. Comprueba **Emulated controller: Wii U GamePad** para el jugador 1 y **Wii U Pro Controller** para el jugador 2. Ambos usan **API: Keyboard**, con un conjunto distinto de teclas para cada jugador.
4. Si los perfiles no aparecen, cierra y vuelve a abrir Input settings o reinicia Cemu. Para instalarlos manualmente, copia los dos archivos XML de `profiles/cemu` a `%APPDATA%\Cemu\controllerProfiles`. En una instalación portátil, usa `controllerProfiles` dentro de la carpeta de datos portátil de Cemu.
5. Abre **Super Smash Bros. for Wii U**, entra en **Smash** y activa al segundo jugador desde el celular. Deja Cemu seleccionado y mantén el modo **Jugar** en el panel.

## Configurar Dolphin una sola vez

1. Selecciona **Dolphin** en el panel y pulsa **Instalar perfiles**. Instala los perfiles INI en `Config/Profiles/GCPad` dentro de la carpeta de usuario de Dolphin. El panel muestra la ruta detectada.
2. En Dolphin abre **Mandos / Controllers** y activa **Mando estándar / Standard Controller** en los puertos GameCube **1** y **2**. Brawl también puede usar estos mandos GameCube.
3. En **Configurar** del puerto 1 carga `SmashPad-P1-Teclado`; en el puerto 2 carga `SmashPad-P2-Android`. Usa el dispositivo **DInput/0/Keyboard Mouse** en ambos.
4. Si no aparecen, reabre Mandos o reinicia Dolphin. Para una instalación manual copia los dos INI de `profiles/dolphin` a la carpeta indicada en el panel. En Dolphin portátil, abre su carpeta de usuario y busca `Config/Profiles/GCPad`.
5. Abre **Melee** o **Brawl**, entra en **Versus** y activa al jugador 2 desde el celular. Deja Dolphin seleccionado y mantén el modo **Jugar** en el panel.

Para cambiar de juego entre Cemu y Dolphin, cambia también el selector del panel. Instala y carga los perfiles del emulador elegido; los nombres son iguales, pero sus archivos tienen formatos distintos.

El celular se traduce a un conjunto de teclas separado del jugador 1. **No aparece como un mando Xbox ni necesita drivers.** El movimiento tiene ocho direcciones y no ofrece un eje analógico continuo. La palanca derecha, marcada **C** en la app, usa las teclas internas E, F, Q y X. El botón **Z** de la app corresponde al agarre: **ZL** en Cemu y **Z** en Dolphin.

| Acción | Teclado P1 | Celular P2 / tecla interna |
|---|---|---|
| Mover | WASD | Palanca / flechas |
| Ataque | J | A / T |
| Especial | K | B / Y |
| Saltar | Espacio, I | X, Y / G, B |
| Escudo | L, O | L, R / H, N |
| Agarrar | U | Z / R |
| Start | Enter | START / V |
| Palanca derecha (C) | 8, 5, 4, 6 | Palanca C / E, F, Q, X |

## Conexión y funcionamiento

- Un solo celular ocupa el puerto 2; el segundo que intente conectarse recibe un aviso.
- Las teclas se sueltan al desconectar el celular, cambiar de app, perder el foco del emulador o dejar de recibir estados durante 0,9 segundos. Los botones solo se inyectan con el emulador seleccionado en primer plano.
- Abre el emulador normalmente, sin administrador, para que Windows acepte las teclas. En modo prueba no se envían teclas a otras aplicaciones.
- La app mantiene la pantalla encendida mientras está visible. Al pasar a segundo plano o bloquear el celular, libera las teclas y pausa la conexión; al volver, reconecta sin mantener pulsaciones anteriores.
- `DETENER.cmd` apaga el servidor y libera las teclas. No se ejecuta automáticamente al iniciar Windows.
- No se incluye un emulador, un juego ni una ROM.

## Desarrollo y pruebas

La app Flutter está en `android_app`; sus pasos de compilación están en `android_app/README.md`. El APK de entrega está en `releases/SmashPad-Android.apk`.

El puente de PC necesita Python 3.11 o superior en Windows. `INICIAR.cmd` crea `.venv` e instala las dos dependencias. Node solo se usa para las pruebas de navegador del panel y del mando web de respaldo.

Para generar el ZIP portátil desde el código, primero guarda el APK compilado en `releases/SmashPad-Android.apk` con su archivo `.sha256`; instala `pyinstaller` en `.venv` y ejecuta `.venv\Scripts\python.exe packaging\build_windows.py`. El script empaqueta los dos ejecutables, el runtime y los recursos sin incluir la sesión local. `BUILD-INFO.json` identifica el commit usado para compilar.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd install
npm.cmd run test:browser
```

Las pruebas de navegador usan Microsoft Edge instalado y un servidor de prueba que no envía teclas reales. Cubren botones simultáneos, diagonales, palanca derecha, cancelaciones, reconexión, exclusión de un segundo mando, perfiles y tamaños de pantalla. `tests/native_input.py` comprueba SendInput con una ventana de prueba efímera.

Las pruebas físicas `tests/phone_smoke.py` y `tests/phone_hotspot.py` requieren ADB y un Android autorizado. Si hay varios dispositivos, selecciona uno con la variable de entorno `ANDROID_SERIAL`; con un solo dispositivo, ADB lo detecta. Estas pruebas leen la sesión local de `.runtime`, que no se sube al repositorio.

La app Android usa el mismo protocolo y los mismos perfiles. El emparejamiento por código está limitado a diez intentos por minuto. La ruta `/pad` conserva el mando web original como herramienta de respaldo; el APK implementa sus controles en Flutter y no usa una WebView.

Falta comprobar los controles dentro de los juegos en **Cemu y Dolphin**. Las pruebas del puente de teclado y de la conexión no sustituyen esa verificación dentro del juego.

Referencias de implementación: [configuración de mandos de Cemu](https://cemu.cfw.guide/controller-configuration), [código de Cemu](https://github.com/cemu-project/Cemu), [configuración de mandos de Dolphin](https://dolphin-emu.org/docs/guides/configuring-controllers/), [códigos físicos de Windows](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-keybdinput).
