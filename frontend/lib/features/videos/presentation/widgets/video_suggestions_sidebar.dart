// frontend/lib/features/videos/presentation/widgets/video_suggestions_sidebar.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/config/environment.dart';
import '../../../../core/constants/app_colors.dart';
import '../../../../core/routing/app_routes.dart';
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
                textAlign: TextAlign.center,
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
              height: 200,   // ✅ Augmenté pour la miniature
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
// CARTE SUGGESTION (avec miniature)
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
              // ✅ Miniature 16:9 (140x80)
              _SuggestionThumbnail(s: s),
              const SizedBox(width: 10),

              // Infos
              Expanded(child: _SuggestionInfo(s: s)),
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

// ============================================================
// MINIATURE DE LA SUGGESTION
// ============================================================

class _SuggestionThumbnail extends StatelessWidget {
  final SuggestionModel s;

  const _SuggestionThumbnail({required this.s});

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppColors.radiusSmall),
      child: SizedBox(
        width: 140,
        height: 80,
        child: Stack(
          fit: StackFit.expand,
          children: [
            // 1. Fond dégradé (fallback)
            Container(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    AppColors.primary,
                    AppColors.primary.withValues(alpha: 0.7),
                  ],
                ),
              ),
            ),

            // 2. Miniature générée (si disponible)
            if (s.thumbnailUrl != null && s.thumbnailUrl!.isNotEmpty)
              Positioned.fill(
                child: Image.network(
                  _resolveThumbnailUrl(s.thumbnailUrl!),
                  fit: BoxFit.cover,
                  loadingBuilder: (context, child, progress) {
                    if (progress == null) return child;
                    return Container(
                      color: Colors.black12,
                      child: const Center(
                        child: SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        ),
                      ),
                    );
                  },
                  errorBuilder: (_, __, ___) => const SizedBox.shrink(),
                ),
              ),

            // 3. Icône play centrale (discrète)
            Center(
              child: Container(
                width: 32,
                height: 32,
                decoration: BoxDecoration(
                  color: Colors.black.withValues(alpha: 0.5),
                  shape: BoxShape.circle,
                ),
                child: const Icon(
                  Icons.play_arrow_rounded,
                  color: Colors.white,
                  size: 20,
                ),
              ),
            ),

            // 4. Durée en bas à droite
            if (s.durationSeconds > 0)
              Positioned(
                bottom: 4,
                right: 4,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 4,
                    vertical: 2,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.8),
                    borderRadius: BorderRadius.circular(3),
                  ),
                  child: Text(
                    '${(s.durationSeconds / 60).ceil()} min',
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 10,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  /// Construit l'URL complète de la miniature.
  String _resolveThumbnailUrl(String url) {
    if (url.startsWith('http://') || url.startsWith('https://')) {
      return url;
    }

    String base = EnvironmentConfig.baseUrl;
    if (base.endsWith('/api/v1')) {
      base = base.substring(0, base.length - 7);
    }
    if (base.endsWith('/api/v1/')) {
      base = base.substring(0, base.length - 8);
    }

    if (base.endsWith('/') && url.startsWith('/')) {
      return '$base${url.substring(1)}';
    }
    if (!base.endsWith('/') && !url.startsWith('/')) {
      return '$base/$url';
    }

    return '$base$url';
  }
}

// ============================================================
// INFOS DE LA SUGGESTION
// ============================================================

class _SuggestionInfo extends StatelessWidget {
  final SuggestionModel s;

  const _SuggestionInfo({required this.s});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        // Titre (2 lignes max)
        Text(
          s.title,
          style: const TextStyle(
            color: Colors.white,
            fontSize: 13,
            fontWeight: FontWeight.w500,
            height: 1.25,
          ),
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        const SizedBox(height: 4),

        // Matière
        if (s.subjectName != null)
          Text(
            s.subjectName!,
            style: const TextStyle(
              color: AppColors.textSecondaryDark,
              fontSize: 11,
            ),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),

        // Vues
        Text(
          '${_formatViews(s.viewsCount)} vues',
          style: const TextStyle(
            color: AppColors.textTertiaryDark,
            fontSize: 11,
          ),
        ),

        // Note (si disponible)
        if (s.ratingAverage > 0) ...[
          const SizedBox(height: 2),
          Row(
            children: [
              Icon(
                Icons.star_rounded,
                size: 12,
                color: Colors.amber[700],
              ),
              const SizedBox(width: 2),
              Text(
                s.ratingAverage.toStringAsFixed(1),
                style: const TextStyle(
                  color: AppColors.textTertiaryDark,
                  fontSize: 11,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ],
          ),
        ],
      ],
    );
  }

  String _formatViews(int views) {
    if (views < 1000) return '$views';
    if (views < 1000000) {
      return '${(views / 1000).toStringAsFixed(1).replaceAll('.0', '')} k';
    }
    return '${(views / 1000000).toStringAsFixed(1).replaceAll('.0', '')} M';
  }
}