import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:smash_pad/pad_client.dart';

class MemorySettings extends NativeSettings {
  PairingAddress? saved;
  @override
  Future<Map<String, dynamic>> load() async => {};
  @override
  Future<void> save(PairingAddress address) async {
    saved = address;
  }

  @override
  Future<bool> requestNetwork() async => true;
}

Future<void> waitUntil(bool Function() condition) async {
  final watch = Stopwatch()..start();
  while (!condition()) {
    if (watch.elapsed > const Duration(seconds: 5)) {
      throw StateError('Condition timed out');
    }
    await Future<void>.delayed(const Duration(milliseconds: 10));
  }
}

class PcServer {
  late HttpServer http;
  final List<WebSocket> sockets = [];
  Set<String> pressed = {};
  bool busy = false;
  String get host => '127.0.0.1:${http.port}';

  Future<void> start() async {
    http = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    http.listen((request) async {
      if (request.uri.path == '/api/pair') {
        final body = jsonDecode(
          await request.cast<List<int>>().transform(utf8.decoder).join(),
        );
        request.response.headers.contentType = ContentType.json;
        if (body['code'] == '123456') {
          request.response.write(jsonEncode({'token': 'native-test-token'}));
        } else {
          request.response.statusCode = 401;
          request.response.write(
            jsonEncode({'message': 'El código no coincide.'}),
          );
        }
        await request.response.close();
      } else if (request.uri.path == '/ws') {
        if (request.uri.queryParameters['key'] != 'native-test-token') {
          request.response.statusCode = 401;
          await request.response.close();
          return;
        }
        final ws = await WebSocketTransformer.upgrade(request);
        sockets.add(ws);
        if (busy) {
          ws.add(
            jsonEncode({
              'type': 'busy',
              'message': 'Ya hay otro mando conectado.',
            }),
          );
          await ws.close();
          return;
        }
        ws.add(jsonEncode({'type': 'ready', 'active': true, 'mode': 'game'}));
        ws.listen(
          (packet) {
            final body = jsonDecode(packet as String);
            if (body['type'] == 'state') {
              pressed = (body['buttons'] as List).cast<String>().toSet();
            }
            if (body['type'] == 'ping') {
              ws.add(
                jsonEncode({
                  'type': 'pong',
                  't': body['t'],
                  'active': true,
                  'mode': 'game',
                }),
              );
            }
          },
          onDone: () {
            pressed = {};
          },
        );
      } else {
        request.response.statusCode = 404;
        await request.response.close();
      }
    });
  }

  Future<void> close() async {
    for (final socket in sockets) {
      await socket.close();
    }
    await http.close(force: true);
  }
}

void main() {
  test(
    'Pairing accepts hotspot IP and pasted link, and rejects public servers',
    () {
      final address = PairingAddress.parse('10.30.31.61');
      expect(address.port, 8765);
      expect(
        PairingAddress.parse('http://192.168.43.100:9000/pad#secret').token,
        'secret',
      );
      for (final bad in [
        'https://10.0.0.2',
        '8.8.8.8',
        'example.com',
        '192.168.999.1',
        'http://user:pass@10.0.0.1',
      ]) {
        expect(() => PairingAddress.parse(bad), throwsFormatException);
      }
    },
  );

  test('Two fingers on one action release independently and reject unknown actions', () {
    final client = PadClient(settings: MemorySettings())..connected = true;
    client.setSource('finger1', {'a', 'ALT+F4'});
    client.setSource('finger2', {'a', 'right'});
    client.setSource('finger1', {});
    expect(client.buttons, {'a', 'right'});
    client.clearInputs();
    expect(client.buttons, isEmpty);
    client.dispose();
  });

  group('Native transport', () {
    late PcServer pc;
    late PadClient client;
    late MemorySettings settings;
    setUp(() async {
      pc = PcServer();
      await pc.start();
      settings = MemorySettings();
      client = PadClient(settings: settings);
    });
    tearDown(() async {
      client.dispose();
      await pc.close();
    });

    test('Pairs, sends simultaneous keys, releases on background and resumes empty', () async {
      await client.connect(pc.host, '123456');
      await waitUntil(() => client.connected);
      expect(settings.saved?.token, 'native-test-token');
      client.setSource('stick', {'right', 'up'});
      client.setSource('finger', {'a'});
      await waitUntil(() => pc.pressed.containsAll({'right', 'up', 'a'}));
      client.suspend();
      await waitUntil(() => pc.pressed.isEmpty);
      expect(client.suspended, isTrue);
      client.resume();
      await waitUntil(() => client.connected);
      expect(client.buttons, isEmpty);
      expect(pc.pressed, isEmpty);
    });

    test(
      'Reconnects after network loss without retaining a held button',
      () async {
        await client.connect(pc.host, '123456');
        await waitUntil(() => client.connected);
        client.setSource('finger', {'a'});
        await waitUntil(() => pc.pressed.contains('a'));
        await pc.sockets.first.close();
        await waitUntil(() => pc.sockets.length >= 2 && client.connected);
        expect(client.buttons, isEmpty);
        expect(pc.pressed, isEmpty);
      },
    );

    test(
      'Wrong code stays on pairing screen with the server message',
      () async {
        await client.connect(pc.host, '654321');
        expect(client.showController, isFalse);
        expect(client.connecting, isFalse);
        expect(client.message, contains('código no coincide'));
      },
    );

    test(
      'Busy server returns to pairing instead of reconnecting endlessly',
      () async {
        pc.busy = true;
        await client.connect(pc.host, '123456');
        await waitUntil(() => client.message.contains('otro mando'));
        expect(client.showController, isFalse);
        expect(client.connecting, isFalse);
      },
    );
  });
}
