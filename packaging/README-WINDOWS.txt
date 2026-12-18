SMASH PAD - WINDOWS PORTATIL + ANDROID

1. Extrae todo el ZIP en una carpeta normal, por ejemplo en el Escritorio.
2. Abre INICIAR.cmd o SmashPad.exe para usar el panel de escritorio.
   Para usar solo texto, abre CONSOLA.cmd o SmashPad-Consola.exe.
3. Activa la zona Wi-Fi de tu Android y conecta la PC a esa zona.
4. Instala releases/SmashPad-Android.apk en el telefono.
5. En la app Android escribe la IP y el codigo que muestra el panel de PC.
6. Elige Cemu o Dolphin e instala/carga sus perfiles para los jugadores 1 y 2.

Este paquete incluye Python, Tk, servidor local, dependencias, perfiles de
Cemu/Dolphin, panel de escritorio, consola, panel web opcional y APK Android.
No necesitas instalar Python ni mantener un navegador abierto.

Minimiza el panel mientras juegas. Cerrar el panel detiene el mando.
DETENER.cmd tambien apaga el servidor y libera las teclas.

Si el telefono no conecta y Windows bloquea la red, puedes ejecutar
PERMITIR-RED.cmd y aceptar el aviso de Windows. Prepara el puerto TCP 8765
para los dos ejecutables y solo para la red local. Si mueves esta carpeta,
vuelve a ejecutar ese archivo si la regla anterior ya no coincide.

Conserva todos los archivos del paquete juntos. Los DLL y las carpetas son
necesarios. La configuracion local se guarda en .runtime al iniciar.
El APK ya esta dentro de releases y se puede descargar tambien desde
http://IP-DE-LA-PC:8765/download/smash-pad.apk con el navegador del Android.

Controles P1: WASD mover; J atacar; K especial; Espacio/I saltar;
L/O escudo; U agarrar; Enter pausa; 8/5/4/6 palanca derecha.
El jugador 2 usa los botones y las dos palancas del Android.
Movimiento digital de ocho direcciones. Falta verificar una partida
dentro de los juegos. No incluye emuladores ni juegos.

Codigo fuente y versiones: https://github.com/Lumarri/smash-pad
