import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'pad_client.dart';

const padLime = Color(0xffc7f464);
const padBlue = Color(0xff8eb6ff);
const padMuted = Color(0xff929eb0);
const padBackground = Color(0xff111318);

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const SmashPadApp());
}

class SmashPadApp extends StatefulWidget {
  const SmashPadApp({super.key, this.client});
  final PadClient? client;
  @override
  State<SmashPadApp> createState() => _SmashPadAppState();
}

class _SmashPadAppState extends State<SmashPadApp> with WidgetsBindingObserver {
  late final PadClient client = widget.client ?? PadClient();
  bool _game = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    client.addListener(_updateOrientation);
    unawaited(client.loadSettings());
  }

  void _updateOrientation() {
    if (_game == client.showController) return;
    _game = client.showController;
    unawaited(
      SystemChrome.setPreferredOrientations(
        _game
            ? [
                DeviceOrientation.landscapeLeft,
                DeviceOrientation.landscapeRight,
              ]
            : DeviceOrientation.values,
      ),
    );
    unawaited(
      SystemChrome.setEnabledSystemUIMode(
        _game ? SystemUiMode.immersiveSticky : SystemUiMode.edgeToEdge,
      ),
    );
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      client.resume();
    } else if (client.showController) {
      client.suspend();
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    client.removeListener(_updateOrientation);
    if (widget.client == null) client.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Smash Pad',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      brightness: Brightness.dark,
      scaffoldBackgroundColor: padBackground,
      colorScheme: ColorScheme.fromSeed(
        seedColor: padLime,
        brightness: Brightness.dark,
        primary: padLime,
        surface: const Color(0xff1c2029),
      ),
      fontFamily: 'Roboto',
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: const Color(0xff11151c),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: Color(0xff343c49)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: Color(0xff343c49)),
        ),
      ),
    ),
    home: AnimatedBuilder(
      animation: client,
      builder: (context, _) => PopScope<void>(
        canPop: !client.showController,
        onPopInvokedWithResult: (didPop, result) {
          if (!didPop) client.disconnect();
        },
        child: client.showController
            ? ControllerScreen(client: client)
            : PairingScreen(client: client),
      ),
    ),
  );
}

class PadBrand extends StatelessWidget {
  const PadBrand({super.key, this.player = false});
  final bool player;
  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(
        width: 31,
        height: 31,
        decoration: BoxDecoration(
          color: padLime,
          borderRadius: BorderRadius.circular(9),
        ),
        child: const Icon(Icons.bolt_rounded, color: padBackground, size: 29),
      ),
      const SizedBox(width: 9),
      const Text(
        'SMASH',
        style: TextStyle(
          fontSize: 17,
          fontWeight: FontWeight.w900,
          letterSpacing: -.7,
        ),
      ),
      const Text(
        'PAD',
        style: TextStyle(
          fontSize: 17,
          fontWeight: FontWeight.w300,
          letterSpacing: -.7,
        ),
      ),
      if (player) ...[
        const SizedBox(width: 10),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
          decoration: BoxDecoration(
            color: const Color(0xff2c3340),
            borderRadius: BorderRadius.circular(4),
          ),
          child: const Text(
            'P2',
            style: TextStyle(fontSize: 9, fontWeight: FontWeight.bold),
          ),
        ),
      ],
    ],
  );
}

class PairingScreen extends StatefulWidget {
  const PairingScreen({super.key, required this.client});
  final PadClient client;
  @override
  State<PairingScreen> createState() => _PairingScreenState();
}

class _PairingScreenState extends State<PairingScreen> {
  final host = TextEditingController();
  final code = TextEditingController();

  @override
  void initState() {
    super.initState();
    host.text = widget.client.savedAddress?.label ?? '';
  }

  @override
  void didUpdateWidget(covariant PairingScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (host.text.isEmpty && widget.client.savedAddress != null) {
      host.text = widget.client.savedAddress!.label;
    }
  }

