import 'package:flutter/material.dart';

import '../../../../core/network/api_client.dart';

class TeacherExerciseConsole extends StatefulWidget {
  const TeacherExerciseConsole({
    super.key,
    required this.apiClient,
  });

  final ApiClient apiClient;

  @override
  State<TeacherExerciseConsole> createState() => _TeacherExerciseConsoleState();
}

class _TeacherExerciseConsoleState extends State<TeacherExerciseConsole> {
  final _formKey = GlobalKey<FormState>();
  final _title = TextEditingController();
  final _description = TextEditingController();
  final _question = TextEditingController();
  final _level = TextEditingController(text: '4ème');
  final _choices = TextEditingController();
  final _correctAnswer = TextEditingController();
  final _acceptedAnswers = TextEditingController();
  final _hints = TextEditingController();
  final _explanation = TextEditingController();
  final Map<String, TextEditingController> _feedbackControllers = {};

  List<Map<String, dynamic>> _subjects = [];
  List<Map<String, dynamic>> _pendingReviews = [];
  int? _subjectId;
  String _difficulty = 'medium';
  String _answerType = 'short_text';
  String? _draftId;
  String? _draftTitle;
  String? _pageError;
  String? _reviewError;
  bool _loadingSubjects = true;
  bool _loadingReviews = true;
  bool _savingDraft = false;
  bool _publishing = false;

  @override
  void initState() {
    super.initState();
    _loadSubjects();
    _loadReviews();
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _question.dispose();
    _level.dispose();
    _choices.dispose();
    _correctAnswer.dispose();
    _acceptedAnswers.dispose();
    _hints.dispose();
    _explanation.dispose();
    for (final controller in _feedbackControllers.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _loadSubjects() async {
    setState(() => _loadingSubjects = true);
    try {
      final response = await widget.apiClient.get('/subjects/default');
      final data = response.data;
      if (data is! List) {
        throw const FormatException('La liste des matières est invalide.');
      }
      final values = data
          .whereType<Map>()
          .map((item) => Map<String, dynamic>.from(item))
          .where((item) => item['id'] is num)
          .toList();
      if (!mounted) return;
      setState(() {
        _subjects = values;
        _subjectId = values.isNotEmpty ? (values.first['id'] as num).toInt() : null;
        _pageError = values.isEmpty ? 'Aucune matière n’est configurée.' : null;
      });
    } catch (_) {
      if (mounted) setState(() => _pageError = 'Impossible de charger les matières.');
    } finally {
      if (mounted) setState(() => _loadingSubjects = false);
    }
  }

  Future<void> _loadReviews() async {
    setState(() => _loadingReviews = true);
    try {
      final response = await widget.apiClient.get('/exercises/reviews/pending');
      final data = response.data;
      final raw = data is Map ? data['items'] : null;
      if (raw is! List) {
        throw const FormatException('La file de correction est invalide.');
      }
      if (!mounted) return;
      setState(() {
        _reviewError = null;
        _pendingReviews = raw
            .whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item))
            .toList();
      });
    } catch (_) {
      if (mounted) setState(() => _reviewError = 'Impossible de charger les réponses à corriger.');
    } finally {
      if (mounted) setState(() => _loadingReviews = false);
    }
  }

  List<String> _splitLines(String value) => value
      .split('\n')
      .map((item) => item.trim())
      .where((item) => item.isNotEmpty)
      .toList();

  Future<void> _saveDraft() async {
    if (!_formKey.currentState!.validate()) return;
    if (_subjectId == null) {
      _showMessage('Sélectionnez une matière.');
      return;
    }

    if (_answerType == 'single_choice') {
      final choices = _splitLines(_choices.text);
      if (choices.length < 2 || !_splitLines(_choices.text).contains(_correctAnswer.text.trim())) {
        _showMessage('Ajoutez au moins deux choix et indiquez la bonne réponse parmi eux.');
        return;
      }
    }

    setState(() {
      _savingDraft = true;
      _pageError = null;
    });

    try {
      final payload = <String, dynamic>{
        'subject_id': _subjectId,
        'title': _title.text.trim(),
        'description': _description.text.trim(),
        'question': _question.text.trim(),
        'level': _level.text.trim(),
        'difficulty': _difficulty,
        'answer_type': _answerType,
        'choices': _answerType == 'single_choice' ? _splitLines(_choices.text) : <String>[],
        'correct_answer': _answerType == 'open_text' ? null : _correctAnswer.text.trim(),
        'accepted_answers': _splitLines(_acceptedAnswers.text),
        'numeric_tolerance': 0.01,
        'hints': _splitLines(_hints.text),
        'explanation': _explanation.text.trim(),
        'points': 10,
        'time_limit_seconds': 300,
      };
      final response = await widget.apiClient.post('/exercises', data: payload);
      final data = response.data;
      if (data is! Map || data['id'] == null) {
        throw const FormatException('Le brouillon créé est invalide.');
      }
      if (!mounted) return;
      setState(() {
        _draftId = data['id'].toString();
        _draftTitle = _title.text.trim();
      });
      _showMessage('Brouillon enregistré. Relisez-le avant publication.');
    } catch (error) {
      if (mounted) {
        setState(() => _pageError = _messageFromError(error, 'Le brouillon n’a pas pu être enregistré.'));
      }
    } finally {
      if (mounted) setState(() => _savingDraft = false);
    }
  }

