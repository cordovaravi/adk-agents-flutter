import 'dart:js_interop';

import 'package:web/web.dart' as web;

/// Shows a real browser notification. Triggers the browser permission prompt
/// the first time it is called.
Future<bool> platformShowNotification(String title, String body) async {
  var permission = web.Notification.permission;
  if (permission != 'granted' && permission != 'denied') {
    permission = (await web.Notification.requestPermission().toDart).toDart;
  }
  if (permission == 'granted') {
    web.Notification(title, web.NotificationOptions(body: body));
    return true;
  }
  return false;
}

/// Uses the browser Vibration API (supported on mobile browsers).
Future<bool> platformVibrate(int ms) async {
  return web.window.navigator.vibrate(ms.toJS);
}
