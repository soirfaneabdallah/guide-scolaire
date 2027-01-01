// frontend/lib/features/videos/presentation/providers/video_generation_provider.dart

import 'dart:async';
import 'package:flutter/material.dart';
import '../../../../core/network/api_client.dart';
import '../../data/models/video_analysis.dart';
import '../../data/models/video_quota_model.dart';

// ============================================================
// ÉTAPES DE GÉNÉRATION
// ============================================================

enum GenerationStep {
  idle,
  analyzing,
  questioning,
  generating,
  generatingCode,
  rendering,
  synthesizing,
  assembling,
  ready,
  error,
}

extension GenerationStepX on GenerationStep {
  bool get isGenerating =>
      this == GenerationStep.generating ||
      this == GenerationStep.generatingCode ||
      this == GenerationStep.rendering ||
      this == GenerationStep.synthesizing ||
      this == GenerationStep.assembling;

  String get label {
    switch (this) {
      case GenerationStep.idle:
        return 'Saisie du sujet';
      case GenerationStep.analyzing:
        return 'Analyse du sujet';
      case GenerationStep.questioning:
        return 'Questions de clarification';
      case GenerationStep.generating:
        return 'Génération en cours';
      case GenerationStep.generatingCode:
        return 'Génération du script';
      case GenerationStep.rendering:
        return 'Rendu des animations';
      case GenerationStep.synthesizing:
        return 'Synthèse vocale';
      case GenerationStep.assembling:
        return 'Montage final';
      case GenerationStep.ready:
        return 'Vidéo prête';
      case GenerationStep.error:
        return 'Erreur';
    }
  }
}

class GenerationLog {
  final DateTime timestamp;
  final String message;
  final LogLevel level;

  GenerationLog({
    required this.timestamp,
    required this.message,
    this.level = LogLevel.info,
  });
}

enum LogLevel { info, success, warning, error }

// ============================================================
// PROVIDER
// ============================================================

class VideoGenerationProvider extends ChangeNotifier {
  VideoGenerationProvider({
    required this.apiClient,
    required this.subjectId,
    this.subjectName,
    this.initialLevel = '4ème',
  }) : _level = initialLevel;

  final ApiClient apiClient;
  final int subjectId;
  final String? subjectName;
  final String initialLevel;

  // État
  GenerationStep _step = GenerationStep.idle;
  String? _error;

  // Étape 1 : sujet
  String _topic = '';
  String _level;
  int _durationSeconds = 600;

  // Étape 2 : analyse
  VideoAnalysis? _analysis;
  double _analysisProgress = 0.0;
  String _analysisStatus = '';

  // Étape 3 : réponses
  final Map<String, String> _userAnswers = {};

  // Étape 4 : génération
  String? _jobId;
  String? _scriptId;
  int _generationProgress = 0;
  String _generationStatus = '';
  final List<GenerationLog> _logs = [];
  Timer? _pollingTimer;
  Timer? _elapsedTimer;
  int _elapsedSeconds = 0;

  // Quota
  VideoQuotaModel? _quota;
  bool _isLoadingQuota = false;
  String? _quotaError;

  // ============================================================
  // GETTERS
  // ============================================================

  GenerationStep get step => _step;
  String? get error => _error;

  String get topic => _topic;
  String get level => _level;
  int get durationSeconds => _durationSeconds;

  VideoAnalysis? get analysis => _analysis;
  double get analysisProgress => _analysisProgress;
  String get analysisStatus => _analysisStatus;

  Map<String, String> get userAnswers => _userAnswers;

  String? get jobId => _jobId;
  String? get scriptId => _scriptId;
  int get generationProgress => _generationProgress;
  String get generationStatus => _generationStatus;
  List<GenerationLog> get logs => List.unmodifiable(_logs);
  int get elapsedSeconds => _elapsedSeconds;

  VideoQuotaModel? get quota => _quota;
  bool get isLoadingQuota => _isLoadingQuota;
  String? get quotaError => _quotaError;

  // ============================================================
  // NOUVEAUX GETTERS (AJOUT)
  // ============================================================

  /// Progression globale (0.0 → 1.0) selon l'étape en cours.
  double get progress {
    switch (_step) {
      case GenerationStep.idle:
        return 0.0;
      case GenerationStep.analyzing:
        return _analysisProgress * 0.2; // 0 → 20 %
      case GenerationStep.questioning:
        return 0.2; // 20 %
      case GenerationStep.generating:
      case GenerationStep.generatingCode:
      case GenerationStep.rendering:
      case GenerationStep.synthesizing:
      case GenerationStep.assembling:
        // 20 % → 100 % selon la progression de génération
        return 0.2 + (_generationProgress / 100.0) * 0.8;
      case GenerationStep.ready:
        return 1.0;
      case GenerationStep.error:
        return 0.0;
    }
  }

  /// Libellé de l'étape en cours (utilise l'extension).
  String get stepLabel => _step.label;

