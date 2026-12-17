import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/core/app_env.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:material_ui/material_ui.dart';

/// Is the server up? Checked when the About screen opens.
final serverHealthProvider = FutureProvider.autoDispose<bool>(
  (ref) => ref.watch(chatApiProvider).health(),
);

/// What the app covers, the disclaimer, privacy and the server status.
class AboutScreen extends ConsumerWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final env = ref.watch(appEnvProvider);
    final health = ref.watch(serverHealthProvider);
    final (icon, label, color) = switch (health) {
      AsyncData(value: true) => (
        Icons.check_circle,
        l10n.aboutServerOk,
        Colors.green.shade700,
      ),
      AsyncData() || AsyncError() => (
        Icons.error_outline,
        l10n.aboutServerDown,
        theme.colorScheme.error,
      ),
      _ => (Icons.hourglass_empty, l10n.aboutServerChecking, null),
    };
    return Scaffold(
      appBar: AppBar(title: Text(l10n.aboutTitle)),
      body: ListView(
        key: const Key('about.body'),
        padding: const EdgeInsets.all(16),
        children: [
          Text(l10n.appTitle, style: theme.textTheme.titleLarge),
          const SizedBox(height: 8),
          Text(l10n.aboutBody, style: const TextStyle(height: 1.7)),
          _Section(title: l10n.aboutScopeTitle, body: l10n.aboutScopeBody),
          _Section(
            key: const Key('about.disclaimer'),
            title: l10n.aboutDisclaimerTitle,
            body: l10n.chatDisclaimer,
          ),
          _Section(title: l10n.aboutPrivacyTitle, body: l10n.aboutPrivacyBody),
          const SizedBox(height: 16),
          Text(l10n.aboutServerTitle, style: theme.textTheme.titleMedium),
          ListTile(
            key: const Key('about.server'),
            contentPadding: EdgeInsets.zero,
            leading: Icon(icon, color: color),
            title: Text(label),
            subtitle: env.mode == ApiMode.mock
                ? Text(l10n.aboutDemoMode)
                : null,
            trailing: IconButton(
              key: const Key('about.server.refresh'),
              icon: const Icon(Icons.refresh),
              onPressed: () => ref.invalidate(serverHealthProvider),
            ),
          ),
          const SizedBox(height: 8),
          Text(l10n.aboutVersion(appVersion), style: theme.textTheme.bodySmall),
        ],
      ),
    );
  }
}

class _Section extends StatelessWidget {
  const _Section({required this.title, required this.body, super.key});

  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(title, style: theme.textTheme.titleMedium),
          const SizedBox(height: 6),
          Text(body, style: const TextStyle(height: 1.7)),
        ],
      ),
    );
  }
}
