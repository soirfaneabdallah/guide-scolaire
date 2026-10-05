// frontend/lib/features/videos/data/repositories/video_player_repository.dart

import 'package:dio/dio.dart';

import '../../../../core/network/api_client.dart';
import '../../data/models/suggestion_model.dart';
import "../../data/models/comment_model.dart";

/// Repository pour les données du lecteur vidéo.
class VideoPlayerRepository {
  final ApiClient apiClient;

  VideoPlayerRepository({required this.apiClient});

  Dio get _dio => apiClient.dio;

  // ============================================================
  // SUGGESTIONS
  // ============================================================

  Future<List<SuggestionModel>> fetchSuggestions({
    required String scriptId,
    int limit = 6,
  }) async {
    final response = await _dio.get(
      '/videos/$scriptId/suggestions',
      queryParameters: {'limit': limit},
    );

    final list = response.data['suggestions'] as List? ?? [];
    return list
        .map((j) => SuggestionModel.fromJson(j as Map<String, dynamic>))
        .toList();
  }

  // ============================================================
  // COMMENTAIRES — CHARGEMENT
  // ============================================================

  Future<List<CommentModel>> fetchComments(String scriptId) async {
    final response = await _dio.get('/videos/$scriptId/comments');

    final list = response.data['comments'] as List? ?? [];
    return list
        .map((j) => CommentModel.fromJson(j as Map<String, dynamic>))
        .toList();
  }

  // ============================================================
  // COMMENTAIRES — SOUMISSION
  // ============================================================

  /// Soumet un commentaire.
  ///
  /// - Si [parentId] est `null` → nouveau thread.
  /// - Si [parentId] est non-null → réponse à un commentaire existant.
  Future<CommentSubmitResult> submitComment({
    required String scriptId,
    required String text,
    String? parentId,               // ✅ LE PARAMÈTRE ICI
  }) async {
    final response = await _dio.post(
      '/videos/$scriptId/comments',
      data: {
        'text': text,
        if (parentId != null) 'parent_id': parentId,
      },
    );

    final data = response.data;
    return CommentSubmitResult(
      comment: CommentModel.fromJson(data['comment']),
      aiResponse: data['ai_response'] != null
          ? CommentModel.fromJson(data['ai_response'])
          : null,
      sceneRegenerated: data['scene_regenerated'] == true,
      message: data['message'] as String? ?? 'Commentaire publié',
    );
  }

  // ============================================================
  // COMMENTAIRES — SUPPRESSION
  // ============================================================

  Future<void> deleteComment({
    required String scriptId,
    required String commentId,
  }) async {
    await _dio.delete('/videos/$scriptId/comments/$commentId');
  }
}

// ============================================================
// RÉSULTAT DE SOUMISSION
// ============================================================

class CommentSubmitResult {
  final CommentModel comment;
  final CommentModel? aiResponse;
  final bool sceneRegenerated;
  final String message;

  const CommentSubmitResult({
    required this.comment,
    required this.aiResponse,
    required this.sceneRegenerated,
    required this.message,
  });
}