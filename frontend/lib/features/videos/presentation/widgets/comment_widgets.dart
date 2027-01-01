// frontend/lib/features/videos/presentation/widgets/comment_widgets.dart

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

import '../../../../../core/constants/app_colors.dart';
import '../../data/models/comment_model.dart';

// ============================================================
// TUILE COMMENTAIRE UTILISATEUR (avec réponses imbriquées)
// ============================================================

class CommentThread extends StatelessWidget {
  final CommentModel comment;
  final List<CommentModel> replies;
  final VoidCallback onDelete;
  final VoidCallback onReply;

  const CommentThread({
    super.key,
    required this.comment,
    required this.replies,
    required this.onDelete,
    required this.onReply,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // --- Question utilisateur ---
          _UserCommentBlock(
            comment: comment,
            onDelete: onDelete,
            onReply: onReply,
          ),

          // --- Réponses imbriquées ---
          if (replies.isNotEmpty) ...[
            const SizedBox(height: 12),
            Padding(
              padding: const EdgeInsets.only(left: 30),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: replies.map((r) {
                  if (r.isAi) return _AiResponseBlock(comment: r);
                  return _UserCommentBlock(
                    comment: r,
                    isReply: true,
                    onDelete: onDelete,
                    onReply: onReply,
                  );
                }).toList(),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

// ============================================================
// BLOC COMMENTAIRE UTILISATEUR
// ============================================================

class _UserCommentBlock extends StatelessWidget {
  final CommentModel comment;
  final bool isReply;
  final VoidCallback onDelete;
  final VoidCallback onReply;

  const _UserCommentBlock({
    required this.comment,
    this.isReply = false,
    required this.onDelete,
    required this.onReply,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        UserAvatar(
          initials: comment.avatar,
          avatarUrl: comment.avatarUrl,
          radius: isReply ? 14 : 18,
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _CommentHeader(
                author: comment.author,
                time: comment.createdAt,
                canDelete: comment.canDelete,
                onDelete: onDelete,
              ),
              const SizedBox(height: 4),
              Text(
                comment.text,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 14,
                  height: 1.5,
                ),
              ),
              const SizedBox(height: 8),
              _CommentActions(
                likes: comment.likes,
                onReply: onReply,
              ),
            ],
          ),
        ),
      ],
    );
  }
}

// ============================================================
// BLOC RÉPONSE IA (visuellement distinct)
// ============================================================

class _AiResponseBlock extends StatelessWidget {
  final CommentModel comment;

