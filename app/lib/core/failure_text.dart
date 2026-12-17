import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';

/// The Arabic message shown for a failure. Raw codes are never shown.
String failureText(AppLocalizations l10n, AppFailure failure) =>
    switch (failure) {
      OfflineFailure() => l10n.errorOffline,
      ServerFailure() => l10n.errorServer,
      RateLimitedFailure() => l10n.errorRateLimited,
      TooLongFailure(:final max) => l10n.errorTooLong(max),
    };
