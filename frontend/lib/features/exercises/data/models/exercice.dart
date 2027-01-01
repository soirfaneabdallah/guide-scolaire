import 'package:flutter/material.dart';

enum ExerciceDifficulty { easy, medium, hard }
enum ExerciceStatus { not_started, in_progress, completed, failed }

class Exercice {
  const Exercice({
    required this.id,
    required this.title,
    required this.subject,
    required this.subjectId,
    required this.subjectSlug,
    required this.description,
    required this.question,
    this.correction,
    this.hints,
    required this.difficulty,
    required this.level,
    required this.points,
    required this.timeLimit,
    this.answerType = 'short_text',
    this.choices = const [],
    this.attemptCount = 0,
    this.isCompleted = false,
    this.successRate,
    this.lastScorePercent,
    this.lastAttempt,
    this.status = ExerciceStatus.not_started,
  });

  final String id;
  final String title;
  final String subject;
  final int subjectId;
  final String subjectSlug;
  final String description;
  final String question;
  final String? correction;
  final List<String>? hints;
  final ExerciceDifficulty difficulty;
  final String level;
  final int points;
  final int timeLimit;
  final String answerType;
  final List<String> choices;
  final int attemptCount;
  final bool isCompleted;
  final double? successRate;
  final double? lastScorePercent;
  final DateTime? lastAttempt;
  final ExerciceStatus status;

  factory Exercice.fromJson(Map<String, dynamic> json) {
    final rawDifficulty = (json['difficulty'] ?? 'medium').toString();
    final rawStatus = (json['status'] ?? 'not_started').toString();
    final hints = json['hints'];
    final choices = json['choices'];

    return Exercice(
      id: (json['id'] ?? '').toString(),
      title: (json['title'] ?? '').toString(),
      subject: (json['subject'] ?? '').toString(),
      subjectId: _asInt(json['subject_id'], 0),
      subjectSlug: (json['subject_slug'] ?? '').toString(),
      description: (json['description'] ?? '').toString(),
      question: (json['question'] ?? '').toString(),
      correction: json['correction']?.toString(),
      hints: hints is List ? hints.map((item) => item.toString()).toList() : null,
      difficulty: ExerciceDifficulty.values.firstWhere(
        (value) => value.name == rawDifficulty,
        orElse: () => ExerciceDifficulty.medium,
      ),
      level: (json['level'] ?? '').toString(),
      points: _asInt(json['points'], 0),
      timeLimit: _asInt(json['time_limit'], 0),
      answerType: (json['answer_type'] ?? 'short_text').toString(),
      choices: choices is List ? choices.map((item) => item.toString()).toList() : const [],
      attemptCount: _asInt(json['attempt_count'], 0),
      isCompleted: json['is_completed'] == true,
      successRate: _asDouble(json['success_rate']),
      lastScorePercent: _asDouble(json['last_score_percent']),
      lastAttempt: DateTime.tryParse((json['last_attempt'] ?? '').toString()),
      status: ExerciceStatus.values.firstWhere(
        (value) => value.name == rawStatus,
        orElse: () => ExerciceStatus.not_started,
      ),
    );
  }

  static int _asInt(dynamic value, int fallback) {
    if (value is int) return value;
    return int.tryParse(value?.toString() ?? '') ?? fallback;
  }

  static double? _asDouble(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '');
  }

  Exercice copyWith({
    int? attemptCount,
    bool? isCompleted,
    double? lastScorePercent,
    ExerciceStatus? status,
  }) {
    return Exercice(
      id: id,
      title: title,
      subject: subject,
      subjectId: subjectId,
      subjectSlug: subjectSlug,
      description: description,
      question: question,
      correction: correction,
      hints: hints,
      difficulty: difficulty,
      level: level,
      points: points,
      timeLimit: timeLimit,
      answerType: answerType,
      choices: choices,
      attemptCount: attemptCount ?? this.attemptCount,
      isCompleted: isCompleted ?? this.isCompleted,
      successRate: successRate,
      lastScorePercent: lastScorePercent ?? this.lastScorePercent,
      lastAttempt: DateTime.now(),
      status: status ?? this.status,
    );
  }

  String get difficultyLabel {
    switch (difficulty) {
      case ExerciceDifficulty.easy:
        return 'Facile';
      case ExerciceDifficulty.medium:
        return 'Moyen';
      case ExerciceDifficulty.hard:
        return 'Difficile';
    }
  }

  Color get difficultyColor {
    switch (difficulty) {
      case ExerciceDifficulty.easy:
        return Colors.green;
      case ExerciceDifficulty.medium:
        return Colors.orange;
      case ExerciceDifficulty.hard:
        return Colors.red;
    }
  }

  String get statusLabel {
    switch (status) {
      case ExerciceStatus.not_started:
        return 'Non commencé';
      case ExerciceStatus.in_progress:
        return 'En cours';
      case ExerciceStatus.completed:
        return 'Maîtrisé';
      case ExerciceStatus.failed:
        return 'À retravailler';
    }
  }

  Color get statusColor {
    switch (status) {
      case ExerciceStatus.not_started:
        return Colors.grey;
      case ExerciceStatus.in_progress:
        return Colors.blue;
      case ExerciceStatus.completed:
        return Colors.green;
      case ExerciceStatus.failed:
        return Colors.red;
    }
  }
}

class ExerciseAttemptResult {
  const ExerciseAttemptResult({
    required this.attemptId,
    required this.attemptNumber,
    required this.status,
    required this.feedback,
    this.isCorrect,
    this.scorePercent,
    this.explanation,
  });

  final String attemptId;
  final int attemptNumber;
  final String status;
  final String feedback;
  final bool? isCorrect;
  final double? scorePercent;
  final String? explanation;

  factory ExerciseAttemptResult.fromJson(Map<String, dynamic> json) {
    final correct = json['is_correct'];
    final score = json['score_percent'];
    return ExerciseAttemptResult(
      attemptId: (json['attempt_id'] ?? '').toString(),
      attemptNumber: Exercice._asInt(json['attempt_number'], 1),
      status: (json['status'] ?? 'unknown').toString(),
      feedback: (json['feedback'] ?? '').toString(),
      isCorrect: correct is bool ? correct : null,
      scorePercent: Exercice._asDouble(score),
      explanation: json['explanation']?.toString(),
    );
  }
}
