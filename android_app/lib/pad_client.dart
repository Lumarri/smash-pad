import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

const gameActions = <String>{
  'up',
  'down',
  'left',
  'right',
  'a',
  'b',
  'x',
  'y',
  'l',
  'r',
  'z',
  'start',
  'walk',
  'c_up',
  'c_down',
  'c_left',
  'c_right',
};

class PairingAddress {
  const PairingAddress(this.host, this.port, [this.token = '']);
  final String host;
  final int port;
  final String token;

  factory PairingAddress.parse(String text) {
    final raw = text.trim();
    final uri = Uri.tryParse(raw.contains('://') ? raw : 'http://$raw');
    if (uri == null || uri.scheme != 'http' || uri.userInfo.isNotEmpty) {
      throw const FormatException('Escribe la IP local que aparece en tu PC.');
    }
    final address = InternetAddress.tryParse(uri.host);
    final bytes = address?.rawAddress;
    if (address?.type != InternetAddressType.IPv4 ||
        bytes == null ||
        !(bytes[0] == 10 ||
            bytes[0] == 127 ||
            (bytes[0] == 192 && bytes[1] == 168) ||
            (bytes[0] == 172 && bytes[1] >= 16 && bytes[1] <= 31))) {
      throw const FormatException(
        'Usa la IP local de la PC, por ejemplo 192.168.43.100.',
      );
    }
    final port = uri.hasPort ? uri.port : 8765;
    if (port < 1 || port > 65535) {
      throw const FormatException('El puerto de la PC no es válido.');
    }
    return PairingAddress(uri.host, port, uri.fragment);
  }

  Uri endpoint(String path) =>
      Uri(scheme: 'http', host: host, port: port, path: path);
  String get label => port == 8765 ? host : '$host:$port';
  PairingAddress withToken(String value) => PairingAddress(host, port, value);
}

class NativeSettings {
  static const channel = MethodChannel('smash_pad/device');

  Future<Map<String, dynamic>> load() async {
    try {
      return await channel.invokeMapMethod<String, dynamic>('loadSettings') ??
          {};
    } on MissingPluginException {
      return {};
    }
  }

  Future<void> save(PairingAddress address) async {
    try {
      await channel.invokeMethod<void>('saveSettings', {
        'host': address.label,
        'token': address.token,
      });
    } on MissingPluginException {
      // The desktop unit-test runner has no Android host.
    }
  }

  Future<bool> requestNetwork() async {
    try {
      return await channel.invokeMethod<bool>('requestLocalNetwork') ?? false;
    } on MissingPluginException {
      return true;
    }
  }
}

class PadClient extends ChangeNotifier {
  PadClient({NativeSettings? settings})
    : settings = settings ?? NativeSettings();
  final NativeSettings settings;
  PairingAddress? address;
  PairingAddress? savedAddress;
  bool connecting = false;
  bool connected = false;
  bool wantsConnection = false;
  bool emulatorActive = false;
  String emulator = 'cemu';
  String get emulatorLabel => emulator == 'dolphin' ? 'Dolphin' : 'Cemu';
  bool testMode = false;
  bool suspended = false;
  String message = '';
  int? latencyMs;
  int inputRevision = 0;
  final Map<Object, Set<String>> _sources = {};
  WebSocket? _socket;
  Timer? _heartbeat;
  Timer? _ping;
  Timer? _retry;
  int _epoch = 0;
  int _sequence = 0;
  int _retries = 0;
  bool _disposed = false;
  final Stopwatch _clock = Stopwatch()..start();

  Set<String> get buttons => _sources.values.expand((value) => value).toSet();
  bool get showController => wantsConnection && address != null;

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  Future<void> loadSettings() async {
    try {
      final saved = await settings.load();
      final host = saved['host'];
      if (host is String && host.isNotEmpty) {
        savedAddress = PairingAddress.parse(host)
            .withToken(saved['token'] as String? ?? '');
      }
    } on Object {
      savedAddress = null;
    }
    _notify();
  }

