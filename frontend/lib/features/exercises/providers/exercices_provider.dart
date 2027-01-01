import 'dart:math';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

import '../../../core/network/api_client.dart';
import '../data/models/exercice.dart';

class ExercicesProvider extends ChangeNotifier {
  ExercicesProvider({required ApiClient apiClient}) : _apiClient = apiClient;

  final ApiClient _apiClient;

  List<Exercice> _allExercices = [];
  List<Exercice> _filteredExercices = [];
  String _selectedSubject = 'Toutes';
  String _selectedLevel = 'Tous';
  String _selectedDifficulty = 'Toutes';
  String _searchQuery = '';
  bool _isLoading = false;
  String? _errorMessage;

  List<Exercice> get exercices => List.unmodifiable(_filteredExercices);
  List<Exercice> get allExercices => List.unmodifiable(_allExercices);
  bool get isLoading => _isLoading;
  bool get hasExercices => _filteredExercices.isNotEmpty;
  String? get errorMessage => _errorMessage;
  String get selectedSubject => _selectedSubject;
  String get selectedLevel => _selectedLevel;
  String get selectedDifficulty => _selectedDifficulty;
  String get searchQuery => _searchQuery;

  int get totalExercices => _allExercices.length;
  int get completedExercices => _allExercices.where((item) => item.isCompleted).length;
  int get inProgressExercices => _allExercices.where((item) => item.status == ExerciceStatus.in_progress).length;
  double get completionRate => totalExercices == 0 ? 0 : completedExercices / totalExercices;

  List<String> get subjects {
    final values = _allExercices.map((item) => item.subject).where((item) => item.isNotEmpty).toSet().toList()..sort();
    return ['Toutes', ...values];
  }

  List<String> get levels {
    final values = _allExercices.map((item) => item.level).where((item) => item.isNotEmpty).toSet().toList();
    const order = ['6ème', '5ème', '4ème', '3ème', 'Seconde', 'Première', 'Terminale'];
    values.sort((a, b) {
      final ai = order.indexOf(a);
      final bi = order.indexOf(b);
      if (ai < 0 && bi < 0) return a.compareTo(b);
      if (ai < 0) return 1;
      if (bi < 0) return -1;
      return ai.compareTo(bi);
    });
    return ['Tous', ...values];
  }

  List<String> get difficulties => const ['Toutes', 'Facile', 'Moyen', 'Difficile'];