  String get formattedElapsed {
    final min = _elapsedSeconds ~/ 60;
    final sec = _elapsedSeconds % 60;
    return '${min.toString().padLeft(2, '0')}:${sec.toString().padLeft(2, '0')}';
  }

  // ============================================================
  // ÉTAPE 1 : SAISIE
  // ============================================================

  void setTopic(String topic) {
    _topic = topic;
    notifyListeners();
  }

  void setLevel(String level) {
    _level = level;
    notifyListeners();
  }

  void setDuration(int seconds) {
    _durationSeconds = seconds;
    notifyListeners();
  }

  // ============================================================
  // QUOTA
  // ============================================================

  Future<void> loadQuota() async {
    _isLoadingQuota = true;
    _quotaError = null;
    notifyListeners();

    try {
      final response = await apiClient.dio.get('/videos/quota');
      _quota = VideoQuotaModel.fromJson(
        response.data as Map<String, dynamic>,
      );
    } catch (e) {
      _quotaError = e.toString();
      debugPrint('❌ Erreur chargement quota : $e');
    } finally {
      _isLoadingQuota = false;
      notifyListeners();
    }
  }

  Future<void> refreshQuota() async {
    await loadQuota();
  }

  bool hasEnoughQuota(int seconds) {
    if (_quota == null) return true;
    return _quota!.remainingSeconds >= seconds;
  }

  // ============================================================
  // ÉTAPE 2 : ANALYSE DU SUJET
  // ============================================================

  Future<void> analyzeTopic() async {
    if (_topic.trim().isEmpty) {
      _error = 'Saisis un sujet';
      notifyListeners();
      return;
    }

    _step = GenerationStep.analyzing;
    _error = null;
    _analysisProgress = 0.0;
    _analysisStatus = 'Envoi au serveur...';
    _logs.clear();
    _addLog('Démarrage de l\'analyse', LogLevel.info);
    notifyListeners();

    try {
      _analysisStatus = 'Le serveur analyse ton sujet...';
      _analysisProgress = 0.3;
      notifyListeners();

      final response = await apiClient.dio.post(
        '/videos/analyze-topic',
        data: {
          'topic': _topic,
          'level': _level,
        },
      );

      _analysisProgress = 1.0;
      _analysisStatus = 'Analyse terminée';
      notifyListeners();

      _analysis = VideoAnalysis.fromJson(response.data);

      _addLog('Matière : ${_analysis!.subject}', LogLevel.success);
      _addLog('Notion : ${_analysis!.notion}', LogLevel.success);
      _addLog(
        '${_analysis!.concepts.length} concepts identifiés',
        LogLevel.info,
      );

      for (final q in _analysis!.questions) {
        if (q.defaultIndex != null &&
            q.defaultIndex! < q.options.length) {
          _userAnswers[q.id] = q.options[q.defaultIndex!];
        } else if (q.options.isNotEmpty) {
          _userAnswers[q.id] = q.options[0];
        }
      }

      _step = GenerationStep.questioning;
      notifyListeners();

    } catch (e) {
      _error = 'Erreur d\'analyse : $e';
      _addLog('Erreur : $e', LogLevel.error);
      _step = GenerationStep.error;
      notifyListeners();
    }
  }

  // ============================================================
  // ÉTAPE 3 : RÉPONSES
  // ============================================================

  void setAnswer(String questionId, String answer) {
    _userAnswers[questionId] = answer;
    notifyListeners();
  }

  // ============================================================
  // ÉTAPE 4 : GÉNÉRATION
  // ============================================================

  Future<void> startGeneration() async {
    if (!hasEnoughQuota(_durationSeconds)) {
      _error = 'Quota insuffisant pour cette durée';
      notifyListeners();
      return;
    }

    _step = GenerationStep.generating;
    _error = null;
    _generationProgress = 0;
    _generationStatus = 'Lancement...';
    _logs.clear();
    _elapsedSeconds = 0;
    _scriptId = null;

    _addLog('Lancement de la génération', LogLevel.info);
    notifyListeners();

    _startElapsedTimer();

    try {
      final response = await apiClient.dio.post(
        '/videos/generate',
        data: {
          'prompt': _topic,
          'subject_id': subjectId,
          'level': _level,
          'duration_seconds': _durationSeconds,
          'answers': _userAnswers,
        },
      );

      _jobId = response.data['job_id'];
      _addLog('Job créé : $_jobId', LogLevel.success);
      notifyListeners();

      _startPolling();

    } catch (e) {
      _error = 'Erreur de lancement : $e';
      _addLog('Erreur : $e', LogLevel.error);
      _step = GenerationStep.error;
      _stopTimers();
      notifyListeners();
    }
  }

