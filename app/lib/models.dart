// Data models shared across the app.

enum Role { user, agent, system }

class ChatMessage {
  ChatMessage({required this.role, required this.text, this.pending = false});

  final Role role;
  final String text;
  final bool pending;
}

/// A device action the agent wants to perform, awaiting user permission.
class PendingAction {
  PendingAction({
    required this.id,
    required this.name,
    required this.args,
    required this.permission,
    required this.permissionLabel,
    this.executor = 'client',
    this.danger = false,
  });

  final String id;
  final String name;
  final Map<String, dynamic> args;
  final String permission;
  final String permissionLabel;

  /// "client" -> run on the device; "server" -> run on the backend.
  final String executor;

  /// Whether this is a powerful/sensitive action (extra warning shown).
  final bool danger;

  bool get isServer => executor == 'server';

  factory PendingAction.fromJson(Map<String, dynamic> json) => PendingAction(
        id: json['id'] as String,
        name: json['name'] as String,
        args: (json['args'] as Map?)?.cast<String, dynamic>() ?? {},
        permission: json['permission'] as String? ?? 'unknown',
        permissionLabel: json['permission_label'] as String? ?? json['name'] as String,
        executor: json['executor'] as String? ?? 'client',
        danger: json['danger'] as bool? ?? false,
      );
}

/// The result of executing a device action locally.
class ActionResult {
  ActionResult({
    required this.id,
    required this.name,
    required this.status, // ok | denied | error
    this.data = const {},
  });

  final String id;
  final String name;
  final String status;
  final Map<String, dynamic> data;

  Map<String, dynamic> toJson() => {
        'id': id,
        'name': name,
        'status': status,
        'data': data,
      };
}

/// A response from the backend chat/result endpoints.
class ChatResponse {
  ChatResponse({
    required this.mode,
    required this.reply,
    required this.pendingActions,
  });

  final String mode;
  final String reply;
  final List<PendingAction> pendingActions;

  factory ChatResponse.fromJson(Map<String, dynamic> json) => ChatResponse(
        mode: json['mode'] as String? ?? 'offline',
        reply: json['reply'] as String? ?? '',
        pendingActions: ((json['pending_actions'] as List?) ?? [])
            .map((e) => PendingAction.fromJson((e as Map).cast<String, dynamic>()))
            .toList(),
      );
}
