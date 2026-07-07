import 'package:battery_plus/battery_plus.dart';
import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:device_info_plus/device_info_plus.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';
import 'package:url_launcher/url_launcher.dart';

import '../models.dart';
import 'platform_extras.dart';

/// Executes the agent's on-device actions using real device APIs.
///
/// The app-level permission consent is handled by the UI *before* this runs.
/// Some actions additionally trigger an OS/browser permission prompt (location,
/// notifications); if that is refused the result status is `denied`.
class DeviceService {
  Future<ActionResult> execute(PendingAction action) async {
    try {
      final data = await _dispatch(action);
      // `_dispatch` returns null to signal an OS-level permission denial.
      if (data == null) {
        return ActionResult(id: action.id, name: action.name, status: 'denied');
      }
      return ActionResult(
        id: action.id,
        name: action.name,
        status: 'ok',
        data: data,
      );
    } catch (e) {
      return ActionResult(
        id: action.id,
        name: action.name,
        status: 'error',
        data: {'error': e.toString()},
      );
    }
  }

  Future<Map<String, dynamic>?> _dispatch(PendingAction a) async {
    switch (a.name) {
      case 'get_device_info':
        return _deviceInfo();
      case 'get_battery_status':
        return _battery();
      case 'get_network_status':
        return _network();
      case 'get_location':
        return _location();
      case 'read_clipboard':
        final data = await Clipboard.getData('text/plain');
        return {'text': data?.text ?? ''};
      case 'write_clipboard':
        final text = (a.args['text'] ?? '').toString();
        await Clipboard.setData(ClipboardData(text: text));
        return {'text': text};
      case 'show_notification':
        final title = (a.args['title'] ?? 'DeviceMate').toString();
        final body = (a.args['body'] ?? '').toString();
        final shown = await platformShowNotification(title, body);
        return shown ? {'shown': true, 'title': title, 'body': body} : null;
      case 'vibrate':
        final ms = _asInt(a.args['duration_ms'], 400);
        final ok = await platformVibrate(ms);
        return {'duration_ms': ms, 'vibrated': ok};
      case 'open_url':
        final url = (a.args['url'] ?? '').toString();
        final ok = await launchUrl(
          Uri.parse(url),
          mode: LaunchMode.externalApplication,
        );
        return {'url': url, 'opened': ok};
      case 'get_current_time':
        final now = DateTime.now();
        return {
          'local_time': now.toString(),
          'iso': now.toIso8601String(),
          'timezone': now.timeZoneName,
        };
      default:
        throw 'Unknown tool: ${a.name}';
    }
  }

  Future<Map<String, dynamic>> _deviceInfo() async {
    final info = await DeviceInfoPlugin().deviceInfo;
    final data = info.data;
    final platform = kIsWeb ? 'web' : defaultTargetPlatform.name;
    String pick(List<String> keys, String fallback) {
      for (final k in keys) {
        final v = data[k];
        if (v != null && v.toString().isNotEmpty) return v.toString();
      }
      return fallback;
    }

    return {
      'platform': platform,
      'model': pick(['model', 'name', 'browserName', 'prettyName'], 'unknown'),
      'os_version': pick(
        ['systemVersion', 'version', 'release', 'osVersion', 'platform'],
        'unknown',
      ),
    };
  }

  Future<Map<String, dynamic>> _battery() async {
    final battery = Battery();
    final level = await battery.batteryLevel;
    final state = await battery.batteryState;
    final charging = state == BatteryState.charging || state == BatteryState.full;
    return {'level': level, 'is_charging': charging, 'state': state.name};
  }

  Future<Map<String, dynamic>> _network() async {
    final results = await Connectivity().checkConnectivity();
    final active = results.firstWhere(
      (r) => r != ConnectivityResult.none,
      orElse: () => ConnectivityResult.none,
    );
    return {
      'online': active != ConnectivityResult.none,
      'type': active.name,
    };
  }

  Future<Map<String, dynamic>?> _location() async {
    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      return null; // OS permission refused.
    }
    final pos = await Geolocator.getCurrentPosition();
    return {
      'latitude': pos.latitude,
      'longitude': pos.longitude,
      'accuracy': pos.accuracy,
    };
  }

  int _asInt(dynamic v, int fallback) {
    if (v is int) return v;
    if (v is num) return v.toInt();
    return int.tryParse(v?.toString() ?? '') ?? fallback;
  }
}