  @override
  void dispose() {
    host.dispose();
    code.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final client = widget.client;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 25, vertical: 25),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      PadBrand(),
                      Text(
                        'ANDROID · JUGADOR 2',
                        style: TextStyle(
                          fontSize: 9,
                          letterSpacing: 1.5,
                          color: padMuted,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 35),
                  const Text(
                    'TU ZONA WI-FI. TU PARTIDA.',
                    style: TextStyle(
                      color: padLime,
                      fontSize: 9,
                      letterSpacing: 1.8,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 12),
                  const Text(
                    'Tu celular.\nTu segundo mando.',
                    style: TextStyle(
                      fontSize: 39,
                      height: 1.08,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -1.9,
                    ),
                  ),
                  const SizedBox(height: 17),
                  const Text(
                    'Comparte Internet con tu PC y juega en Cemu o Dolphin.',
                    style: TextStyle(
                      color: padMuted,
                      fontSize: 13,
                      height: 1.6,
                    ),
                  ),
                  const SizedBox(height: 26),
                  Container(
                    padding: const EdgeInsets.all(21),
                    decoration: BoxDecoration(
                      color: const Color(0xff1c2029),
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: const Color(0xff303744)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Row(
                          children: [
                            Icon(
                              Icons.wifi_tethering_rounded,
                              color: padBlue,
                              size: 21,
                            ),
                            SizedBox(width: 10),
                            Text(
                              'Conecta con tu PC',
                              style: TextStyle(
                                fontSize: 17,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 19),
                        TextField(
                          key: const ValueKey('host-field'),
                          controller: host,
                          enabled: !client.connecting,
                          autocorrect: false,
                          enableSuggestions: false,
                          keyboardType: TextInputType.url,
                          textInputAction: TextInputAction.next,
                          decoration: InputDecoration(
                            labelText: 'IP de la PC',
                            hintText: '192.168.43.100',
                            suffixIcon: IconButton(
                              tooltip: 'Pegar dirección o enlace',
                              icon: const Icon(
                                Icons.content_paste_rounded,
                                size: 19,
                              ),
                              onPressed: () async {
                                final data = await Clipboard.getData(
                                  Clipboard.kTextPlain,
                                );
                                if (mounted && data?.text != null) {
                                  host.text = data!.text!.trim();
                                }
                              },
                            ),
                          ),
                        ),
                        const SizedBox(height: 17),
                        TextField(
                          key: const ValueKey('code-field'),
                          controller: code,
                          enabled: !client.connecting,
                          keyboardType: TextInputType.number,
                          textInputAction: TextInputAction.done,
                          inputFormatters: [
                            FilteringTextInputFormatter.digitsOnly,
                            LengthLimitingTextInputFormatter(6),
                          ],
                          style: const TextStyle(
                            letterSpacing: 5,
                            fontSize: 21,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Código de la PC',
                            hintText: '000000',
                            helperText:
                                'Aparece en el panel de Smash Pad en Windows.',
                            helperStyle: TextStyle(fontSize: 10),
                          ),
                          onSubmitted: (_) {
                            if (!client.connecting) {
                              unawaited(client.connect(host.text, code.text));
                            }
                          },
                        ),
                        const SizedBox(height: 22),
                        SizedBox(
                          width: double.infinity,
                          height: 52,
                          child: FilledButton(
                            key: const ValueKey('connect-button'),
                            style: FilledButton.styleFrom(
                              backgroundColor: padLime,
                              foregroundColor: const Color(0xff20300d),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(12),
                              ),
                            ),
                            onPressed: client.connecting
                                ? null
                                : () {
                                    FocusScope.of(context).unfocus();
                                    unawaited(
                                      client.connect(host.text, code.text),
                                    );
                                  },
                            child: client.connecting
                                ? const SizedBox(
                                    width: 21,
                                    height: 21,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                    ),
                                  )
                                : const Row(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    children: [
                                      Text(
                                        'Conectar como jugador 2',
                                        style: TextStyle(
                                          fontSize: 14,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                      SizedBox(width: 15),
                                      Icon(
                                        Icons.arrow_forward_rounded,
                                        size: 20,
                                      ),
                                    ],
                                  ),
                          ),
                        ),
                        if (client.message.isNotEmpty)
                          Padding(
                            padding: const EdgeInsets.only(top: 16),
                            child: Text(
                              client.message,
                              style: const TextStyle(
                                color: Color(0xffffbd9d),
                                fontSize: 12,
                                height: 1.5,
                              ),
                            ),
                          ),
                        if (client.savedAddress != null)
                          const Padding(
                            padding: EdgeInsets.only(top: 15),
                            child: Text(
                              'Ya emparejado: puedes dejar el código vacío para reconectar.',
                              style: TextStyle(
                                fontSize: 10,
                                color: padMuted,
                                height: 1.6,
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 24),
                  const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(
                        Icons.desktop_windows_rounded,
                        size: 17,
                        color: padMuted,
                      ),
                      SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          'En tu PC abre INICIAR.cmd. Mantén la PC conectada a la zona Wi-Fi de este Android.',
                          style: TextStyle(
                            color: padMuted,
                            fontSize: 11,
                            height: 1.7,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 27),
                  const Text(
                    'CONEXIÓN LOCAL  ·  SIN CUENTAS  ·  HECHO CON FLUTTER',
                    style: TextStyle(
                      fontSize: 8,
                      color: Color(0xff627086),
                      letterSpacing: 1,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class ControllerScreen extends StatefulWidget {
  const ControllerScreen({super.key, required this.client});
  final PadClient client;
  @override
  State<ControllerScreen> createState() => _ControllerScreenState();
}

class _ControllerScreenState extends State<ControllerScreen> {
  bool vibration = false;

  Widget button(
    String action,
    String label, {
    required double width,
    required double height,
    Color color = const Color(0xff303947),
    Color foreground = const Color(0xffe2e9f4),
    bool circular = false,
    String? caption,
    double letterSize = 22,
  }) {
    return GameButton(
      key: ValueKey('$action-${widget.client.inputRevision}'),
      action: action,
      label: label,
      caption: caption,
      width: width,
      height: height,
      color: color,
      foreground: foreground,
      circular: circular,
      letterSize: letterSize,
      onInput: (pointer, down) {
        widget.client.setSource('$action:$pointer', down ? {action} : {});
        if (down && vibration) unawaited(HapticFeedback.lightImpact());
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final client = widget.client;
    return Scaffold(
      body: SafeArea(
        child: Stack(
          children: [
            Center(
              child: FittedBox(
                fit: BoxFit.contain,
                child: SizedBox(
                  width: 844,
                  height: 390,
                  child: DecoratedBox(
                    decoration: const BoxDecoration(
                      gradient: RadialGradient(
                        center: Alignment.bottomCenter,
                        radius: 1.7,
                        colors: [Color(0xff1b2533), padBackground],
                      ),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 21),
                      child: Column(
                        children: [
                          SizedBox(
                            height: 52,
                            child: Row(
                              children: [
                                const PadBrand(player: true),
                                const Spacer(),
                                Container(
                                  width: 6,
                                  height: 6,
                                  decoration: BoxDecoration(
                                    color: client.connected
                                        ? padLime
                                        : Colors.orange,
                                    shape: BoxShape.circle,
                                  ),
                                ),
                                const SizedBox(width: 8),
                                Text(
                                  client.testMode
                                      ? 'Modo prueba'
                                      : client.emulatorActive
                                      ? 'Listo para jugar'
                                      : 'Conectado',
                                  style: const TextStyle(
                                    fontSize: 10,
                                    color: Color(0xffc3cbd8),
                                  ),
                                ),
                                const SizedBox(width: 14),
                                Text(
                                  '${client.latencyMs ?? '—'} ms',
                                  style: const TextStyle(
                                    fontSize: 9,
                                    color: padMuted,
                                  ),
                                ),
                                const SizedBox(width: 10),
                                IconButton(
                                  tooltip: 'Desconectar',
                                  onPressed: client.disconnect,
                                  icon: const Icon(
                                    Icons.logout_rounded,
                                    size: 19,
                                    color: padMuted,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const Divider(height: 1, color: Color(0xff272e39)),
                          Padding(
                            padding: const EdgeInsets.only(top: 13),
                            child: Row(
                              children: [
                                button(
                                  'l',
                                  'L',
                                  caption: 'ESCUDO',
                                  width: 218,
                                  height: 38,
                                  letterSize: 17,
                                ),
                                const Spacer(),
                                button(
                                  'start',
                                  'START  Ⅱ',
                                  width: 141,
                                  height: 32,
                                  letterSize: 10,
                                ),
                                const Spacer(),
                                button(
                                  'z',
                                  'Z',
                                  caption: 'AGARRAR',
                                  width: 166,
                                  height: 38,
                                  color: const Color(0xff393329),
                                  foreground: const Color(0xffedcb79),
                                  letterSize: 17,
                                ),
                                const Spacer(),
                                button(
                                  'r',
                                  'R',
                                  caption: 'ESCUDO',
                                  width: 218,
                                  height: 38,
                                  letterSize: 17,
                                ),
                              ],
                            ),
                          ),
                          Expanded(
                            child: Row(
                              children: [
                                SizedBox(
                                  width: 271,
                                  child: Column(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    children: [
                                      const Text(
                                        'MOVER    ·    8 DIRECCIONES',
                                        style: TextStyle(
                                          fontSize: 8,
                                          color: padMuted,
                                          letterSpacing: 1.5,
                                        ),
                                      ),
                                      const SizedBox(height: 12),
                                      PadStick(
                                        key: ValueKey(
                                          'move-${client.inputRevision}',
                                        ),
                                        size: 181,
                                        onChanged: (actions) => client
                                            .setSource('main-stick', actions),
                                      ),
                                      const SizedBox(height: 13),
                                      const Text(
                                        'Desliza para mover · Centro: detener',
                                        style: TextStyle(
                                          color: Color(0xff718198),
                                          fontSize: 8,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                Expanded(
                                  child: Column(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    children: [
                                      const SizedBox(height: 12),
                                      const Text(
                                        'ATAQUES SMASH',
                                        style: TextStyle(
                                          fontSize: 7,
                                          color: Color(0xffb4a175),
                                          letterSpacing: 1.5,
                                        ),
                                      ),
                                      const SizedBox(height: 14),
                                      PadStick(
                                        key: ValueKey(
                                          'c-stick-${client.inputRevision}',
                                        ),
                                        size: 99,
                                        cStick: true,
                                        onChanged: (actions) => client
                                            .setSource('c-stick', actions),
                                      ),
                                      const SizedBox(height: 17),
                                      const Text(
                                        'MIRA LA PANTALLA\nDE TU PC',
                                        textAlign: TextAlign.center,
                                        style: TextStyle(
                                          fontSize: 7,
                                          color: Color(0xff5e6e85),
                                          letterSpacing: 1.6,
                                          height: 1.7,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                SizedBox(
                                  width: 292,
                                  child: Center(
                                    child: SizedBox(
                                      width: 260,
                                      height: 219,
                                      child: Stack(
                                        children: [
                                          Positioned(
                                            left: 46,
                                            top: 16,
                                            child: button(
                                              'x',
                                              'X',
                                              caption: 'SALTAR',
                                              width: 74,
                                              height: 74,
                                              circular: true,
                                              letterSize: 24,
                                            ),
                                          ),
                                          Positioned(
                                            right: 14,
                                            top: 0,
                                            child: button(
                                              'y',
                                              'Y',
                                              caption: 'SALTAR',
                                              width: 74,
                                              height: 74,
                                              circular: true,
                                              letterSize: 24,
                                              color: const Color(0xff9bbdf5),
                                              foreground: const Color(
                                                0xff304b78,
                                              ),
                                            ),
                                          ),
                                          Positioned(
                                            left: 15,
                                            bottom: 5,
                                            child: button(
                                              'b',
                                              'B',
                                              caption: 'ESPECIAL',
                                              width: 77,
                                              height: 77,
                                              circular: true,
                                              letterSize: 28,
                                              color: const Color(0xffeba187),
                                              foreground: const Color(
                                                0xff713d2d,
                                              ),
                                            ),
                                          ),
                                          Positioned(
                                            right: 14,
                                            bottom: 13,
                                            child: button(
                                              'a',
                                              'A',
                                              caption: 'ATACAR',
                                              width: 103,
                                              height: 103,
                                              circular: true,
                                              letterSize: 37,
                                              color: padLime,
                                              foreground: const Color(
                                                0xff2d4515,
                                              ),
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const Divider(height: 1, color: Color(0xff272e39)),
                          SizedBox(
                            height: 30,
                            child: Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    client.message,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: const TextStyle(
                                      fontSize: 8,
                                      color: padMuted,
                                    ),
                                  ),
                                ),
                                TextButton(
                                  onPressed: () =>
                                      setState(() => vibration = !vibration),
                                  child: Text(
                                    'VIBRACIÓN: ${vibration ? 'SÍ' : 'NO'}',
                                    style: const TextStyle(
                                      fontSize: 7,
                                      color: padMuted,
                                      letterSpacing: 1,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
            if (!client.connected)
              Positioned.fill(
                child: ColoredBox(
                  color: const Color(0xec111318),
                  child: Center(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const SizedBox(
                            width: 28,
                            height: 28,
                            child: CircularProgressIndicator(
                              color: padLime,
                              strokeWidth: 2,
                            ),
                          ),
                          const SizedBox(height: 18),
                          const Text(
                            'Buscando tu PC…',
                            style: TextStyle(
                              fontSize: 25,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 10),
                          Text(
                            client.message,
                            textAlign: TextAlign.center,
                            style: const TextStyle(
                              color: padMuted,
                              fontSize: 12,
                            ),
                          ),
                          const SizedBox(height: 12),
                          TextButton(
                            onPressed: client.disconnect,
                            child: const Text(
                              'Cambiar IP o código',
                              style: TextStyle(color: padLime),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class GameButton extends StatefulWidget {
  const GameButton({
    super.key,
    required this.action,
    required this.label,
    required this.width,
    required this.height,
    required this.color,
    required this.foreground,
    required this.onInput,
    required this.letterSize,
    this.caption,
    this.circular = false,
  });
  final String action, label;
  final String? caption;
  final double width, height, letterSize;
  final Color color, foreground;
  final bool circular;
  final void Function(int pointer, bool down) onInput;
  @override
  State<GameButton> createState() => _GameButtonState();
}

class _GameButtonState extends State<GameButton> {
  final Set<int> pointers = {};
  void release(PointerEvent event) {
    if (!pointers.remove(event.pointer)) return;
    widget.onInput(event.pointer, false);
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final pressed = pointers.isNotEmpty;
    final radius = BorderRadius.circular(widget.circular ? widget.width : 11);
    return Semantics(
      button: true,
      label: '${widget.label} ${widget.caption ?? ''}',
      child: Listener(
        behavior: HitTestBehavior.opaque,
        onPointerDown: (event) {
          pointers.add(event.pointer);
          widget.onInput(event.pointer, true);
          setState(() {});
        },
        onPointerUp: release,
        onPointerCancel: release,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 35),
          width: widget.width,
          height: widget.height,
          transform: Matrix4.translationValues(0, pressed ? 3 : 0, 0),
          decoration: BoxDecoration(
            borderRadius: radius,
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
                Color.lerp(widget.color, Colors.white, pressed ? .3 : .1)!,
                widget.color,
              ],
            ),
            border: Border.all(
              color: Color.lerp(widget.color, Colors.white, .3)!,
              width: 1.1,
            ),
            boxShadow: pressed
                ? []
                : [
                    const BoxShadow(
                      color: Color(0x66000000),
                      offset: Offset(0, 4),
                      blurRadius: 2,
                    ),
                  ],
          ),
          child: widget.circular
              ? Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(
                      widget.label,
                      style: TextStyle(
                        color: widget.foreground,
                        fontSize: widget.letterSize,
                        fontWeight: FontWeight.w800,
                        height: 1.1,
                      ),
                    ),
                    if (widget.caption != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(
                          widget.caption!,
                          style: TextStyle(
                            color: widget.foreground.withValues(alpha: .7),
                            fontSize: 7,
                            letterSpacing: 1,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                  ],
                )
              : Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(
                      widget.label,
                      style: TextStyle(
                        color: widget.foreground,
                        fontSize: widget.letterSize,
                        fontWeight: FontWeight.w700,
                        letterSpacing: widget.action == 'start' ? 1.5 : 0,
                      ),
                    ),
                    if (widget.caption != null) ...[
                      const SizedBox(width: 13),
                      Text(
                        widget.caption!,
                        style: TextStyle(
                          color: widget.foreground.withValues(alpha: .65),
                          fontSize: 8,
                          letterSpacing: 1.5,
                        ),
                      ),
                    ],
                  ],
                ),
        ),
      ),
    );
  }
}

class PadStick extends StatefulWidget {
  const PadStick({
    super.key,
    required this.size,
    required this.onChanged,
    this.cStick = false,
  });
  final double size;
  final bool cStick;
  final ValueChanged<Set<String>> onChanged;
  @override
  State<PadStick> createState() => _PadStickState();
}

class _PadStickState extends State<PadStick> {
  int? pointer;
  Offset offset = Offset.zero;
  void move(PointerEvent event) {
    if (event.pointer != pointer) return;
    final raw =
        (event.localPosition - Offset(widget.size / 2, widget.size / 2)) /
        (widget.size / 2);
    final distance = raw.distance;
    final unit = distance == 0 ? Offset.zero : raw / distance;
    final prefix = widget.cStick ? 'c_' : '';
    final actions = <String>{};
    if (distance > .18) {
      if (unit.dx > .38) actions.add('${prefix}right');
      if (unit.dx < -.38) actions.add('${prefix}left');
      if (unit.dy > .38) actions.add('${prefix}down');
      if (unit.dy < -.38) actions.add('${prefix}up');
    }
    setState(() => offset = unit * math.min(distance, 1) * widget.size * .28);
    widget.onChanged(actions);
  }

  void release(PointerEvent event) {
    if (event.pointer != pointer) return;
    pointer = null;
    setState(() => offset = Offset.zero);
    widget.onChanged({});
  }

  @override
  Widget build(BuildContext context) => Semantics(
    label: widget.cStick ? 'Palanca derecha (C)' : 'Palanca de movimiento',
    child: Listener(
      behavior: HitTestBehavior.opaque,
      onPointerDown: (event) {
        if (pointer != null) return;
        pointer = event.pointer;
        move(event);
      },
      onPointerMove: move,
      onPointerUp: release,
      onPointerCancel: release,
      child: SizedBox(
        width: widget.size,
        height: widget.size,
        child: CustomPaint(
          painter: _StickPainter(offset, widget.cStick, pointer != null),
        ),
      ),
    ),
  );
}

class _StickPainter extends CustomPainter {
  const _StickPainter(this.offset, this.cStick, this.engaged);
  final Offset offset;
  final bool cStick, engaged;
  @override
  void paint(Canvas canvas, Size size) {
    final center = size.center(Offset.zero), radius = size.width / 2;
    final base = cStick ? const Color(0xff25231e) : const Color(0xff1b2330);
    final line = cStick ? const Color(0xff655332) : const Color(0xff3e4b60);
    canvas.drawCircle(center, radius - 1, Paint()..color = base);
    for (final factor in [1.0, .83, .42]) {
      canvas.drawCircle(
        center,
        (radius - 1) * factor,
        Paint()
          ..color = line
          ..style = PaintingStyle.stroke
          ..strokeWidth = factor == .83 ? 3 : 1,
      );
    }
    canvas.drawLine(
      Offset(radius, radius * .2),
      Offset(radius, radius * 1.8),
      Paint()..color = line.withValues(alpha: .3),
    );
    canvas.drawLine(
      Offset(radius * .2, radius),
      Offset(radius * 1.8, radius),
      Paint()..color = line.withValues(alpha: .3),
    );
    final arrows = ['↑', '→', '↓', '←'];
    final positions = [
      Offset(radius, radius * .13),
      Offset(radius * 1.86, radius),
      Offset(radius, radius * 1.87),
      Offset(radius * .13, radius),
    ];
    for (var i = 0; i < arrows.length; i++) {
      final text = TextPainter(
        text: TextSpan(
          text: arrows[i],
          style: TextStyle(color: line, fontSize: cStick ? 11 : 14),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      text.paint(
        canvas,
        positions[i] - Offset(text.width / 2, text.height / 2),
      );
    }
    final knob = center + offset, knobRadius = radius * .43;
    canvas.drawCircle(
      knob + const Offset(0, 4),
      knobRadius + 2,
      Paint()
        ..color = const Color(0x88000000)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4),
    );
    canvas.drawCircle(
      knob,
      knobRadius,
      Paint()
        ..shader = RadialGradient(
          center: const Alignment(-.4, -.5),
          colors: cStick
              ? [const Color(0xffdfc683), const Color(0xffa78945)]
              : [const Color(0xff536179), const Color(0xff2b394d)],
        ).createShader(Rect.fromCircle(center: knob, radius: knobRadius)),
    );
    canvas.drawCircle(
      knob,
      knobRadius,
      Paint()
        ..color = (cStick
            ? const Color(0xffe7cb86)
            : engaged
            ? padBlue
            : const Color(0xff74849d))
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1,
    );
    if (cStick) {
      final text = TextPainter(
        text: const TextSpan(
          text: 'C',
          style: TextStyle(
            color: Color(0xff5b451c),
            fontSize: 23,
            fontWeight: FontWeight.w800,
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      text.paint(canvas, knob - Offset(text.width / 2, text.height / 2));
    } else {
      canvas.drawCircle(
        knob,
        knobRadius * .53,
        Paint()
          ..color = const Color(0x227d96ba)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _StickPainter oldDelegate) =>
      oldDelegate.offset != offset ||
      oldDelegate.engaged != engaged ||
      oldDelegate.cStick != cStick;
}
