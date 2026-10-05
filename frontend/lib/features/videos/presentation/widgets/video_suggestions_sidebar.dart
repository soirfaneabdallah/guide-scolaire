// frontend/lib/features/videos/presentation/widgets/video_suggestions_sidebar.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../../core/constants/app_colors.dart';
import '../../../../../core/routing/app_routes.dart';
import '../../data/models/suggestion_model.dart';
import '../providers/video_player_provider.dart';

/// Barre latérale des suggestions (desktop/tablette).
class VideoSuggestionsSidebar extends StatelessWidget {
  const VideoSuggestionsSidebar({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<VideoPlayerProvider>(
      builder: (context, provider, _) {
        if (provider.isLoadingSuggestions) {
          return const Center(
            child: CircularProgressIndicator(color: Colors.white),
          );
        }

        if (provider.suggestions.isEmpty) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Text(
                'Aucune suggestion pour le moment',
                style: TextStyle(color: AppColors.textSecondaryDark),
              ),
            ),
          );
        }

        return ListView(
          padding: const EdgeInsets.all(12),
          children: [
            const Padding(
              padding: EdgeInsets.only(bottom: 12),
              child: Text(
                'À suivre',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
            ...provider.suggestions.map((s) => _SuggestionCard(s: s)),
          ],
        );
      },
    );
  }
}

/// Section mobile des suggestions (scroll horizontal).
class VideoSuggestionsSectionMobile extends StatelessWidget {
  const VideoSuggestionsSectionMobile({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<VideoPlayerProvider>(
      builder: (context, provider, _) {
        if (provider.isLoadingSuggestions || provider.suggestions.isEmpty) {
          return const SizedBox.shrink();
        }

        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Padding(
              padding: EdgeInsets.fromLTRB(16, 16, 16, 8),
              child: Text(
                'À suivre',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
            SizedBox(
              height: 180,
              child: ListView.builder(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                itemCount: provider.suggestions.length,
                itemBuilder: (context, index) => SizedBox(
                  width: 240,
                  child: Padding(
                    padding: const EdgeInsets.only(right: 12),
                    child: _SuggestionCard(s: provider.suggestions[index]),
                  ),
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

// ============================================================
// CARTE SUGGESTION
// ============================================================

class _SuggestionCard extends StatelessWidget {
  final SuggestionModel s;
  const _SuggestionCard({required this.s});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: InkWell(
        onTap: () => _onTap(context),
        borderRadius: BorderRadius.circular(AppColors.radiusMedium),
        child: Padding(
          padding: const EdgeInsets.all(4),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _Thumbnail(),
              const SizedBox(width: 10),
              Expanded(child: _Info(s: s)),
            ],
          ),
        ),
      ),
    );
  }

  void _onTap(BuildContext context) {
    Navigator.pushReplacementNamed(
      context,
      AppRoutes.videoPlayer,
      arguments: {
        'scriptId': s.scriptId,
        'title': s.title,
        'subjectName': s.subjectName,
        'level': s.level,
        'duration': s.durationSeconds,
      },
    );
  }
}

class _Thumbnail extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container(
      width: 140,
      height: 80,
      decoration: BoxDecoration(
        gradient: AppColors.primaryGradient,
        borderRadius: BorderRadius.circular(AppColors.radiusSmall),
      ),
      child: const Center(
        child: Icon(
          Icons.play_circle_outline,
          color: Colors.white,
          size: 32,
        ),
      ),
    );
  }
}

class _Info extends StatelessWidget {
  final SuggestionModel s;
  const _Info({required this.s});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          s.title,
          style: const TextStyle(
            color: Colors.white,
            fontSize: 13,
            fontWeight: FontWeight.w500,
          ),
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        const SizedBox(height: 4),
        if (s.subjectName != null)
          Text(
            s.subjectName!,
            style: const TextStyle(
              color: AppColors.textSecondaryDark,
              fontSize: 11,
            ),
          ),
        Text(
          '${s.durationLabel} · ${s.viewsLabel}',
          style: const TextStyle(
            color: AppColors.textTertiaryDark,
            fontSize: 11,
          ),
        ),
      ],
    );
  }
}