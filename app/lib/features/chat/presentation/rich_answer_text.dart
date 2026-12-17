import 'package:material_ui/material_ui.dart';

/// Answer text where `**words**` are drawn bold. No HTML, no links.
class RichAnswerText extends StatelessWidget {
  const RichAnswerText(this.text, {super.key, this.style});

  final String text;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final base = style ?? DefaultTextStyle.of(context).style;
    return SelectableText.rich(
      TextSpan(style: base, children: boldSpans(text, base)),
    );
  }
}

/// Splits [text] on `**` pairs into plain and bold spans.
List<TextSpan> boldSpans(String text, TextStyle base) {
  final parts = text.split('**');
  return [
    for (final (i, part) in parts.indexed)
      if (part.isNotEmpty)
        TextSpan(
          text: part,
          style: i.isOdd && i < parts.length - 1
              ? base.copyWith(fontWeight: FontWeight.bold)
              : null,
        ),
  ];
}
