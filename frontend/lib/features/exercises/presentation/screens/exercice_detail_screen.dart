import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/routing/app_routes.dart';
import '../../data/models/exercice.dart';
import '../../providers/exercices_provider.dart';

class ExerciceDetailScreen extends StatefulWidget {
  const ExerciceDetailScreen({
    super.key,
    required this.exercice,
  });

  final Exercice exercice;

  @override
  State<ExerciceDetailScreen> createState() => _ExerciceDetailScreenState();
}

class _ExerciceDetailScreenState extends State<ExerciceDetailScreen> {
  final TextEditingController _answerController = TextEditingController();
  String? _selectedChoice;
  ExerciseAttemptResult? _result;
  String? _errorMessage;
  bool _isSubmitting = false;
  String? _submissionKey;

  @override
  void dispose() {
    _answerController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final answer = widget.exercice.answerType == 'single_choice'
        ? (_selectedChoice ?? '')
        : _answerController.text;
    if (answer.trim().isEmpty) {
      setState(() => _errorMessage = 'Saisissez une réponse avant de continuer.');
      return;
    }

    setState(() {
      _isSubmitting = true;
      _errorMessage = null;
    });

    try {
      final submissionKey = _submissionKey ??= ExercicesProvider.createSubmissionKey();
      final result = await context.read<ExercicesProvider>().submitAnswer(
            exerciseId: widget.exercice.id,
            answer: answer,
            submissionKey: submissionKey,
          );
      if (!mounted) return;
      setState(() {
        _result = result;
        _submissionKey = null;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _errorMessage = error is ArgumentError
            ? error.message?.toString()
            : 'La réponse n’a pas pu être enregistrée. Vérifiez la connexion et réessayez.';
      });
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  void _prepareRetry() {
    setState(() {
      _result = null;
      _errorMessage = null;
      _selectedChoice = null;
      _submissionKey = null;
      _answerController.clear();
    });
  }

  @override
  Widget build(BuildContext context) {
    final exercise = widget.exercice;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final surface = isDark ? AppColors.surfaceDark : AppColors.surface;
    final border = isDark ? AppColors.borderDark : AppColors.border;

    return Scaffold(
      backgroundColor: isDark ? AppColors.darkBackground : AppColors.background,
      appBar: AppBar(
        title: const Text('Exercice'),
        backgroundColor: surface,
        elevation: 0,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 760),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    exercise.subject,
                    style: TextStyle(
                      color: AppColors.textSecondary,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    exercise.title,
                    style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      _InfoChip(label: 'Niveau ${exercise.level}'),
                      _InfoChip(label: exercise.difficultyLabel),
                      _InfoChip(label: '${exercise.points} points'),
                      _InfoChip(label: '${(exercise.timeLimit / 60).ceil()} min'),
                    ],
                  ),
                  if (exercise.description.isNotEmpty) ...[
                    const SizedBox(height: 18),
                    Text(
                      exercise.description,
                      style: Theme.of(context).textTheme.bodyLarge?.copyWith(height: 1.5),
                    ),
                  ],
                  const SizedBox(height: 20),
                  _Panel(
                    surface: surface,
                    border: border,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Consigne',
                          style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 10),
                        SelectableText(
                          exercise.question,
                          style: const TextStyle(fontSize: 16, height: 1.65),
                        ),
                      ],
                    ),
                  ),
                  if (exercise.hints != null && exercise.hints!.isNotEmpty) ...[
                    const SizedBox(height: 14),
                    _Panel(
                      surface: surface,
                      border: border,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Pour vous aider',
                            style: TextStyle(fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 8),
                          ...exercise.hints!.map(
                            (hint) => Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text('•  '),
                                  Expanded(child: Text(hint)),
                                ],
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: 18),
                  SizedBox(
                    width: double.infinity,
                    child: OutlinedButton.icon(
                      onPressed: () {
                        Navigator.pushNamed(
                          context,
                          AppRoutes.chat,
                          arguments: {
                            'question':
                                'Je travaille sur cet exercice : ${exercise.title}. '
                                'Voici la consigne : ${exercise.question}. '
                                'Mon niveau est ${exercise.level}. '
                                'Aide-moi avec un indice progressif et une question qui me guide, '
                                'sans donner directement la solution.',
                            'subjectId': exercise.subjectId,
                            'subjectName': exercise.subject,
                          },
                        );
                      },
                      icon: const Icon(Icons.psychology_outlined),
                      label: const Text('Demander un indice au tuteur IA'),
                    ),
                  ),
                  const SizedBox(height: 14),
                  _Panel(
                    surface: surface,
                    border: border,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Votre réponse',
                          style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 12),
                        if (exercise.answerType == 'single_choice')
                          ...exercise.choices.map(
                            (choice) => RadioListTile<String>(
                              value: choice,
                              groupValue: _selectedChoice,
                              contentPadding: EdgeInsets.zero,
                              title: Text(choice),
                              onChanged: _result == null
                                  ? (value) => setState(() {
                                        _selectedChoice = value;
                                        _submissionKey = null;
                                        _errorMessage = null;
                                      })
                                  : null,
                            ),
                          )
                        else
                          TextField(
                            controller: _answerController,
                            enabled: _result == null,
                            minLines: exercise.answerType == 'open_text' ? 4 : 1,
                            maxLines: exercise.answerType == 'open_text' ? 8 : 2,
                            keyboardType: exercise.answerType == 'numeric'
                                ? const TextInputType.numberWithOptions(decimal: true, signed: true)
                                : TextInputType.text,
                            decoration: InputDecoration(
                              hintText: exercise.answerType == 'numeric'
                                  ? 'Saisissez votre résultat'
                                  : exercise.answerType == 'open_text'
                                      ? 'Rédigez votre raisonnement'
                                      : 'Saisissez votre réponse',
                              border: const OutlineInputBorder(),
                              alignLabelWithHint: true,
                            ),
                            onChanged: (_) {
                              setState(() {
                                _submissionKey = null;
                                _errorMessage = null;
                              });
                            },
                          ),
                        if (_errorMessage != null) ...[
                          const SizedBox(height: 8),
                          Text(
                            _errorMessage!,
                            style: const TextStyle(color: Colors.red),
                          ),
                        ],
                        const SizedBox(height: 14),
                        if (_result == null)
                          SizedBox(
                            width: double.infinity,
                            child: FilledButton(
                              onPressed: _isSubmitting ? null : _submit,
                              child: _isSubmitting
                                  ? const SizedBox(
                                      width: 20,
                                      height: 20,
                                      child: CircularProgressIndicator(strokeWidth: 2),
                                    )
                                  : const Text('Valider ma réponse'),
                            ),
                          )
                        else
                          _AttemptFeedback(result: _result!),
                      ],
                    ),
                  ),
                  if (_result != null) ...[
                    const SizedBox(height: 14),
                    OutlinedButton.icon(
                      onPressed: _prepareRetry,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Faire une nouvelle tentative'),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _AttemptFeedback extends StatelessWidget {
  const _AttemptFeedback({required this.result});

  final ExerciseAttemptResult result;

  @override
  Widget build(BuildContext context) {
    final pending = result.isCorrect == null;
    final color = pending
        ? Colors.blue
        : result.isCorrect!
            ? Colors.green
            : Colors.deepOrange;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        border: Border.all(color: color.withValues(alpha: 0.35)),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                pending
                    ? Icons.rate_review_outlined
                    : result.isCorrect!
                        ? Icons.check_circle_outline
                        : Icons.lightbulb_outline,
                color: color,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  pending
                      ? 'Réponse transmise'
                      : result.isCorrect!
                          ? 'Bonne réponse'
                          : 'À retravailler',
                  style: TextStyle(color: color, fontWeight: FontWeight.w700),
                ),
              ),
              if (result.scorePercent != null)
                Text(
                  '${result.scorePercent!.toStringAsFixed(0)} %',
                  style: TextStyle(color: color, fontWeight: FontWeight.w700),
                ),
            ],
          ),
          const SizedBox(height: 8),
          Text(result.feedback),
          if (result.explanation != null && result.explanation!.isNotEmpty) ...[
            const SizedBox(height: 10),
            const Text('Explication', style: TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            Text(result.explanation!, style: const TextStyle(height: 1.5)),
          ],
          if (pending)
            const Padding(
              padding: EdgeInsets.only(top: 6),
              child: Text(
                'Aucune note automatique ne sera attribuée à une réponse rédigée.',
                style: TextStyle(fontSize: 12),
              ),
            ),
        ],
      ),
    );
  }
}

class _Panel extends StatelessWidget {
  const _Panel({
    required this.surface,
    required this.border,
    required this.child,
  });

  final Color surface;
  final Color border;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: surface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: border),
      ),
      child: child,
    );
  }
}

class _InfoChip extends StatelessWidget {
  const _InfoChip({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(label, style: const TextStyle(fontSize: 12)),
    );
  }
}
