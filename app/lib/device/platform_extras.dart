// Selects the platform-specific implementation for capabilities that need
// different code paths on web vs native (notifications and vibration).
export 'platform_extras_io.dart'
    if (dart.library.js_interop) 'platform_extras_web.dart';
