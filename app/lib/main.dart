import 'package:flutter/material.dart';

import 'api_client.dart';
import 'device/device_service.dart';
import 'models.dart';

void main() {
  runApp(const DeviceMateApp());
}

class DeviceMateApp extends StatelessWidget {
  const DeviceMateApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'DeviceMate — ADK agentic device APIs',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF4F46E5)),
      ),
      home: const ChatScreen(),
    );
  }
}

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final ApiClient _api = ApiClient();
  final DeviceService _device = DeviceService();
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scroll = ScrollController();
  final String _conversationId =
      'conv-${DateTime.now().millisecondsSinceEpoch}';

  final List<ChatMessage> _messages = [];
  bool _busy = false;
  String _mode = '...';

  static const _suggestions = [
    'Run command: python3 -c "print(2+2)"',
    'Scrape https://example.com',
    'Search for the Google ADK docs',
    "What's my battery level?",
    'Where am I?',
    'Send me a notification saying hello',
    "Copy 'ADK rocks' to my clipboard",
    'Am I online?',
  ];

  @override
  void initState() {
    super.initState();
    _messages.add(ChatMessage(
      role: Role.agent,
      text: "Hi, I'm DeviceMate/Jarvis. With your permission I can act on your "
          "behalf: run code & commands, read/write files, scrape & search the "
          "web, call APIs, plus device actions like battery, location, "
          "clipboard and notifications. Every action asks you first.",
    ));
    _api.mode().then((m) => setState(() => _mode = m)).catchError((_) {
      setState(() => _mode = 'unreachable');
    });
  }

  void _addMessage(ChatMessage m) {
    setState(() => _messages.add(m));
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(
          _scroll.position.maxScrollExtent + 120,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _send(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _busy) return;
    _controller.clear();
    _addMessage(ChatMessage(role: Role.user, text: trimmed));
    setState(() => _busy = true);
    try {
      final resp = await _api.chat(_conversationId, trimmed);
      await _handleResponse(resp);
    } catch (e) {
      _addMessage(ChatMessage(
        role: Role.system,
        text: 'Could not reach the agent backend: $e',
      ));
    } finally {
      setState(() => _busy = false);
    }
  }

  Future<void> _handleResponse(ChatResponse resp) async {
    setState(() => _mode = resp.mode);
    if (resp.reply.trim().isNotEmpty) {
      _addMessage(ChatMessage(role: Role.agent, text: resp.reply.trim()));
    }
    var pending = resp.pendingActions;
    while (pending.isNotEmpty) {
      final results = <ActionResult>[];
      for (final action in pending) {
        final allowed = await _askPermission(action);
        if (!allowed) {
          _addMessage(ChatMessage(
            role: Role.system,
            text: '🚫 Permission denied: ${action.permissionLabel}',
          ));
          results.add(ActionResult(
            id: action.id,
            name: action.name,
            status: 'denied',
          ));
          continue;
        }
        _addMessage(ChatMessage(
          role: Role.system,
          text: action.isServer
              ? '⚙️ Running on server: ${action.permissionLabel}…'
              : '⚙️ Running on device: ${action.permissionLabel}…',
        ));
        final result = action.isServer
            ? await _api.executeServerAction(_conversationId, action)
            : await _device.execute(action);
        results.add(result);
        _addMessage(ChatMessage(
          role: Role.system,
          text: result.status == 'ok'
              ? '✅ ${action.permissionLabel} → ${_short(result.data)}'
              : result.status == 'denied'
                  ? '🚫 OS denied: ${action.permissionLabel}'
                  : '⚠️ ${action.permissionLabel} failed: ${result.data['error'] ?? 'error'}',
        ));
      }
      final next = await _api.sendResults(_conversationId, results);
      if (next.reply.trim().isNotEmpty) {
        _addMessage(ChatMessage(role: Role.agent, text: next.reply.trim()));
      }
      pending = next.pendingActions;
    }
  }

  String _short(Map<String, dynamic> data) {
    if (data.isEmpty) return 'done';
    final s = data.entries.map((e) => '${e.key}: ${e.value}').join(', ');
    return s.length > 80 ? '${s.substring(0, 80)}…' : s;
  }

  String _argsPreview(Map<String, dynamic> args) {
    return args.entries.map((e) {
      var v = e.value.toString();
      if (v.length > 120) v = '${v.substring(0, 120)}…';
      return '${e.key}: $v';
    }).join('\n');
  }

  Future<bool> _askPermission(PendingAction action) async {
    final result = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => AlertDialog(
        icon: Icon(
          action.danger ? Icons.warning_amber_rounded : Icons.security_rounded,
          color: action.danger ? Colors.orange : null,
        ),
        title: Text(action.isServer ? 'Allow automation?' : 'Allow device action?'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text.rich(TextSpan(children: [
              const TextSpan(text: 'The agent wants to: '),
              TextSpan(
                text: action.permissionLabel,
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
              TextSpan(
                text: action.isServer ? ' (runs on the server)' : ' (runs on your device)',
              ),
            ])),
            if (action.args.isNotEmpty) ...[
              const SizedBox(height: 10),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: Theme.of(ctx).colorScheme.surfaceContainerHighest,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  _argsPreview(action.args),
                  style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
                ),
              ),
            ],
            if (action.danger) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  const Icon(Icons.info_outline, size: 16, color: Colors.orange),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      'This is a powerful action. Only allow if you trust it.',
                      style: Theme.of(ctx).textTheme.bodySmall,
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Deny'),
          ),
          FilledButton(
            style: action.danger
                ? FilledButton.styleFrom(backgroundColor: Colors.orange.shade800)
                : null,
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Allow'),
          ),
        ],
      ),
    );
    return result ?? false;
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: scheme.primary,
        foregroundColor: scheme.onPrimary,
        title: const Text('DeviceMate'),
        actions: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: Center(
              child: Chip(
                label: Text('mode: $_mode'),
                visualDensity: VisualDensity.compact,
                backgroundColor: scheme.onPrimary.withValues(alpha: 0.15),
                labelStyle: TextStyle(color: scheme.onPrimary, fontSize: 12),
                side: BorderSide.none,
              ),
            ),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: ListView.builder(
              controller: _scroll,
              padding: const EdgeInsets.all(12),
              itemCount: _messages.length,
              itemBuilder: (context, i) => _MessageBubble(message: _messages[i]),
            ),
          ),
          if (_busy) const LinearProgressIndicator(minHeight: 2),
          _SuggestionBar(
            suggestions: _suggestions,
            enabled: !_busy,
            onTap: _send,
          ),
          _InputBar(
            controller: _controller,
            enabled: !_busy,
            onSend: () => _send(_controller.text),
          ),
        ],
      ),
    );
  }
}

