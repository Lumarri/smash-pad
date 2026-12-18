import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smash_pad/main.dart';
import 'package:smash_pad/pad_client.dart';

void main() {
  testWidgets('Three touch pointers can move, attack and jump independently', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(844, 390);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final client = PadClient()
      ..connected = true
      ..emulatorActive = true;
    await tester.pumpWidget(
      MaterialApp(home: ControllerScreen(client: client)),
    );
    final stick = find.byType(PadStick).first;
    final box = tester.getRect(stick);
    final move = await tester.startGesture(
      Offset(box.right - 8, box.center.dy),
      pointer: 1,
    );
    final attack = await tester.startGesture(
      tester.getCenter(
        find.byWidgetPredicate((w) => w is GameButton && w.action == 'a'),
      ),
      pointer: 2,
    );
    final jump = await tester.startGesture(
      tester.getCenter(
        find.byWidgetPredicate((w) => w is GameButton && w.action == 'x'),
      ),
      pointer: 3,
    );
    await tester.pump();
    expect(client.buttons, {'right', 'a', 'x'});
    await attack.up();
    await tester.pump();
    expect(client.buttons, {'right', 'x'});
    await move.cancel();
    await jump.up();
    await tester.pump();
    expect(client.buttons, isEmpty);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
    client.dispose();
  });

  testWidgets('Controller fits phone, small landscape, portrait and tablet', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final client = PadClient()..connected = true;
    for (final size in [
      const Size(844, 390),
      const Size(640, 320),
      const Size(393, 852),
      const Size(1200, 800),
    ]) {
      tester.view.physicalSize = size;
      await tester.pumpWidget(
        MaterialApp(home: ControllerScreen(client: client)),
      );
      await tester.pump();
      expect(tester.takeException(), isNull, reason: 'Layout at $size');
      for (final element in find.byType(GameButton).evaluate()) {
        final box = (element.renderObject! as RenderBox);
        final topLeft = box.localToGlobal(Offset.zero);
        final bottomRight = box.localToGlobal(
          box.size.bottomRight(Offset.zero),
        );
        expect(topLeft.dx, greaterThanOrEqualTo(0));
        expect(topLeft.dy, greaterThanOrEqualTo(0));
        expect(bottomRight.dx, lessThanOrEqualTo(size.width + .1));
        expect(bottomRight.dy, lessThanOrEqualTo(size.height + .1));
      }
    }
    await tester.pumpWidget(const SizedBox());
    client.dispose();
  });
}