  Future<void> connect(String input, String code) async {
    disconnect(notify: false);
    connecting = true;
    message = '';
    _notify();
    final epoch = ++_epoch;
    try {
      if (!await settings.requestNetwork()) {
        throw const FormatException(
          'Permite el acceso a la red local para conectar con tu PC.',
        );
      }
      var target = PairingAddress.parse(input);
      if (target.token.isEmpty &&
          code.trim().isEmpty &&
          savedAddress?.label == target.label) {
        target = target.withToken(savedAddress!.token);
      }
      if (target.token.isEmpty || code.trim().isNotEmpty) {
        if (!RegExp(r'^\d{6}$').hasMatch(code.trim())) {
          throw const FormatException(
            'Escribe el código de seis dígitos que aparece en la PC.',
          );
        }
        final http = HttpClient()
          ..connectionTimeout = const Duration(seconds: 5);
        try {
          final request = await http.postUrl(target.endpoint('/api/pair'));
          request.headers.contentType = ContentType.json;
          request.headers.set(
            HttpHeaders.userAgentHeader,
            'SmashPad-Android/1.0 Flutter',
          );
          request.write(jsonEncode({'code': code.trim()}));
          final response = await request.close().timeout(
            const Duration(seconds: 5),
          );
          final payload = await response
              .transform(utf8.decoder)
              .join()
              .timeout(const Duration(seconds: 5));
          final body = jsonDecode(payload);
          if (body is! Map<String, dynamic>) {
            throw const FormatException(
              'La PC respondió con datos no válidos.',
            );
          }
          if (response.statusCode != 200) {
            throw FormatException(
              body['message'] as String? ?? 'No se pudo emparejar con la PC.',
            );
          }
          if (body['token'] is! String || (body['token'] as String).isEmpty) {
            throw const FormatException(
              'Actualiza el servidor de Smash Pad en la PC.',
            );
          }
          target = target.withToken(body['token'] as String);
        } finally {
          http.close(force: true);
        }
      }
      if (_disposed || epoch != _epoch) return;
      address = target;
      wantsConnection = true;
      suspended = false;
      _retries = 0;
      await _open();
    } on Object catch (error) {
      if (epoch != _epoch || _disposed) return;
      connecting = false;
      message = error is FormatException ? error.message : 'No se encontró la PC. Revisa la IP, la zona Wi-Fi y el Firewall de Windows.';
      _notify();
    }
  }

  Future<void> _open() async {
    if (_disposed || !wantsConnection || suspended || address == null) return;
    final target = address!;
    final epoch = ++_epoch;
    connecting = true;
    message = _retries == 0
        ? 'Conectando con la PC…'
        : 'Recuperando la conexión…';
    _notify();
    try {
      final uri = target
          .endpoint('/ws')
          .replace(scheme: 'ws', queryParameters: {'key': target.token});
      final future =
          WebSocket.connect(
            uri.toString(),
            headers: {
              HttpHeaders.userAgentHeader: 'SmashPad-Android/1.0 Flutter',
            },
          ).then((socket) {
            if (_disposed || epoch != _epoch || !wantsConnection || suspended) {
              unawaited(socket.close());
            }
            return socket;
          });
      final socket = await future.timeout(const Duration(seconds: 5));
      if (_disposed || epoch != _epoch || !wantsConnection || suspended) {
        unawaited(socket.close());
        return;
      }
      _socket = socket;
      _sequence = 0;
      clearInputs();
      socket.listen(
        (data) => _receive(data, epoch),
        onError: (Object error) => _lost(epoch),
        onDone: () => _lost(epoch),
        cancelOnError: true,
      );
      _heartbeat = Timer.periodic(
        const Duration(milliseconds: 150),
        (_) => _sendState(),
      );
      _ping = Timer.periodic(const Duration(milliseconds: 750), (_) {
        _send({'type': 'ping', 't': _clock.elapsedMilliseconds});
      });
      _sendState();
    } on Object catch (error) {
      if (_disposed || epoch != _epoch) return;
      final detail = error.toString();
      if (detail.contains('401') || detail.contains('403')) {
        disconnect(notify: false);
        message =
            'Vuelve a escribir el código del panel de la PC para emparejar.';
        _notify();
      } else {
        _lost(epoch);
      }
    }
  }