  Future<void> loadExercices({
    int? subjectId,
    String? level,
    bool includeDrafts = false,
  }) async {
    if (_isLoading) return;
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final query = <String, dynamic>{};
      if (subjectId != null) query['subject_id'] = subjectId;
      if (level != null && level.trim().isNotEmpty) query['level'] = level.trim();
      if (includeDrafts) query['include_drafts'] = true;
      query['limit'] = 100;

      final response = await _apiClient.get('/exercises', queryParameters: query);
      final data = response.data;
      final rawItems = data is Map ? data['items'] : data;
      if (rawItems is! List) {
        throw const FormatException('Le serveur a retourné une liste d’exercices invalide.');
      }
      _allExercices = rawItems
          .whereType<Map>()
          .map((item) => Exercice.fromJson(Map<String, dynamic>.from(item)))
          .where((item) => item.id.isNotEmpty)
          .toList();
      _applyFilters(notify: false);
    } catch (error, stackTrace) {
      debugPrint('Échec du chargement des exercices: $error\n$stackTrace');
      _errorMessage = _friendlyError(error);
      _allExercices = [];
      _filteredExercices = [];
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  static String createSubmissionKey() {
    final random = Random.secure();
    final bytes = List<int>.generate(16, (_) => random.nextInt(256));
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    final hex = bytes.map((value) => value.toRadixString(16).padLeft(2, '0')).join();
    return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
  }

  Future<ExerciseAttemptResult> submitAnswer({
    required String exerciseId,
    required String answer,
    String? submissionKey,
  }) async {
    final trimmed = answer.trim();
    if (trimmed.isEmpty) {
      throw ArgumentError('Saisissez une réponse avant de valider.');
    }

    final idempotencyKey = submissionKey ?? createSubmissionKey();

    final response = await _apiClient.post(
      '/exercises/$exerciseId/attempts',
      data: {
        'answer': trimmed,
        'submission_key': idempotencyKey,
      },
    );
    if (response.data is! Map) {
      throw const FormatException('La correction reçue est invalide.');
    }

    final result = ExerciseAttemptResult.fromJson(
      Map<String, dynamic>.from(response.data as Map),
    );
    final index = _allExercices.indexWhere((item) => item.id == exerciseId);
    if (index >= 0) {
      final current = _allExercices[index];
      final mastered = result.isCorrect == true || current.isCompleted;
      _allExercices[index] = current.copyWith(
        attemptCount: current.attemptCount + 1,
        isCompleted: mastered,
        lastScorePercent: result.scorePercent,
        status: mastered
            ? ExerciceStatus.completed
            : ExerciceStatus.in_progress,
      );
      _applyFilters(notify: false);
      notifyListeners();
    }
    return result;
  }

  Future<List<ExerciseAttemptResult>> loadMyAttempts(String exerciseId) async {
    final response = await _apiClient.get(
      '/exercises/attempts/me',
      queryParameters: {'exercise_id': exerciseId, 'limit': 20},
    );
    final data = response.data;
    final rawItems = data is Map ? data['items'] : null;
    if (rawItems is! List) {
      throw const FormatException('L’historique des tentatives est invalide.');
    }
    return rawItems
        .whereType<Map>()
        .map((item) => ExerciseAttemptResult.fromJson(
              Map<String, dynamic>.from(item),
            ))
        .toList();
  }

  String _friendlyError(Object error) {
    if (error is DioException) {
      final status = error.response?.statusCode;
      if (status == 401) return 'Votre session a expiré. Connectez-vous à nouveau.';
      if (status == 503) return 'Le service pédagogique est temporairement indisponible.';
      if (status == 404) return 'Le service des exercices n’est pas disponible sur ce serveur.';
      if (error.response == null) return 'Impossible de joindre le serveur. Vérifiez votre connexion.';
    }
    if (error is FormatException) return error.message;
    return 'Les exercices n’ont pas pu être chargés. Réessayez.';
  }

  void setSubject(String value) {
    _selectedSubject = value;
    _applyFilters();
  }

  void setLevel(String value) {
    _selectedLevel = value;
    _applyFilters();
  }

  void setDifficulty(String value) {
    _selectedDifficulty = value;
    _applyFilters();
  }

  void setSearchQuery(String value) {
    _searchQuery = value;
    _applyFilters();
  }

  void resetFilters() {
    _selectedSubject = 'Toutes';
    _selectedLevel = 'Tous';
    _selectedDifficulty = 'Toutes';
    _searchQuery = '';
    _applyFilters();
  }

  void _applyFilters({bool notify = true}) {
    _filteredExercices = _allExercices.where((exercise) {
      if (_selectedSubject != 'Toutes' && exercise.subject != _selectedSubject) return false;
      if (_selectedLevel != 'Tous' && exercise.level != _selectedLevel) return false;
      if (_selectedDifficulty != 'Toutes' && exercise.difficultyLabel != _selectedDifficulty) return false;
      if (_searchQuery.isNotEmpty) {
        final query = _searchQuery.toLowerCase();
        final matches = exercise.title.toLowerCase().contains(query) ||
            exercise.description.toLowerCase().contains(query) ||
            exercise.subject.toLowerCase().contains(query) ||
            exercise.question.toLowerCase().contains(query);
        if (!matches) return false;
      }
      return true;
    }).toList()
      ..sort((a, b) {
        if (a.status == ExerciceStatus.in_progress && b.status != ExerciceStatus.in_progress) return -1;
        if (b.status == ExerciceStatus.in_progress && a.status != ExerciceStatus.in_progress) return 1;
        return a.title.compareTo(b.title);
      });
    if (notify) notifyListeners();
  }
}
