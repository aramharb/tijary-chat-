import 'package:flutter/gestures.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/domain/citations.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:material_ui/material_ui.dart';

/// Answer text where `**words**` are drawn bold and every mention of one of
/// [sources] is underlined and opens [onCitation] when tapped. No HTML, no
/// links.
class RichAnswerText extends StatefulWidget {
  const RichAnswerText(
    this.text, {
    super.key,
    this.style,
    this.sources = const [],
    this.onCitation,
  });

  final String text;
  final TextStyle? style;
  final List<Source> sources;
  final ValueChanged<Source>? onCitation;

  @override
  State<RichAnswerText> createState() => _RichAnswerTextState();
}

class _RichAnswerTextState extends State<RichAnswerText> {
  final _recognizers = <TapGestureRecognizer>[];

  @override
  void dispose() {
    _disposeRecognizers();
    super.dispose();
  }

  void _disposeRecognizers() {
    for (final r in _recognizers) {
      r.dispose();
    }
    _recognizers.clear();
  }

  @override
  Widget build(BuildContext context) {
    _disposeRecognizers();
    final base = widget.style ?? DefaultTextStyle.of(context).style;
    final citation = AppColors.of(context).citation;
    final onCitation = widget.onCitation;
    final spans = <InlineSpan>[];
    for (final part in parseAnswer(widget.text, widget.sources)) {
      final weight = part.bold ? FontWeight.bold : null;
      switch (part) {
        case CitationPart(:final source) when onCitation != null:
          final tap = TapGestureRecognizer()..onTap = () => onCitation(source);
          _recognizers.add(tap);
          spans.add(
            TextSpan(
              text: part.text,
              recognizer: tap,
              style: base.copyWith(
                fontWeight: weight,
                color: citation,
                decoration: TextDecoration.underline,
                decorationColor: citation,
                decorationThickness: 2,
              ),
            ),
          );
        case CitationPart() || PlainPart():
          spans.add(
            TextSpan(
              text: part.text,
              style: weight == null ? null : base.copyWith(fontWeight: weight),
            ),
          );
      }
    }
    // Text.rich inside a SelectionArea keeps the answer selectable while the
    // underlined citations still take taps.
    return SelectionArea(
      child: Text.rich(TextSpan(style: base, children: spans)),
    );
  }
}
