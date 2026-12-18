# Smash Pad para Android

App Flutter para usar el Android como mando táctil del jugador 2 en **Cemu o Dolphin**. Cemu corresponde a **Super Smash Bros. for Wii U**; Dolphin, a **Melee (GameCube)** y **Brawl (Wii)**. El jugador 1 usa el teclado de Windows. Toda la interfaz del mando está implementada con widgets y dibujo de Flutter; se comunica con el servidor de PC por WebSocket.

## Conectar

1. Activa la zona Wi-Fi del Android y conecta la PC a ella. Los datos móviles pueden seguir compartiéndose.
2. En la PC ejecuta `INICIAR.cmd` desde la carpeta superior. El panel muestra la IP y un código de seis dígitos.
3. Instala el APK y abre **Smash Pad**. Escribe la IP y el código del panel. Pulsa **Conectar como jugador 2**.
4. La app cambia a horizontal, mantiene la pantalla encendida y muestra el mando. En el panel de la PC elige **Cemu** o **Dolphin** y pulsa **Instalar perfiles**. La misma app Android funciona con ambos y conserva sus controles.
5. En **Cemu → Options → Input settings**, carga `SmashPad-P1-Teclado` en **Controller 1** como **Wii U GamePad** y `SmashPad-P2-Android` en **Controller 2** como **Wii U Pro Controller**. Ambos usan API **Keyboard**.
6. En **Dolphin → Mandos**, activa **Mando estándar** en los puertos GameCube **1** y **2** y carga esos mismos nombres de perfil en sus puertos respectivos. Ambos usan **DInput/0/Keyboard Mouse**. El README de la carpeta superior explica las carpetas y la instalación manual.

La app recuerda el último emparejamiento en preferencias privadas de Android. Después de reiniciar el servidor de PC, vuelve a escribir su código nuevo. La palanca usa ocho direcciones con el puente de teclado de la PC y no ofrece un eje analógico continuo.

## Compilar

Requiere Flutter 3.47 / Dart 3.13 y Android SDK 36. La compilación entregada es ARM64 y funciona en el moto g24 power conectado.

```powershell
flutter pub get
flutter analyze
flutter test
flutter build apk --release --target-platform android-arm64
```

APK: `build/app/outputs/flutter-apk/app-release.apk`. Para incluir Android de 32 bits y emuladores x86, ejecuta `flutter build apk --release` sin `--target-platform`.

Para uso personal, el APK release se firma con la clave de desarrollo local de Flutter. La app pide acceso a Internet para conectar al servidor local; no contiene servicios de nube ni cuentas. El destino Android es API 36. Se incluye el manejo del permiso de red local para una futura migración a target API 37.

## Verificación

Las pruebas comprueban emparejamiento, códigos incorrectos, ocupación del mando, pulsaciones simultáneas, liberación al pasar a segundo plano, reconexión y distribución en cuatro tamaños. La carpeta `lib` contiene el cliente de red y la interfaz. `MainActivity.kt` mantiene la pantalla encendida y guarda la última conexión.

Falta comprobar los controles dentro de los juegos en **Cemu y Dolphin**. El mando web de respaldo sigue disponible en `/pad`; la app Android usa controles Flutter nativos.
