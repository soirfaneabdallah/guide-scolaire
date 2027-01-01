// frontend/lib/features/videos/presentation/widgets/step4_generation.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/routing/app_routes.dart';
import '../providers/video_generation_provider.dart';

class Step4Generation extends StatelessWidget {
  const Step4Generation({super.key});

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<VideoGenerationProvider>();
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // En-tête
              Icon(
                provider.step == GenerationStep.ready
                    ? Icons.check_circle_rounded
                    : (provider.step == GenerationStep.error
                        ? Icons.error_outline_rounded
                        : Icons.movie_creation_rounded),
                size: 64,
                color: provider.step == GenerationStep.ready
                    ? AppColors.success
                    : (provider.step == GenerationStep.error
                        ? AppColors.error
                        : AppColors.primary),
              ),
              const SizedBox(height: 24),
              Text(
                provider.step == GenerationStep.ready
                    ? 'Vidéo prête !'
                    : (provider.step == GenerationStep.error
                        ? 'Erreur'
                        : 'Génération en cours...'),
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.w700,
                  color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                ),
              ),
              const SizedBox(height: 12),
              Text(
                provider.generationStatus,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 15,
                  color: isDark ? Colors.white70 : Colors.black54,
                ),
              ),
              const SizedBox(height: 32),

              // Barre de progression
              if (provider.step != GenerationStep.error)
                Column(
                  children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: LinearProgressIndicator(
                        value: provider.generationProgress / 100,
                        minHeight: 8,
                        backgroundColor: isDark
                            ? const Color(0xFF2A2A2A)
                            : const Color(0xFFE5E5E5),
                        valueColor:
                            const AlwaysStoppedAnimation(AppColors.primary),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Progression : ${provider.generationProgress}%',
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppColors.textSecondaryDark,
                          ),
                        ),
                        Text(
                          'Temps écoulé : ${provider.formattedElapsed}',
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppColors.textSecondaryDark,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              const SizedBox(height: 32),

              // Logs en temps réel
              Container(
                constraints: const BoxConstraints(maxHeight: 300),
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: isDark ? const Color(0xFF0F0F0F) : const Color(0xFFF5F5F5),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: isDark
                        ? const Color(0xFF2A2A2A)
                        : const Color(0xFFE5E5E5),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(
                          Icons.terminal_rounded,
                          size: 16,
                          color: AppColors.textTertiaryDark,
                        ),
                        const SizedBox(width: 8),
                        const Text(
                          'Détails en temps réel',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textTertiaryDark,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Expanded(
                      child: ListView.builder(
                        itemCount: provider.logs.length,
                        itemBuilder: (context, i) {
                          final log = provider.logs[i];
                          return Padding(
                            padding: const EdgeInsets.only(bottom: 6),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  '${log.timestamp.hour.toString().padLeft(2, '0')}:'
                                  '${log.timestamp.minute.toString().padLeft(2, '0')}:'
                                  '${log.timestamp.second.toString().padLeft(2, '0')}',
                                  style: const TextStyle(
                                    fontFamily: 'monospace',
                                    fontSize: 11,
                                    color: AppColors.textTertiaryDark,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Text(
                                    log.message,
                                    style: TextStyle(
                                      fontSize: 12,
                                      color: _logColor(log.level, isDark),
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          );
                        },
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 24),

              // Actions
              if (provider.step == GenerationStep.ready)
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => provider.reset(),
                        icon: const Icon(Icons.add),
                        label: const Text('Nouvelle vidéo'),
                        style: OutlinedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: ElevatedButton.icon(
                        onPressed: () {
                          final scriptId = provider.scriptId;
                          if (scriptId == null || scriptId.isEmpty) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              const SnackBar(
                                content: Text(
                                  'L’identifiant de la vidéo est indisponible.',
                                ),
                              ),
                            );
                            return;
                          }

                          Navigator.of(context, rootNavigator: true)
                              .pushReplacementNamed(
                            AppRoutes.videoPlayer,
                            arguments: {'scriptId': scriptId},
                          );
                        },
                        icon: const Icon(Icons.play_arrow_rounded),
                        label: const Text('Regarder'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppColors.primary,
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                      ),
                    ),
                  ],
                )
              else if (provider.step == GenerationStep.error)
                SizedBox(
                  height: 52,
                  child: ElevatedButton.icon(
                    onPressed: () => provider.reset(),
                    icon: const Icon(Icons.refresh_rounded),
                    label: const Text('Réessayer'),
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

  Color _logColor(LogLevel level, bool isDark) {
    switch (level) {
      case LogLevel.success:
        return AppColors.success;
      case LogLevel.warning:
        return AppColors.warning;
      case LogLevel.error:
        return AppColors.error;
      case LogLevel.info:
        return isDark ? Colors.white70 : Colors.black87;
    }
  }
}