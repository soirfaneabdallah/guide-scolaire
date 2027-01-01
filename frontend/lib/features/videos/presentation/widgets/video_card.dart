// frontend/lib/features/videos/presentation/widgets/video_card.dart

import 'package:flutter/material.dart';

import '../../../../core/config/environment.dart';
import '../../domain/entities/video_script.dart';

class VideoCard extends StatelessWidget {
  const VideoCard({
    super.key,
    required this.video,
    required this.subjectColor,
    required this.onTap,
    this.authorName,
    this.authorAvatar,
    this.viewsCount,
    this.publishedAt,
  });

  final VideoScript video;
  final Color subjectColor;
  final VoidCallback onTap;
  final String? authorName;
  final String? authorAvatar;
  final int? viewsCount;
  final String? publishedAt;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final textPrimary = isDark ? Colors.white : const Color(0xFF0F0F0F);
    final textSecondary =
        isDark ? const Color(0xFFAAAAAA) : const Color(0xFF606060);
    final progress = video.userProgress?.watchedSeconds ?? 0;
    final total = video.estimatedDurationSeconds.toDouble();
    final progressPercent =
        total > 0 ? (progress / total).clamp(0.0, 1.0) : 0.0;
    final isCompleted = video.userProgress?.completed ?? false;

    return GestureDetector(
      // La carte entière (miniature + informations) doit recevoir le clic,
      // y compris dans les zones occupées par les widgets décoratifs.
      behavior: HitTestBehavior.opaque,
      onTap: onTap,
      child: Material(
        color: Colors.transparent,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(4),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // ✅ Miniature : prend l'espace disponible
              Expanded(
                child: _buildThumbnail(
                  subjectColor: subjectColor,
                  isCompleted: isCompleted,
                  progressPercent: progressPercent,
                  duration: video.formattedDuration,
                ),
              ),
              const SizedBox(height: 8),

              // ✅ Infos : hauteur minimale
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _buildAvatar(subjectColor, authorAvatar),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          video.title,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 13,
                            height: 1.25,
                            fontWeight: FontWeight.w600,
                            color: textPrimary,
                            letterSpacing: -0.2,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          authorName ?? 'E-learningAI',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 11,
                            color: textSecondary,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Row(
                          children: [
                            Flexible(
                              child: Text(
                                '${_formatViews(viewsCount ?? video.viewsCount)} vues',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: TextStyle(
                                  fontSize: 11,
                                  color: textSecondary,
                                ),
                              ),
                            ),
                            const SizedBox(width: 4),
                            Text(
                              '•',
                              style: TextStyle(
                                fontSize: 11,
                                color: textSecondary,
                              ),
                            ),
                            const SizedBox(width: 4),
                            Flexible(
                              child: Text(
                                publishedAt ?? _formatDate(video.createdAt),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: TextStyle(
                                  fontSize: 11,
                                  color: textSecondary,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  _buildMenuButton(isDark),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ============================================================
  // MINIATURE 16:9
  // ============================================================

  Widget _buildThumbnail({
    required Color subjectColor,
    required bool isCompleted,
    required double progressPercent,
    required String duration,
  }) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: Stack(
        fit: StackFit.expand,
        children: [
          // 1. Fond dégradé (fallback si l'image ne charge pas)
          Container(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  subjectColor,
                  subjectColor.withValues(alpha: 0.7),
                ],
              ),
            ),
          ),

          // 2. Miniature générée (si disponible)
          if (video.thumbnailUrl != null && video.thumbnailUrl!.isNotEmpty)
            Positioned.fill(
              child: Image.network(
                _resolveThumbnailUrl(video.thumbnailUrl!),
                fit: BoxFit.cover,
                loadingBuilder: (context, child, progress) {
                  if (progress == null) return child;
                  return Container(
                    color: Colors.black12,
                    child: const Center(
                      child: SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                    ),
                  );
                },
                errorBuilder: (_, __, ___) => const SizedBox.shrink(),
              ),
            ),

          // 3. Bouton play central
          Center(
            child: Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                color: Colors.black.withValues(alpha: 0.5),
                shape: BoxShape.circle,
              ),
              child: const Icon(
                Icons.play_arrow_rounded,
                color: Colors.white,
                size: 32,
              ),
            ),
          ),

          // 4. Badge "Terminé"
          if (isCompleted)
            Positioned(
              top: 8,
              left: 8,
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 8,
                  vertical: 4,
                ),
                decoration: BoxDecoration(
                  color: Colors.black.withValues(alpha: 0.8),
                  borderRadius: BorderRadius.circular(4),
                ),
                child: const Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.check_circle,
                        color: Colors.white, size: 12),
                    SizedBox(width: 4),
                    Text(
                      'Terminé',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ),
            ),

          // 5. Durée en bas à droite
          Positioned(
            bottom: 8,
            right: 8,
            child: Container(
              padding: const EdgeInsets.symmetric(
                horizontal: 6,
                vertical: 3,
              ),
              decoration: BoxDecoration(
                color: Colors.black.withValues(alpha: 0.8),
                borderRadius: BorderRadius.circular(4),
              ),
              child: Text(
                duration,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 11,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ),

          // 6. Barre de progression (si en cours)
          if (progressPercent > 0 && !isCompleted)
            Positioned(
              bottom: 0,
              left: 0,
              right: 0,
              child: Container(
                height: 3,
                color: Colors.white.withValues(alpha: 0.3),
                child: FractionallySizedBox(
                  alignment: Alignment.centerLeft,
                  widthFactor: progressPercent,
                  child: Container(color: const Color(0xFFFF0000)),
                ),
              ),
            ),
        ],
      ),
    );
  }