  /// Annule la génération en cours.
  Future<void> cancelGeneration() async {
    if (_jobId == null) {
      _stopTimers();
      _step = GenerationStep.idle;
      notifyListeners();
      return;
    }

    try {
      await apiClient.dio.delete('/videos/job/$_jobId');
      _addLog('Génération annulée', LogLevel.warning);
    } catch (e) {
      debugPrint('❌ Erreur annulation : $e');
      _addLog('Erreur annulation : $e', LogLevel.error);
    } finally {
      _stopTimers();
      _jobId = null;
      _step = GenerationStep.idle;
      _generationProgress = 0;
      _generationStatus = '';
      notifyListeners();
    }
  }

  // ============================================================
  // POLLING
  // ============================================================

  void _startPolling() {
    _pollingTimer?.cancel();
    _pollingTimer = Timer.periodic(
      const Duration(seconds: 3),
      (_) => _checkStatus(),
    );
  }

  Future<void> _checkStatus() async {
    if (_jobId == null) return;

    try {
      final response = await apiClient.dio.get(
        '/videos/status/$_jobId',
      );

      final status = response.data['status'] as String?;
      final progress = response.data['progress'] as int? ?? 0;

      _generationProgress = progress;
      _generationStatus = _statusLabel(status, progress);

      // 🆕 Mettre à jour _step selon le statut backend
      _step = _mapStatusToStep(status);

      notifyListeners();

      if (_shouldLogStatus(status, progress)) {
        _addLog(
          _generationStatus,
          status == 'ready' ? LogLevel.success : LogLevel.info,
        );
      }

      if (status == 'ready') {
        final scriptId = response.data['script_id'] as String?;
        if (scriptId == null || scriptId.trim().isEmpty) {
          _stopTimers();
          _error =
              'Le serveur a terminé la génération sans retourner l’identifiant de la vidéo.';
          _step = GenerationStep.error;
          _addLog(_error!, LogLevel.error);
          notifyListeners();
          return;
        }

        _scriptId = scriptId.trim();
        _stopTimers();
        _step = GenerationStep.ready;
        _generationProgress = 100;
        _addLog('Vidéo prête !', LogLevel.success);
        notifyListeners();
        refreshQuota();
      } else if (status == 'failed') {
        _stopTimers();
        _error = response.data['error_message'] ?? 'Erreur inconnue';
        _step = GenerationStep.error;
        _addLog('Échec : $_error', LogLevel.error);
        notifyListeners();
      }

    } catch (e) {
      debugPrint('❌ Erreur polling : $e');
    }
  }

  /// Mappe le statut backend vers l'enum d'étape.
  GenerationStep _mapStatusToStep(String? status) {
    switch (status) {
      case 'pending':
        return GenerationStep.generating;
      case 'generating_code':
        return GenerationStep.generatingCode;
      case 'rendering':
        return GenerationStep.rendering;
      case 'synthesizing':
        return GenerationStep.synthesizing;
      case 'assembling':
        return GenerationStep.assembling;
      case 'ready':
        return GenerationStep.ready;
      case 'failed':
        return GenerationStep.error;
      default:
        return GenerationStep.generating;
    }
  }

  bool _shouldLogStatus(String? status, int progress) {
    if (_logs.isEmpty) return true;
    final lastLog = _logs.last.message;
    return lastLog != _generationStatus;
  }

  String _statusLabel(String? status, int progress) {
    switch (status) {
      case 'pending':
        return 'En attente...';
      case 'generating_code':
        return 'Génération du script ($progress%)';
      case 'rendering':
        return 'Rendu des animations ($progress%)';
      case 'synthesizing':
        return 'Synthèse vocale ($progress%)';
      case 'assembling':
        return 'Montage final ($progress%)';
      case 'ready':
        return 'Vidéo prête !';
      case 'failed':
        return 'Échec';
      default:
        return 'Traitement...';
    }
  }

  // ============================================================
  // TIMERS
  // ============================================================

  void _startElapsedTimer() {
    _elapsedTimer?.cancel();
    _elapsedTimer = Timer.periodic(
      const Duration(seconds: 1),
      (_) {
        _elapsedSeconds++;
        notifyListeners();
      },
    );
  }

  void _stopTimers() {
    _pollingTimer?.cancel();
    _pollingTimer = null;
    _elapsedTimer?.cancel();
    _elapsedTimer = null;
  }

  // ============================================================
  // LOGS
  // ============================================================

  void _addLog(String message, LogLevel level) {
    _logs.add(GenerationLog(
      timestamp: DateTime.now(),
      message: message,
      level: level,
    ));
    notifyListeners();
  }

  // ============================================================
  // ACTIONS
  // ============================================================

  void reset() {
    _stopTimers();
    _step = GenerationStep.idle;
    _error = null;
    _topic = '';
    _level = initialLevel;
    _durationSeconds = 600;
    _analysis = null;
    _analysisProgress = 0;
    _analysisStatus = '';
    _userAnswers.clear();
    _jobId = null;
    _scriptId = null;
    _generationProgress = 0;
    _generationStatus = '';
    _logs.clear();
    _elapsedSeconds = 0;
    notifyListeners();
  }

  @override
  void dispose() {
    _stopTimers();
    super.dispose();
  }
}