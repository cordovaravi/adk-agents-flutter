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

  /// Runs a server-side automation tool on the backend (after user approval).
  Future<ActionResult> executeServerAction(
    String conversationId,
    PendingAction action,
  ) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/actions/execute'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'conversation_id': conversationId,
        'id': action.id,
        'name': action.name,
        'args': action.args,
      }),
    );
    if (res.statusCode != 200) {
      throw Exception('execute failed: ${res.statusCode} ${res.body}');
    }
    final json = jsonDecode(res.body) as Map<String, dynamic>;
    return ActionResult(
      id: json['id'] as String? ?? action.id,
      name: json['name'] as String? ?? action.name,
      status: json['status'] as String? ?? 'ok',
      data: (json['data'] as Map?)?.cast<String, dynamic>() ?? {},
    );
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