  // ============================================================
  // RÉSOLUTION DE L'URL DE LA MINIATURE
  // ============================================================

  /// Construit l'URL complète de la miniature.
  ///
  /// - Si l'URL est absolue (`http://...`), on la garde telle quelle.
  /// - Si elle est relative (`/uploads/...`), on préfixe avec `baseUrl`.
  String _resolveThumbnailUrl(String url) {
    // URL déjà absolue
    if (url.startsWith('http://') || url.startsWith('https://')) {
      return url;
    }

    // Retirer un éventuel `/api/v1` en fin de baseUrl
    String base = EnvironmentConfig.baseUrl;
    if (base.endsWith('/api/v1')) {
      base = base.substring(0, base.length - 7);
    }
    if (base.endsWith('/api/v1/')) {
      base = base.substring(0, base.length - 8);
    }

    // S'assurer qu'il n'y a pas de double slash
    if (base.endsWith('/') && url.startsWith('/')) {
      return '$base${url.substring(1)}';
    }
    if (!base.endsWith('/') && !url.startsWith('/')) {
      return '$base/$url';
    }

    return '$base$url';
  }

  // ============================================================
  // AVATAR
  // ============================================================

  Widget _buildAvatar(Color color, String? avatar) {
    if (avatar != null && avatar.isNotEmpty) {
      if (avatar.startsWith('http')) {
        return CircleAvatar(
          radius: 14,
          backgroundImage: NetworkImage(avatar),
          backgroundColor: color,
        );
      }
      return CircleAvatar(
        radius: 14,
        backgroundColor: color.withValues(alpha: 0.2),
        child: Text(
          avatar,
          style: TextStyle(
            fontSize: 11,
            fontWeight: FontWeight.w600,
            color: color,
          ),
        ),
      );
    }

    return Container(
      width: 28,
      height: 28,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [color, color.withValues(alpha: 0.7)],
        ),
        shape: BoxShape.circle,
      ),
      child: const Center(
        child: Icon(Icons.school_rounded, color: Colors.white, size: 14),
      ),
    );
  }

  // ============================================================
  // MENU
  // ============================================================

  Widget _buildMenuButton(bool isDark) {
    return SizedBox(
      width: 24,
      height: 24,
      child: IconButton(
        padding: EdgeInsets.zero,
        icon: Icon(
          Icons.more_vert_rounded,
          size: 18,
          color: isDark ? Colors.white70 : Colors.black54,
        ),
        onPressed: () {},
      ),
    );
  }

  // ============================================================
  // UTILITAIRES
  // ============================================================

  String _formatViews(int views) {
    if (views < 1000) return '$views';
    if (views < 1000000) {
      return '${(views / 1000).toStringAsFixed(1).replaceAll('.0', '')} k';
    }
    return '${(views / 1000000).toStringAsFixed(1).replaceAll('.0', '')} M';
  }

  String _formatDate(DateTime? date) {
    if (date == null) return '';
    final now = DateTime.now();
    final diff = now.difference(date);
    if (diff.inDays < 1) {
      if (diff.inHours < 1) {
        if (diff.inMinutes < 1) return 'à l\'instant';
        return 'il y a ${diff.inMinutes} min';
      }
      return 'il y a ${diff.inHours} h';
    }
    if (diff.inDays < 7) return 'il y a ${diff.inDays} j';
    if (diff.inDays < 30) {
      return 'il y a ${(diff.inDays / 7).floor()} sem.';
    }
    if (diff.inDays < 365) {
      return 'il y a ${(diff.inDays / 30).floor()} mois';
    }
    return 'il y a ${(diff.inDays / 365).floor()} an(s)';
  }
}