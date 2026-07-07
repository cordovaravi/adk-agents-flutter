import 'package:flutter/services.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

final FlutterLocalNotificationsPlugin _plugin = FlutterLocalNotificationsPlugin();
bool _initialized = false;

Future<void> _ensureInit() async {
  if (_initialized) return;
  const android = AndroidInitializationSettings('@mipmap/ic_launcher');
  const darwin = DarwinInitializationSettings();
  await _plugin.initialize(
    settings: const InitializationSettings(
      android: android,
      iOS: darwin,
      macOS: darwin,
    ),
  );
  _initialized = true;
}

/// Shows a local system notification on native platforms.
Future<bool> platformShowNotification(String title, String body) async {
  await _ensureInit();
  const details = NotificationDetails(
    android: AndroidNotificationDetails(
      'devicemate_channel',
      'DeviceMate',
      channelDescription: 'Notifications requested by the DeviceMate agent',
      importance: Importance.max,
      priority: Priority.high,
    ),
    iOS: DarwinNotificationDetails(),
    macOS: DarwinNotificationDetails(),
  );
  await _plugin.show(
    id: DateTime.now().millisecondsSinceEpoch.remainder(100000),
    title: title,
    body: body,
    notificationDetails: details,
  );
  return true;
}

/// Uses the platform haptic engine to vibrate the device.
Future<bool> platformVibrate(int ms) async {
  await HapticFeedback.vibrate();
  return true;
}
