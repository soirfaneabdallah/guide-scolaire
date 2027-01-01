// frontend/lib/features/videos/presentation/widgets/video_info_section.dart

import 'package:flutter/material.dart';

import '../../../../../core/constants/app_colors.dart';

/// Educational metadata for a lesson, shown beneath the video player.
class VideoInfoSection extends StatelessWidget {
  const VideoInfoSection({
    super.key,
    this.title,
    this.level,
    this.duration,
    this.description,
    this.learningObjectives = const [],
    this.prerequisites = const [],
  });

  final String? title;
  final String? level;
  final int? duration;
  final String? description;
  final List<String> learningObjectives;
  final List<String> prerequisites;

  @override
  Widget build(BuildContext context) {
    final objectives = learningObjectives
        .where((item) => item.trim().isNotEmpty)
        .toList(growable: false);
    final requiredKnowledge = prerequisites
        .where((item) => item.trim().isNotEmpty)
        .toList(growable: false);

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
              if (duration != null) _Badge(label: '${(duration! / 60).ceil()} min'),
            ],
          ),
          if (description != null && description!.trim().isNotEmpty) ...[
            const SizedBox(height: 16),
            _DescriptionBox(text: description!.trim()),
          ],
          if (objectives.isNotEmpty) ...[
            const SizedBox(height: 18),
            _LearningList(
              title: 'À la fin de cette leçon, tu sauras',
              items: objectives,
              icon: Icons.flag_outlined,
            ),
          ],
          if (requiredKnowledge.isNotEmpty) ...[
            const SizedBox(height: 16),
            _LearningList(
              title: 'À connaître avant de commencer',
              items: requiredKnowledge,
              icon: Icons.school_outlined,
            ),
          ],
        ],
      ),
    );
  }
}

class _Badge extends StatelessWidget {
  const _Badge({required this.label});
  final String label;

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
  const _DescriptionBox({required this.text});
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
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

class _LearningList extends StatelessWidget {
  const _LearningList({
    required this.title,
    required this.items,
    required this.icon,
  });

  final String title;
  final List<String> items;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Icon(icon, size: 18, color: AppColors.primary),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                title,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        ...items.map(
          (item) => Padding(
            padding: const EdgeInsets.only(bottom: 6, left: 2),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Padding(
                  padding: EdgeInsets.only(top: 7),
                  child: Icon(Icons.circle, size: 5, color: AppColors.textTertiaryDark),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    item,
                    style: const TextStyle(
                      color: AppColors.textSecondaryDark,
                      height: 1.4,
                      fontSize: 13,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
