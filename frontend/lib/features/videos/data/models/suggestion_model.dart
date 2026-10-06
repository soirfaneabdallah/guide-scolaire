// frontend/lib/features/videos/data/models/suggestion_model.dart

class SuggestionModel {
  final String scriptId;
  final String title;
  final String? subjectName;
  final String? level;
  final int durationSeconds;
  final int viewsCount;
  final double ratingAverage;
  final String? thumbnailUrl;   // ✅ AJOUTÉ

  const SuggestionModel({
    required this.scriptId,
    required this.title,
    this.subjectName,
    this.level,
    required this.durationSeconds,
    required this.viewsCount,
    required this.ratingAverage,
    this.thumbnailUrl,          // ✅ AJOUTÉ
  });

  factory SuggestionModel.fromJson(Map<String, dynamic> json) {
    return SuggestionModel(
      scriptId: json['script_id'] ?? '',
      title: json['title'] ?? 'Sans titre',
      subjectName: json['subject_name'],
      level: json['level'],
      durationSeconds: json['duration_seconds'] ?? 0,
      viewsCount: json['views_count'] ?? 0,
      ratingAverage: (json['rating_average'] ?? 0).toDouble(),
      thumbnailUrl: json['thumbnail_url'],   // ✅ AJOUTÉ
    );
  }

  String get durationLabel => '${(durationSeconds / 60).ceil()} min';
  String get viewsLabel => '$viewsCount vues';
}