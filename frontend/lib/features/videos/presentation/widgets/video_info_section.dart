// frontend/lib/features/videos/presentation/widgets/video_info_section.dart

import 'package:flutter/material.dart';

import '../../../../../core/constants/app_colors.dart';

/// Bandeau d'informations vidéo (titre, badges, description).
class VideoInfoSection extends StatelessWidget {
  final String? title;
  final String? level;
  final int? duration;
  final String? description;

  const VideoInfoSection({
    super.key,
    this.title,
    this.level,
    this.duration,
    this.description,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title ?? 'Vidéo pédagogique',
            style: const TextStyle(
              color: Colors.white,
              fontSize: 20,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              if (level != null) _Badge(label: level!),
              if (duration != null)
                _Badge(label: '${(duration! / 60).ceil()} min'),
              const _Badge(label: '1.2k vues'),
            ],
          ),
          if (description != null && description!.isNotEmpty) ...[
            const SizedBox(height: 16),
            _DescriptionBox(text: description!),
          ],
        ],
      ),
    );
  }
}

class _Badge extends StatelessWidget {
  final String label;
  const _Badge({required this.label});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: AppColors.darkSurfaceAlt,
        borderRadius: BorderRadius.circular(AppColors.radiusSmall),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: AppColors.textSecondaryDark,
          fontSize: 12,
        ),
      ),
    );
  }
}

class _DescriptionBox extends StatelessWidget {
  final String text;
  const _DescriptionBox({required this.text});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.darkSurfaceAlt,
        borderRadius: BorderRadius.circular(AppColors.radiusMedium),
      ),
      child: Text(
        text,
        style: TextStyle(
          color: AppColors.textPrimaryDark.withValues(alpha: 0.85),
          height: 1.5,
        ),
      ),
    );
  }
}