class _MessageBubble extends StatelessWidget {
  const _MessageBubble({required this.message});

  final ChatMessage message;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    if (message.role == Role.system) {
      return Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Center(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            decoration: BoxDecoration(
              color: scheme.surfaceContainerHighest,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Text(
              message.text,
              style: Theme.of(context).textTheme.bodySmall,
              textAlign: TextAlign.center,
            ),
          ),
        ),
      );
    }
    final isUser = message.role == Role.user;
    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 4),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        constraints: const BoxConstraints(maxWidth: 480),
        decoration: BoxDecoration(
          color: isUser ? scheme.primary : scheme.secondaryContainer,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(16),
            topRight: const Radius.circular(16),
            bottomLeft: Radius.circular(isUser ? 16 : 4),
            bottomRight: Radius.circular(isUser ? 4 : 16),
          ),
        ),
        child: Text(
          message.text,
          style: TextStyle(
            color: isUser ? scheme.onPrimary : scheme.onSecondaryContainer,
          ),
        ),
      ),
    );
  }
}

class _SuggestionBar extends StatelessWidget {
  const _SuggestionBar({
    required this.suggestions,
    required this.enabled,
    required this.onTap,
  });

  final List<String> suggestions;
  final bool enabled;
  final ValueChanged<String> onTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 46,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        itemCount: suggestions.length,
        separatorBuilder: (_, _) => const SizedBox(width: 8),
        itemBuilder: (context, i) => ActionChip(
          label: Text(suggestions[i]),
          onPressed: enabled ? () => onTap(suggestions[i]) : null,
        ),
      ),
    );
  }
}

class _InputBar extends StatelessWidget {
  const _InputBar({
    required this.controller,
    required this.enabled,
    required this.onSend,
  });

  final TextEditingController controller;
  final bool enabled;
  final VoidCallback onSend;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
        child: Row(
          children: [
            Expanded(
              child: TextField(
                controller: controller,
                enabled: enabled,
                onSubmitted: (_) => onSend(),
                textInputAction: TextInputAction.send,
                decoration: InputDecoration(
                  hintText: 'Ask DeviceMate to do something…',
                  filled: true,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(24),
                    borderSide: BorderSide.none,
                  ),
                  contentPadding:
                      const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                ),
              ),
            ),
            const SizedBox(width: 8),
            FloatingActionButton(
              onPressed: enabled ? onSend : null,
              child: const Icon(Icons.send_rounded),
            ),
          ],
        ),
      ),
    );
  }
}