  void _receive(dynamic data, int epoch) {
    if (_disposed || epoch != _epoch || data is! String) return;
    try {
      final body = jsonDecode(data);
      if (body is! Map<String, dynamic>) return;
      if (body['type'] == 'busy') {
        disconnect(notify: false);
        message = body['message'] as String? ?? 'Ya hay otro mando conectado.';
        _notify();
        return;
      }
      if (body['type'] != 'ready' && body['type'] != 'pong') return;
      connected = true;
      connecting = false;
      _retries = 0;
      emulatorActive = body['active'] == true;
      if (body['emulator'] == 'cemu' || body['emulator'] == 'dolphin') {
        emulator = body['emulator'] as String;
      }
      testMode = body['mode'] == 'test';
      message = body['error'] is String && (body['error'] as String).isNotEmpty
          ? 'Revisa el panel de la PC.'
          : testMode
          ? 'Modo prueba · mira los botones en tu PC.'
          : emulatorActive
          ? 'Jugador 2 activo · ¡A jugar!'
          : 'Selecciona la ventana de $emulatorLabel en tu PC.';
      if (body['t'] is int) {
        latencyMs = (_clock.elapsedMilliseconds - (body['t'] as int))
            .clamp(0, 9999)
            .toInt();
      }
      if (body['type'] == 'ready' && address != null) {
        savedAddress = address;
        unawaited(settings.save(address!).catchError((Object _) {}));
      }
      _notify();
    } on FormatException {
      // Ignore a malformed status packet without interrupting held buttons.
    }
  }

  void setSource(Object id, Set<String> actions) {
    if (_disposed || suspended || !connected) return;
    final valid = actions.intersection(gameActions);
    if (valid.isEmpty) {
      _sources.remove(id);
    } else {
      _sources[id] = valid;
    }
    _sendState();
  }

  void clearInputs() {
    _sources.clear();
    inputRevision++;
    _sendState();
  }

  void _sendState() {
    final active = buttons.toList()..sort();
    _send({'type': 'state', 'seq': ++_sequence, 'buttons': active});
  }

  void _send(Map<String, dynamic> packet) {
    final socket = _socket;
    if (socket == null || socket.readyState != WebSocket.open) return;
    try {
      socket.add(jsonEncode(packet));
    } on Object {
      _socket = null;
      unawaited(socket.close());
      _lost(_epoch);
    }
  }

  void _dropTransport() {
    ++_epoch;
    _heartbeat?.cancel();
    _heartbeat = null;
    _ping?.cancel();
    _ping = null;
    _retry?.cancel();
    _retry = null;
    final socket = _socket;
    _socket = null;
    if (socket != null) unawaited(socket.close());
    connected = false;
    latencyMs = null;
  }

  void _lost(int epoch) {
    if (_disposed || epoch != _epoch) return;
    clearInputs();
    _dropTransport();
    connecting = true;
    emulatorActive = false;
    message = 'Sin señal. Mantén la PC conectada a tu zona Wi-Fi.';
    _notify();
    if (wantsConnection && !suspended) {
      _retries++;
      _retry = Timer(
        Duration(milliseconds: (600 * _retries).clamp(600, 3500).toInt()),
        _open,
      );
    }
  }

  void suspend() {
    clearInputs();
    suspended = true;
    _dropTransport();
    message = 'Mando en pausa';
    _notify();
  }

  void resume() {
    if (!suspended) return;
    suspended = false;
    if (wantsConnection) unawaited(_open());
  }

  void reconnect() {
    clearInputs();
    _dropTransport();
    if (wantsConnection) unawaited(_open());
  }

  void disconnect({bool notify = true}) {
    clearInputs();
    wantsConnection = false;
    connecting = false;
    emulatorActive = false;
    _dropTransport();
    address = null;
    if (notify) _notify();
  }

  @override
  void dispose() {
    disconnect(notify: false);
    _disposed = true;
    _clock.stop();
    super.dispose();
  }
}
