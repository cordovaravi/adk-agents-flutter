import 'dart:convert';

import 'package:http/http.dart' as http;

import 'models.dart';

/// Talks to the DeviceMate ADK backend.
class ApiClient {
  ApiClient({String? baseUrl})
      : baseUrl = baseUrl ??
            const String.fromEnvironment(
              'API_BASE',
              defaultValue: 'http://localhost:8000',
            );

  final String baseUrl;

  Future<ChatResponse> chat(String conversationId, String message) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/chat'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'conversation_id': conversationId, 'message': message}),
    );
    if (res.statusCode != 200) {
      throw Exception('chat failed: ${res.statusCode} ${res.body}');
    }
    return ChatResponse.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
  }

  Future<ChatResponse> sendResults(
    String conversationId,
    List<ActionResult> results,
  ) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/actions/result'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'conversation_id': conversationId,
        'results': results.map((r) => r.toJson()).toList(),
      }),
    );
    if (res.statusCode != 200) {
      throw Exception('result failed: ${res.statusCode} ${res.body}');
    }
    return ChatResponse.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
  }

  Future<String> mode() async {
    final res = await http.get(Uri.parse('$baseUrl/api/health'));
    final json = jsonDecode(res.body) as Map<String, dynamic>;
    return json['mode'] as String? ?? 'offline';
  }
}
