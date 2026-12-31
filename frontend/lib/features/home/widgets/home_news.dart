import 'package:flutter/material.dart';
import '../../../core/constants/app_colors.dart';

class HomeNews extends StatelessWidget {
  const HomeNews({super.key});

  static const news = [
    ('28/07/2026', 'Nouveau programme de mathématiques', 'Le programme de Terminale C a été mis à jour avec de nouveaux exercices.'),
    ('25/07/2026', 'Apprendre ensemble à Moroni', 'Des ressources pour accompagner les révisions et le travail personnel.'),
    ('22/07/2026', 'E-learningAI évolue', 'De nouvelles fonctionnalités pédagogiques sont progressivement intégrées.'),
  ];

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final mobile = MediaQuery.sizeOf(context).width < 600;
    return Container(
      width: double.infinity,
      color: theme.colorScheme.surfaceContainerLowest,
      padding: EdgeInsets.symmetric(horizontal: mobile ? 20 : 48, vertical: 64),
      child: Column(children: [
        Icon(Icons.newspaper_outlined, color: AppColors.primary, size: 30),
        const SizedBox(height: 12),
        Text('Actualités', style: theme.textTheme.headlineMedium?.copyWith(fontSize: 30)),
        const SizedBox(height: 8),
        Text('Les nouveautés et informations de la plateforme',
          textAlign: TextAlign.center, style: theme.textTheme.bodyLarge),
        const SizedBox(height: 32),
        if (mobile)
          const Column(children: [for (final item in news) _NewsCard(item: item)])
        else
          const Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            for (final item in news) Expanded(child: _NewsCard(item: item)),
          ]),
      ]),
    );
  }
}

class _NewsCard extends StatelessWidget {
  const _NewsCard({required this.item});
  final (String, String, String) item;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      margin: const EdgeInsets.all(8),
      child: Padding(
        padding: const EdgeInsets.all(22),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(item.$1, style: theme.textTheme.labelMedium?.copyWith(color: AppColors.primary)),
          const SizedBox(height: 12),
          Text(item.$2, style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          Text(item.$3, style: theme.textTheme.bodyMedium),
        ]),
      ),
    );
  }
}
