// frontend/lib/features/videos/presentation/screens/create_video_screen.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/network/api_client.dart';
import '../providers/video_generation_provider.dart';
import '../widgets/step1_topic_input.dart';
import '../widgets/step2_analysis.dart';
import '../widgets/step3_questions.dart';
import '../widgets/step4_generation.dart';

class CreateVideoScreen extends StatelessWidget {
  const CreateVideoScreen({
    super.key,
    required this.subjectId,
    this.subjectName,
    this.initialLevel = '4ème',
  });

  final int subjectId;
  final String? subjectName;
  final String initialLevel;

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider(
      create: (context) => VideoGenerationProvider(
        apiClient: context.read<ApiClient>(),
        subjectId: subjectId,
        subjectName: subjectName,
        initialLevel: initialLevel,
      ),
      child: const _CreateVideoContent(),
    );
  }
}

class _CreateVideoContent extends StatelessWidget {
  const _CreateVideoContent();

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Scaffold(
      backgroundColor: isDark ? const Color(0xFF0A0A0A) : Colors.white,
      appBar: AppBar(
        backgroundColor: isDark ? const Color(0xFF0A0A0A) : Colors.white,
        foregroundColor: isDark ? Colors.white : const Color(0xFF0F0F0F),
        elevation: 0,
        title: const Text(
          'Créer une vidéo',
          style: TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
      body: Consumer<VideoGenerationProvider>(
        builder: (context, provider, _) {
          final step = provider.step;

          // Étape 1 : saisie
          if (step == GenerationStep.idle) {
            return const Step1TopicInput();
          }

          // Étape 2 : analyse
          if (step == GenerationStep.analyzing) {
            return const Step2Analysis();
          }

          // Étape 3 : questions
          if (step == GenerationStep.questioning) {
            return const Step3Questions();
          }

          // Étape 4 : génération (toutes les sous-étapes + ready + error)
          if (step.isGenerating ||
              step == GenerationStep.ready ||
              step == GenerationStep.error) {
            return const Step4Generation();
          }

          // Fallback (ne devrait jamais arriver)
          return const Step1TopicInput();
        },
      ),
    );
  }
}