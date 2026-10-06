// frontend/lib/features/videos/data/models/video_analysis.dart

class VideoAnalysis {
  final String subject;         // Mathématiques
  final String notion;          // Théorème de Pythagore
  final List<String> concepts;  // [triangle rectangle, hypoténuse, ...]
  final List<AnalysisQuestion> questions;

  VideoAnalysis({
    required this.subject,
    required this.notion,
    required this.concepts,
    required this.questions,
  });

  factory VideoAnalysis.fromJson(Map<String, dynamic> json) {
    return VideoAnalysis(
      subject: json['subject'] ?? 'Général',
      notion: json['notion'] ?? '',
      concepts: (json['concepts'] as List?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      questions: (json['questions'] as List?)
              ?.map((q) => AnalysisQuestion.fromJson(q))
              .toList() ??
          [],
    );
  }
}

class AnalysisQuestion {
  final String id;
  final String question;
  final List<String> options;
  final int? defaultIndex;

  AnalysisQuestion({
    required this.id,
    required this.question,
    required this.options,
    this.defaultIndex,
  });

  factory AnalysisQuestion.fromJson(Map<String, dynamic> json) {
    return AnalysisQuestion(
      id: json['id'] ?? '',
      question: json['question'] ?? '',
      options: (json['options'] as List?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      defaultIndex: json['default_index'],
    );
  }
}

class UserAnswers {
  final Map<String, String> answers;

  UserAnswers({required this.answers});

  Map<String, dynamic> toJson() => {'answers': answers};
}