// frontend/lib/features/videos/presentation/providers/video_player_provider.dart

import 'package:flutter/material.dart';

import '../../data/models/comment_model.dart';
import '../../data/models/suggestion_model.dart';
import '../../data/repositories/video_player_repository.dart'; 

/// État central du lecteur vidéo.
///
/// Gère : suggestions, commentaires, soumission, suppression, threading.
class VideoPlayerProvider extends ChangeNotifier {
  final VideoPlayerRepository repository;   // ← UTILISE la classe importée
  final String scriptId;

  VideoPlayerProvider({
    required this.repository,
    required this.scriptId,
  });

  // ============================================================
  // SUGGESTIONS
  // ============================================================

  List<SuggestionModel> _suggestions = [];
  bool _isLoadingSuggestions = true;

  List<SuggestionModel> get suggestions => _suggestions;
  bool get isLoadingSuggestions => _isLoadingSuggestions;

  // ============================================================
  // COMMENTAIRES
  // ============================================================

  List<CommentModel> _comments = [];
  bool _isLoadingComments = true;
  bool _isSendingComment = false;

  List<CommentModel> get comments => _comments;

  /// Commentaires racines (sans parent_id).
  List<CommentModel> get rootComments =>
      _comments.where((c) => c.parentId == null).toList();

  /// Réponses à un commentaire donné.
  List<CommentModel> repliesTo(String parentId) {
    final replies = _comments.where((c) => c.parentId == parentId).toList();
    replies.sort((a, b) => a.createdAt.compareTo(b.createdAt));
    return replies;
  }

  bool hasReplies(String commentId) =>
      _comments.any((c) => c.parentId == commentId);

  int replyCount(String commentId) =>
      _comments.where((c) => c.parentId == commentId).length;

  bool get isLoadingComments => _isLoadingComments;
  bool get isSendingComment => _isSendingComment;

  /// Nombre total de commentaires (racines + réponses).
  int get totalCommentCount => _comments.length;

  /// Nombre de threads (questions racines).
  int get threadCount => rootComments.length;

  /// Callback déclenché quand une scène a été régénérée.
  VoidCallback? onSceneRegenerated;

  // ============================================================
  // CHARGEMENT
  // ============================================================

  Future<void> loadAll() async {
    await Future.wait([
      loadSuggestions(),
      loadComments(),
    ]);
  }

  Future<void> loadSuggestions({int limit = 6}) async {
    _isLoadingSuggestions = true;
    notifyListeners();

    try {
      _suggestions = await repository.fetchSuggestions(
        scriptId: scriptId,
        limit: limit,
      );
    } catch (e) {
      debugPrint('❌ [Provider] loadSuggestions: $e');
      _suggestions = [];
    } finally {
      _isLoadingSuggestions = false;
      notifyListeners();
    }
  }

  Future<void> loadComments() async {
    _isLoadingComments = true;
    notifyListeners();

    try {
      _comments = await repository.fetchComments(scriptId);
    } catch (e) {
      debugPrint('❌ [Provider] loadComments: $e');
      _comments = [];
    } finally {
      _isLoadingComments = false;
      notifyListeners();
    }
  }

  // ============================================================
  // SOUMISSION
  // ============================================================

  Future<CommentSubmitResult?> submitComment(
    String text, {
    String? parentId,
  }) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _isSendingComment) return null;

    final optimistic = CommentModel(
      id: 'temp_${DateTime.now().millisecondsSinceEpoch}',
      author: 'Moi',
      avatar: 'M',
      text: trimmed,
      createdAt: 'À l\'instant',
      likes: 0,
      isAi: false,
      parentId: parentId,
    );

    _comments.add(optimistic);
    _isSendingComment = true;
    notifyListeners();

    try {
      final result = await repository.submitComment(
        scriptId: scriptId,
        text: trimmed,
        parentId: parentId,
      );

      final idx = _comments.indexWhere((c) => c.id == optimistic.id);
      if (idx != -1) _comments[idx] = result.comment;

      if (result.aiResponse != null) {
        _comments.add(result.aiResponse!);
      }

      if (result.sceneRegenerated) {
        onSceneRegenerated?.call();
      }

      return result;
    } catch (e) {
      debugPrint('❌ [Provider] submitComment: $e');
      _comments.removeWhere((c) => c.id == optimistic.id);
      return null;
    } finally {
      _isSendingComment = false;
      notifyListeners();
    }
  }

  // ============================================================
  // SUPPRESSION
  // ============================================================

  Future<bool> deleteComment(CommentModel comment) async {
    try {
      await repository.deleteComment(
        scriptId: scriptId,
        commentId: comment.id,
      );

      _comments.removeWhere(
        (c) => c.id == comment.id || c.parentId == comment.id,
      );
      notifyListeners();
      return true;
    } catch (e) {
      debugPrint('❌ [Provider] deleteComment: $e');
      return false;
    }
  }
}