  Future<void> _publishDraft() async {
    final id = _draftId;
    if (id == null) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Publier cet exercice ?'),
        content: const Text(
          'La publication le rendra visible aux élèves. Confirmez uniquement après avoir vérifié la consigne, le corrigé, les indices et le niveau.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Continuer la relecture'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Publier'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;

    setState(() => _publishing = true);
    try {
      await widget.apiClient.post('/exercises/$id/publish');
      if (!mounted) return;
      setState(() {
        _draftId = null;
        _draftTitle = null;
        _title.clear();
        _description.clear();
        _question.clear();
        _choices.clear();
        _correctAnswer.clear();
        _acceptedAnswers.clear();
        _hints.clear();
        _explanation.clear();
      });
      _showMessage('Exercice publié.');
    } catch (error) {
      if (mounted) setState(() => _pageError = _messageFromError(error, 'La publication a échoué.'));
    } finally {
      if (mounted) setState(() => _publishing = false);
    }
  }

  Future<void> _review(Map<String, dynamic> item, bool correct) async {
    final id = (item['attempt_id'] ?? '').toString();
    final feedback = _feedbackControllers[id]?.text.trim() ?? '';
    if (feedback.length < 5) {
      _showMessage('Écrivez une appréciation d’au moins cinq caractères.');
      return;
    }

    try {
      await widget.apiClient.post(
        '/exercises/attempts/$id/review',
        data: {
          'is_correct': correct,
          'score_percent': correct ? 100.0 : 0.0,
          'feedback': feedback,
        },
      );
      if (!mounted) return;
      setState(() {
        _pendingReviews.removeWhere((entry) => entry['attempt_id'] == id);
        _feedbackControllers.remove(id)?.dispose();
      });
      _showMessage('Correction enregistrée et transmise à l’élève.');
    } catch (error) {
      if (mounted) _showMessage(_messageFromError(error, 'La correction n’a pas été enregistrée.'));
    }
  }

  String _messageFromError(Object error, String fallback) {
    try {
      final response = (error as dynamic).response;
      final data = response?.data;
      if (data is Map && data['detail'] is String) {
        return data['detail'] as String;
      }
    } catch (_) {
      // The fallback is intentionally generic; technical details stay in logs.
    }
    return fallback;
  }

  void _showMessage(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Espace enseignant'),
          bottom: const TabBar(
            tabs: [
              Tab(icon: Icon(Icons.rate_review_outlined), text: 'À corriger'),
              Tab(icon: Icon(Icons.add_circle_outline), text: 'Créer un exercice'),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            _buildReviewTab(),
            _buildCreateTab(),
          ],
        ),
      ),
    );
  }

  Widget _buildReviewTab() {
    if (_loadingReviews) return const Center(child: CircularProgressIndicator());
    if (_reviewError != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(_reviewError!, textAlign: TextAlign.center),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _loadReviews,
              icon: const Icon(Icons.refresh),
              label: const Text('Réessayer'),
            ),
          ],
        ),
      );
    }
    if (_pendingReviews.isEmpty) {
      return RefreshIndicator(
        onRefresh: _loadReviews,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          children: const [
            SizedBox(height: 150),
            Icon(Icons.task_alt, size: 52),
            SizedBox(height: 12),
            Center(child: Text('Aucune réponse en attente de correction.')),
          ],
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _loadReviews,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _pendingReviews.length,
        itemBuilder: (context, index) {
          final item = _pendingReviews[index];
          final id = (item['attempt_id'] ?? '').toString();
          final controller = _feedbackControllers.putIfAbsent(
            id,
            () => TextEditingController(),
          );
          return Card(
            margin: const EdgeInsets.only(bottom: 14),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    (item['exercise_title'] ?? 'Exercice').toString(),
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${item['student_name'] ?? 'Élève'} · tentative ${item['attempt_number'] ?? 1}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  const Divider(height: 22),
                  const Text('Consigne', style: TextStyle(fontWeight: FontWeight.w600)),
                  const SizedBox(height: 5),
                  SelectableText((item['question'] ?? '').toString()),
                  const SizedBox(height: 12),
                  const Text('Réponse de l’élève', style: TextStyle(fontWeight: FontWeight.w600)),
                  const SizedBox(height: 5),
                  SelectableText((item['answer'] ?? '').toString()),
                  const SizedBox(height: 14),
                  TextField(
                    controller: controller,
                    minLines: 2,
                    maxLines: 5,
                    decoration: const InputDecoration(
                      labelText: 'Appréciation pédagogique',
                      hintText: 'Expliquez le résultat et indiquez comment progresser.',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 10,
                    runSpacing: 8,
                    children: [
                      FilledButton.icon(
                        onPressed: () => _review(item, true),
                        icon: const Icon(Icons.check),
                        label: const Text('Valider'),
                      ),
                      OutlinedButton.icon(
                        onPressed: () => _review(item, false),
                        icon: const Icon(Icons.edit_note),
                        label: const Text('À retravailler'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildCreateTab() {
    if (_loadingSubjects) return const Center(child: CircularProgressIndicator());
    if (_subjects.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(_pageError ?? 'Aucune matière disponible.'),
        ),
      );
    }

    return Form(
      key: _formKey,
      child: ListView(
        padding: const EdgeInsets.all(18),
        children: [
          Text(
            'Préparer un exercice',
            style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          const Text(
            'Les exercices sont d’abord enregistrés en brouillon. Vous les publiez vous-même après vérification.',
          ),
          const SizedBox(height: 18),
          DropdownButtonFormField<int>(
            value: _subjectId,
            decoration: const InputDecoration(labelText: 'Matière', border: OutlineInputBorder()),
            items: _subjects.map((subject) {
              final id = (subject['id'] as num).toInt();
              return DropdownMenuItem<int>(
                value: id,
                child: Text((subject['name'] ?? 'Matière').toString()),
              );
            }).toList(),
            onChanged: _savingDraft || _draftId != null
                ? null
                : (value) => setState(() => _subjectId = value),
          ),
          const SizedBox(height: 12),
          _textField(_title, 'Titre', requiredField: true),
          const SizedBox(height: 12),
          _textField(_description, 'Objectif et description', maxLines: 3),
          const SizedBox(height: 12),
          _textField(_question, 'Consigne de l’exercice', requiredField: true, maxLines: 5),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(child: _textField(_level, 'Niveau', requiredField: true)),
              const SizedBox(width: 12),
              Expanded(
                child: DropdownButtonFormField<String>(
                  value: _difficulty,
                  decoration: const InputDecoration(labelText: 'Difficulté', border: OutlineInputBorder()),
                  items: const [
                    DropdownMenuItem(value: 'easy', child: Text('Facile')),
                    DropdownMenuItem(value: 'medium', child: Text('Moyen')),
                    DropdownMenuItem(value: 'hard', child: Text('Difficile')),
                  ],
                  onChanged: _savingDraft || _draftId != null
                      ? null
                      : (value) => setState(() => _difficulty = value ?? 'medium'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            value: _answerType,
            decoration: const InputDecoration(labelText: 'Type de réponse', border: OutlineInputBorder()),
            items: const [
              DropdownMenuItem(value: 'single_choice', child: Text('Choix unique')),
              DropdownMenuItem(value: 'numeric', child: Text('Réponse numérique')),
              DropdownMenuItem(value: 'short_text', child: Text('Réponse courte')),
              DropdownMenuItem(value: 'open_text', child: Text('Réponse rédigée à corriger')),
            ],
            onChanged: _savingDraft || _draftId != null
                ? null
                : (value) => setState(() => _answerType = value ?? 'short_text'),
          ),
          if (_answerType == 'single_choice') ...[
            const SizedBox(height: 12),
            _textField(_choices, 'Choix proposés (un par ligne)', requiredField: true, maxLines: 5),
          ],
          if (_answerType != 'open_text') ...[
            const SizedBox(height: 12),
            _textField(_correctAnswer, 'Réponse attendue', requiredField: true),
          ],
          if (_answerType == 'short_text') ...[
            const SizedBox(height: 12),
            _textField(_acceptedAnswers, 'Variantes acceptées (une par ligne)', maxLines: 3),
          ],
          const SizedBox(height: 12),
          _textField(_hints, 'Indices progressifs (un par ligne)', maxLines: 4),
          const SizedBox(height: 12),
          _textField(_explanation, 'Explication pédagogique après réponse', maxLines: 4),
          const SizedBox(height: 18),
          if (_draftId == null)
            FilledButton.icon(
              onPressed: _savingDraft ? null : _saveDraft,
              icon: _savingDraft
                  ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                  : const Icon(Icons.save_outlined),
              label: const Text('Enregistrer le brouillon'),
            )
          else
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Brouillon enregistré', style: TextStyle(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    Text(_draftTitle ?? ''),
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      onPressed: _publishing ? null : _publishDraft,
                      icon: _publishing
                          ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                          : const Icon(Icons.publish),
                      label: const Text('Publier après vérification'),
                    ),
                    TextButton(
                      onPressed: _publishing ? null : () => Navigator.pop(context),
                      child: const Text('Quitter sans publier (le brouillon reste enregistré)'),
                    ),
                  ],
                ),
              ),
            ),
          if (_pageError != null) ...[
            const SizedBox(height: 12),
            Text(_pageError!, style: const TextStyle(color: Colors.red)),
          ],
        ],
      ),
    );
  }

  Widget _textField(
    TextEditingController controller,
    String label, {
    bool requiredField = false,
    int maxLines = 1,
  }) {
    return TextFormField(
      controller: controller,
      enabled: !_savingDraft && _draftId == null,
      minLines: maxLines == 1 ? 1 : maxLines,
      maxLines: maxLines,
      decoration: InputDecoration(labelText: label, border: const OutlineInputBorder()),
      validator: requiredField
          ? (value) => value == null || value.trim().isEmpty ? 'Ce champ est obligatoire.' : null
          : null,
    );
  }
}
