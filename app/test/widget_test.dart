// Basic smoke test for the DeviceMate app.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:adk_device_agent/main.dart';

void main() {
  testWidgets('DeviceMate renders chat scaffold', (WidgetTester tester) async {
    await tester.pumpWidget(const DeviceMateApp());
    expect(find.text('DeviceMate'), findsWidgets);
    expect(find.byType(TextField), findsOneWidget);
  });
}
