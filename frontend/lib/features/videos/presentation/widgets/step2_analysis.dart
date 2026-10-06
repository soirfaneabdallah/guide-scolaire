// frontend/lib/features/videos/presentation/widgets/step2_analysis.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../providers/video_generation_provider.dart';

class Step2Analysis extends StatelessWidget {
  const Step2Analysis({super.key});

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<VideoGenerationProvider>();
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 640),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Icon(
                Icons.psychology_rounded,
                size: 64,
                color: AppColors.primary,
              ),
              const SizedBox(height: 24),
              Text(
                'Analyse en cours...',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.w700,
                  color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                ),
              ),
              const SizedBox(height: 12),
              Text(
                provider.analysisStatus,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 15,
                  color: isDark ? Colors.white70 : Colors.black54,
                ),
              ),
              const SizedBox(height: 32),

              // Barre de progression
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: LinearProgressIndicator(
                  value: provider.analysisProgress,
                  minHeight: 8,
                  backgroundColor:
                      isDark ? const Color(0xFF2A2A2A) : const Color(0xFFE5E5E5),
                  valueColor: const AlwaysStoppedAnimation(AppColors.primary),
                ),
              ),
              const SizedBox(height: 24),

              // Logs en temps réel
              if (provider.logs.isNotEmpty)
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF5F5F5),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Détails :',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textTertiaryDark,
                        ),
                      ),
                      const SizedBox(height: 12),
                      ...provider.logs.map((log) => Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${log.timestamp.hour.toString().padLeft(2, '0')}:'
                              '${log.timestamp.minute.toString().padLeft(2, '0')}:'
                              '${log.timestamp.second.toString().padLeft(2, '0')}',
                              style: TextStyle(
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
                      )),
                    ],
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