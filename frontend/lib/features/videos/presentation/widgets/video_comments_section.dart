// frontend/lib/features/videos/presentation/widgets/video_comments_section.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../../core/constants/app_colors.dart';
import '../../data/models/comment_model.dart';
import '../providers/video_player_provider.dart';
import 'comment_widgets.dart';

/// Section commentaires complète.
///
/// Affiche :
/// - Un header avec le compteur
/// - Un champ de saisie
/// - La liste des threads (question + réponses imbriquées)
///
/// Utilise `Consumer<VideoPlayerProvider>` pour se rebuild automatiquement
/// quand les commentaires changent.
class VideoCommentsSection extends StatelessWidget {
  final TextEditingController controller;
  final ValueChanged<String> onSubmit;
  final ValueChanged<CommentModel> onDelete;
  final ValueChanged<CommentModel> onReply;

  const VideoCommentsSection({
    super.key,
    required this.controller,
    required this.onSubmit,
    required this.onDelete,
    required this.onReply,
  });

  @override
  Widget build(BuildContext context) {
    return Consumer<VideoPlayerProvider>(
      builder: (context, provider, _) {
        final roots = provider.rootComments;
        final total = provider.totalCommentCount;

        return Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _Header(
                count: total,
                isLoading: provider.isLoadingComments,
              ),
              const SizedBox(height: 20),
              _CommentInput(
                controller: controller,
                isSending: provider.isSendingComment,
                onSubmit: onSubmit,
              ),
              const SizedBox(height: 24),
              ..._buildList(provider, roots),
            ],
          ),
        );
      },
    );
  }

  List<Widget> _buildList(
    VideoPlayerProvider provider,
    List<CommentModel> roots,
  ) {
    // ----- État 1 : chargement initial -----
    if (provider.isLoadingComments) {
      return const [
        Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: CircularProgressIndicator(color: Colors.white),
          ),
        ),
      ];
    }

    // ----- État 2 : aucun commentaire -----
    if (roots.isEmpty) {
      return const [_EmptyState()];
    }

    // ----- État 3 : liste des threads -----
    return roots.map((root) {
      final replies = provider.repliesTo(root.id);
      return CommentThread(
        comment: root,
        replies: replies,
        onDelete: () => onDelete(root),
        onReply: () => onReply(root),
      );
    }).toList();
  }
}

// ============================================================
// SOUS-COMPOSANTS
// ============================================================

/// En-tête : compteur de commentaires + indicateur de chargement.
class _Header extends StatelessWidget {
  final int count;
  final bool isLoading;

  const _Header({
    required this.count,
    required this.isLoading,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Text(
          '$count commentaire${count > 1 ? 's' : ''}',
          style: const TextStyle(
            color: Colors.white,
            fontSize: 16,
            fontWeight: FontWeight.w600,
          ),
        ),
        if (isLoading) ...[
          const SizedBox(width: 12),
          const SizedBox(
            width: 14,
            height: 14,
            child: CircularProgressIndicator(
              strokeWidth: 2,
              color: Colors.white70,
            ),
          ),
        ],
      ],
    );
  }
}

/// Champ de saisie pour ajouter un commentaire.
class _CommentInput extends StatefulWidget {
  final TextEditingController controller;
  final bool isSending;
  final ValueChanged<String> onSubmit;

  const _CommentInput({
    required this.controller,
    required this.isSending,
    required this.onSubmit,
  });

  @override
  State<_CommentInput> createState() => _CommentInputState();
}

class _CommentInputState extends State<_CommentInput> {
  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Avatar de l'utilisateur courant (placeholder)
        const UserAvatar(
          initials: 'M',
          radius: 18,
        ),
        const SizedBox(width: 12),

        // Champ de saisie
        Expanded(
          child: TextField(
            controller: widget.controller,
            enabled: !widget.isSending,
            maxLines: null,
            textInputAction: TextInputAction.send,
            onSubmitted: widget.onSubmit,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 14,
            ),
            decoration: InputDecoration(
              hintText: 'Pose une question ou signale une erreur…',
              hintStyle: const TextStyle(
                color: AppColors.textTertiaryDark,
                fontSize: 14,
              ),
              filled: true,
              fillColor: AppColors.darkSurfaceAlt,
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 14,
                vertical: 12,
              ),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppColors.radiusMedium),
                borderSide: BorderSide.none,
              ),
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppColors.radiusMedium),
                borderSide: BorderSide.none,
              ),
              focusedBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppColors.radiusMedium),
                borderSide: const BorderSide(
                  color: AppColors.primaryLight,
                  width: 2,
                ),
              ),
            ),
          ),
        ),

        const SizedBox(width: 8),

        // Bouton envoyer
        IconButton(
          onPressed: widget.isSending
              ? null
              : () => widget.onSubmit(widget.controller.text),
          icon: widget.isSending
              ? const SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: Colors.white,
                  ),
                )
              : const Icon(
                  Icons.send_rounded,
                  color: AppColors.primaryLight,
                ),
          tooltip: 'Envoyer',
        ),
      ],
    );
  }
}

/// Message quand aucun commentaire n'existe.
class _EmptyState extends StatelessWidget {
  const _EmptyState();

  @override
  Widget build(BuildContext context) {
    return const Padding(
      padding: EdgeInsets.symmetric(vertical: 24),
      child: Center(
        child: Column(
          children: [
            Icon(
              Icons.chat_bubble_outline,
              color: AppColors.textTertiaryDark,
              size: 32,
            ),
            SizedBox(height: 12),
            Text(
              'Aucun commentaire pour l\'instant.\nSois le premier à réagir !',
              textAlign: TextAlign.center,
              style: TextStyle(
                color: AppColors.textTertiaryDark,
                fontSize: 13,
                height: 1.5,
              ),
            ),
          ],
        ),
      ),
    );
  }
}