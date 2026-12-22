import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/core/app_env.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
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
        AppColors.of(context).success,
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
          _AboutHeader(title: l10n.appTitle, body: l10n.aboutBody),
          _Section(title: l10n.aboutScopeTitle, body: l10n.aboutScopeBody),
          _Section(
            key: const Key('about.disclaimer'),
            title: l10n.aboutDisclaimerTitle,
            body: l10n.chatDisclaimer,
          ),
          _Section(title: l10n.aboutPrivacyTitle, body: l10n.aboutPrivacyBody),
          const SizedBox(height: 20),
          Text(l10n.aboutServerTitle, style: theme.textTheme.titleMedium),
          const SizedBox(height: 6),
          Card(
            margin: EdgeInsets.zero,
            child: ListTile(
              key: const Key('about.server'),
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
          ),
          const SizedBox(height: 12),
          Text(l10n.aboutVersion(appVersion), style: theme.textTheme.bodySmall),
          const SizedBox(height: 16),
          Text(l10n.commercialCodeReference, style: theme.textTheme.titleSmall),
          const SelectableText(
            'https://www.justice.gov.tn/fileadmin/medias/references_juridiques/codes_juridiques/CommerceArabe.pdf',
            textDirection: TextDirection.ltr,
          ),
        ],
      ),
    );
  }
}

/// The app's name and what it does, on the brand gradient.
class _AboutHeader extends StatelessWidget {
  const _AboutHeader({required this.title, required this.body});

  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = AppColors.of(context);
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: AlignmentDirectional.topStart,
          end: AlignmentDirectional.bottomEnd,
          colors: [colors.heroStart, colors.heroEnd],
        ),
        borderRadius: AppShapes.of(context).largeRadius,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.balance, color: colors.onHero, size: 32),
          const SizedBox(height: 8),
          Text(
            title,
            style: theme.textTheme.titleLarge?.copyWith(color: colors.onHero),
          ),
          const SizedBox(height: 6),
          Text(
            body,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: colors.onHero,
              height: 1.7,
            ),
          ),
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
      padding: const EdgeInsets.only(top: 12),
      child: Card(
        margin: EdgeInsets.zero,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                title,
                style: theme.textTheme.titleMedium?.copyWith(
                  color: theme.colorScheme.primary,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                body,
                style: theme.textTheme.bodyMedium?.copyWith(height: 1.7),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