  const _AiResponseBlock({required this.comment});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          // Fond légèrement distinct
          color: AppColors.primarySoft.withValues(alpha: 0.06),
          // Bordure gauche épaisse = signature visuelle de l'IA
          border: Border(
            left: BorderSide(
              color: AppColors.primaryLight,
              width: 3,
            ),
          ),
          borderRadius: BorderRadius.circular(8),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // En-tête : logo + nom + badge
            Row(
              children: [
                // ✅ LOGO DE L'APPLICATION
                const AppLogo(size: 20),
                const SizedBox(width: 8),
                const Text(
                  'Assistant IA',
                  style: TextStyle(
                    color: AppColors.primaryLight,
                    fontWeight: FontWeight.w600,
                    fontSize: 13,
                  ),
                ),
                const SizedBox(width: 8),
                _AiBadge(),
                if (comment.sceneRegenerated) ...[
                  const SizedBox(width: 6),
                  _SceneCorrectedBadge(),
                ],
                const Spacer(),
                Text(
                  comment.createdAt,
                  style: const TextStyle(
                    color: AppColors.textTertiaryDark,
                    fontSize: 11,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            // Contenu
            Text(
              comment.text,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 14,
                height: 1.6,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ============================================================
// AVATAR UTILISATEUR (photo ou initiales)
// ============================================================

class UserAvatar extends StatelessWidget {
  final String initials;
  final String? avatarUrl;
  final double radius;

  const UserAvatar({
    super.key,
    required this.initials,
    this.avatarUrl,
    this.radius = 18,
  });

  @override
  Widget build(BuildContext context) {
    // Si une URL d'avatar existe → afficher la photo
    if (avatarUrl != null && avatarUrl!.isNotEmpty) {
      return CircleAvatar(
        radius: radius,
        backgroundColor: AppColors.darkSurfaceAlt,
        backgroundImage: NetworkImage(avatarUrl!),
        onBackgroundImageError: (_, __) {
          // Fallback sur les initiales si l'image ne charge pas
        },
        child: null,
      );
    }

    // Sinon → afficher les initiales
    return CircleAvatar(
      radius: radius,
      backgroundColor: AppColors.primary.withValues(alpha: 0.2),
      child: Text(
        initials,
        style: TextStyle(
          color: AppColors.primaryLight,
          fontWeight: FontWeight.bold,
          fontSize: radius * 0.65,
        ),
      ),
    );
  }
}

// ============================================================
// LOGO DE L'APPLICATION
// ============================================================

class AppLogo extends StatelessWidget {
  final double size;
  const AppLogo({super.key, this.size = 24});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        gradient: AppColors.primaryGradient,
        borderRadius: BorderRadius.circular(size * 0.25),
      ),
      child: Center(
        child: SvgPicture.asset(
          'assets/images/logo.svg',
          width: size * 0.65,
          height: size * 0.65,
          colorFilter: const ColorFilter.mode(
            Colors.white,
            BlendMode.srcIn,
          ),
        ),
      ),
    );
  }
}

// ============================================================
// HEADER COMMENTAIRE
// ============================================================

class _CommentHeader extends StatelessWidget {
  final String author;
  final String time;
  final bool canDelete;
  final VoidCallback onDelete;

  const _CommentHeader({
    required this.author,
    required this.time,
    required this.canDelete,
    required this.onDelete,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Text(
          author,
          style: const TextStyle(
            color: Colors.white,
            fontWeight: FontWeight.w600,
            fontSize: 13,
          ),
        ),
        const SizedBox(width: 8),
        Text(
          time,
          style: const TextStyle(
            color: AppColors.textTertiaryDark,
            fontSize: 11,
          ),
        ),
        const Spacer(),
        if (canDelete)
          IconButton(
            onPressed: onDelete,
            icon: const Icon(
              Icons.delete_outline,
              size: 16,
              color: AppColors.textTertiaryDark,
            ),
            padding: EdgeInsets.zero,
            constraints: const BoxConstraints(minWidth: 24, minHeight: 24),
            tooltip: 'Supprimer',
          ),
      ],
    );
  }
}

// ============================================================
// ACTIONS COMMENTAIRE
// ============================================================

class _CommentActions extends StatelessWidget {
  final int likes;
  final VoidCallback onReply;

  const _CommentActions({
    required this.likes,
    required this.onReply,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        _ActionButton(
          icon: Icons.thumb_up_outlined,
          label: '$likes',
          onTap: () {},
        ),
        const SizedBox(width: 12),
        _ActionButton(
          icon: Icons.thumb_down_outlined,
          onTap: () {},
        ),
        const SizedBox(width: 16),
        _TextAction(
          label: 'Répondre',
          onTap: onReply,
        ),
      ],
    );
  }
}

class _ActionButton extends StatelessWidget {
  final IconData icon;
  final String? label;
  final VoidCallback onTap;

  const _ActionButton({
    required this.icon,
    this.label,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(4),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
        child: Row(
          children: [
            Icon(icon, size: 14, color: AppColors.textTertiaryDark),
            if (label != null) ...[
              const SizedBox(width: 4),
              Text(
                label!,
                style: const TextStyle(
                  color: AppColors.textTertiaryDark,
                  fontSize: 11,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _TextAction extends StatelessWidget {
  final String label;
  final VoidCallback onTap;

  const _TextAction({required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(4),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
        child: Text(
          label,
          style: const TextStyle(
            color: AppColors.textTertiaryDark,
            fontSize: 11,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
    );
  }
}

// ============================================================
// BADGES
// ============================================================

class _AiBadge extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: AppColors.primaryLight.withValues(alpha: 0.15),
        borderRadius: BorderRadius.circular(4),
      ),
      child: const Text(
        'IA',
        style: TextStyle(
          color: AppColors.primaryLight,
          fontSize: 9,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.5,
        ),
      ),
    );
  }
}

class _SceneCorrectedBadge extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: AppColors.success.withValues(alpha: 0.15),
        borderRadius: BorderRadius.circular(4),
      ),
      child: const Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.check_circle, size: 10, color: AppColors.success),
          SizedBox(width: 3),
          Text(
            'CORRIGÉ',
            style: TextStyle(
              color: AppColors.success,
              fontSize: 9,
              fontWeight: FontWeight.bold,
              letterSpacing: 0.5,
            ),
          ),
        ],
      ),
    );
  }
}