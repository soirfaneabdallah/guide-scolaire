import 'package:flutter/material.dart';
import '../../../core/constants/app_colors.dart';

class HomeFeatures extends StatelessWidget {
  const HomeFeatures({super.key});

  static const features = [
    (Icons.chat_bubble_outline, 'Assistant intelligent', 'Pose tes questions et obtiens des explications adaptées à ton niveau.', AppColors.primary),
    (Icons.menu_book_outlined, 'Cours structurés', 'Retrouve les notions essentielles du programme, de la 6e à la Terminale.', AppColors.accentBlue),
    (Icons.edit_note_outlined, 'Cahier numérique', 'Travaille tes exercices et améliore ta compréhension avec des corrections.', AppColors.secondary),
  ];

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final mobile = MediaQuery.sizeOf(context).width < 600;
    return Container(
      width: double.infinity,
      color: theme.colorScheme.surface,
      padding: EdgeInsets.symmetric(horizontal: mobile ? 20 : 48, vertical: 64),
      child: Column(children: [
        Text('Tout pour progresser', textAlign: TextAlign.center,
          style: theme.textTheme.headlineMedium?.copyWith(fontSize: mobile ? 26 : 32)),
        const SizedBox(height: 10),
        Text('Un environnement de travail conçu pour accompagner chaque élève.',
          textAlign: TextAlign.center, style: theme.textTheme.bodyLarge),
        const SizedBox(height: 36),
        if (mobile)
          const Column(children: [for (final feature in features) _FeatureCard(feature: feature)])
        else
          const Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            for (final feature in features) Expanded(child: _FeatureCard(feature: feature)),
          ]),
      ]),
    );
  }
}

class _FeatureCard extends StatelessWidget {
  const _FeatureCard({required this.feature});
  final (IconData, String, String, Color) feature;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final accent = feature.$4;
    return Card(
      margin: const EdgeInsets.all(8),
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(color: accent.withValues(alpha: .10), borderRadius: BorderRadius.circular(14)),
            child: Icon(feature.$1, color: accent, size: 30),
          ),
          const SizedBox(height: 18),
          Text(feature.$2, textAlign: TextAlign.center,
            style: theme.textTheme.titleLarge?.copyWith(fontSize: 18)),
          const SizedBox(height: 8),
          Text(feature.$3, textAlign: TextAlign.center, style: theme.textTheme.bodyMedium),
        ]),
      ),
    );
  }
}
