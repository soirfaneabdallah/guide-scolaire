// frontend/lib/features/videos/presentation/widgets/step3_questions.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../providers/video_generation_provider.dart';

class Step3Questions extends StatelessWidget {
  const Step3Questions({super.key});

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<VideoGenerationProvider>();
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final analysis = provider.analysis;

    if (analysis == null) {
      return const Center(child: CircularProgressIndicator());
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // En-tête
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppColors.primary.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: const Icon(
                      Icons.auto_awesome,
                      color: AppColors.primary,
                      size: 28,
                    ),
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          analysis.notion,
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w700,
                            color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '${analysis.subject} • ${provider.level}',
                          style: const TextStyle(
                            fontSize: 13,
                            color: AppColors.textSecondaryDark,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),

              // Concepts identifiés
              if (analysis.concepts.isNotEmpty)
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: analysis.concepts
                      .map((c) => Chip(
                            label: Text(c),
                            backgroundColor:
                                AppColors.primary.withValues(alpha: 0.1),
                            labelStyle: const TextStyle(
                              color: AppColors.primary,
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                            ),
                          ))
                      .toList(),
                ),
              const SizedBox(height: 32),

              // Questions
              Text(
                'Pour mieux t\'aider :',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                  color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                ),
              ),
              const SizedBox(height: 16),

              ...analysis.questions.map(
                (q) => _buildQuestion(context, provider, q, isDark),
              ),

              const SizedBox(height: 32),

              // Bouton
              SizedBox(
                height: 52,
                child: ElevatedButton.icon(
                  onPressed: () => provider.startGeneration(),
                  icon: const Icon(Icons.movie_creation_rounded),
                  label: const Text(
                    'Lancer la génération',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildQuestion(
    BuildContext context,
    VideoGenerationProvider provider,
    dynamic question,
    bool isDark,
  ) {
    final selected = provider.userAnswers[question.id];

    return Container(
      margin: const EdgeInsets.only(bottom: 20),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF5F5F5),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            question.question,
            style: TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w600,
              color: isDark ? Colors.white : const Color(0xFF0F0F0F),
            ),
          ),
          const SizedBox(height: 12),
          ...question.options.map<Widget>((opt) {
            final isSelected = selected == opt;
            return InkWell(
              onTap: () => provider.setAnswer(question.id, opt),
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: Row(
                  children: [
                    Radio<bool>(
                      value: true,
                      groupValue: isSelected,
                      onChanged: (_) => provider.setAnswer(question.id, opt),
                      activeColor: AppColors.primary,
                    ),
                    Expanded(
                      child: Text(
                        opt,
                        style: TextStyle(
                          fontSize: 14,
                          color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                          fontWeight:
                              isSelected ? FontWeight.w600 : FontWeight.normal,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          }).toList(),
        ],
      ),
    );
  }
}