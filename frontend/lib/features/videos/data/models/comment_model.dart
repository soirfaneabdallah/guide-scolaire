// frontend/lib/features/videos/data/models/comment_model.dart

class CommentModel {
  final String id;
  final String author;
  final String avatar;
  final String? avatarUrl;      // ← NOUVEAU
  final String text;
  final String createdAt;
  final int likes;
  final bool isAi;
  final String? parentId;
  final bool sceneRegenerated;
  final bool canDelete;

  const CommentModel({
    required this.id,
    required this.author,
    required this.avatar,
    this.avatarUrl,
    required this.text,
    required this.createdAt,
    required this.likes,
    required this.isAi,
    this.parentId,
    this.sceneRegenerated = false,
    this.canDelete = false,
  });

  factory CommentModel.fromJson(Map<String, dynamic> json) {
    return CommentModel(
      id: json['id'] ?? '',
      author: json['author'] ?? 'Anonyme',
      avatar: json['avatar'] ?? '?',
      avatarUrl: json['avatar_url'],
      text: json['text'] ?? '',
      createdAt: _formatTime(json['created_at']),
      likes: json['likes'] ?? 0,
      isAi: json['is_ai'] ?? false,
      parentId: json['parent_id'],
      sceneRegenerated: json['scene_regenerated'] ?? false,
      canDelete: json['can_delete'] ?? false,
    );
  }

  static String _formatTime(String? iso) {
    if (iso == null) return 'À l\'instant';
    try {
      final dt = DateTime.parse(iso);
      final diff = DateTime.now().difference(dt);
      if (diff.inMinutes < 1) return 'À l\'instant';
      if (diff.inHours < 1) return 'il y a ${diff.inMinutes} min';
      if (diff.inDays < 1) return 'il y a ${diff.inHours}h';
      return 'il y a ${diff.inDays}j';
    } catch (_) {
      return 'À l\'instant';
    }
  }
}