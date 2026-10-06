// frontend/lib/features/videos/presentation/widgets/step1_topic_input.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../providers/video_generation_provider.dart';

class Step1TopicInput extends StatefulWidget {
  const Step1TopicInput({super.key});

  @override
  State<Step1TopicInput> createState() => _Step1TopicInputState();
}

class _Step1TopicInputState extends State<Step1TopicInput> {
  final _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<VideoGenerationProvider>();
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 640),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // En-tête
              Icon(
                Icons.auto_awesome,
                size: 64,
                color: AppColors.primary,
              ),
              const SizedBox(height: 24),
              Text(
                'Quel sujet veux-tu apprendre ?',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 28,
                  fontWeight: FontWeight.w700,
                  color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                ),
              ),
              const SizedBox(height: 12),
              Text(
                'Décris librement. L\'IA va analyser et te poser quelques questions.',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 15,
                  color: isDark ? Colors.white70 : Colors.black54,
                ),
              ),
              const SizedBox(height: 40),

              // Sujet
              TextField(
                controller: _controller,
                onChanged: provider.setTopic,
                maxLines: 3,
                minLines: 2,
                autofocus: true,
                style: TextStyle(
                  fontSize: 16,
                  color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                ),
                decoration: InputDecoration(
                  hintText: 'Ex: Le théorème de Pythagore, la photosynthèse...',
                  hintStyle: TextStyle(
                    fontSize: 16,
                    color: isDark ? Colors.white38 : Colors.black26,
                  ),
                  filled: true,
                  fillColor:
                      isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF5F5F5),
                  contentPadding: const EdgeInsets.all(16),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                    borderSide: BorderSide.none,
                  ),
                  enabledBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                    borderSide: BorderSide.none,
                  ),
                  focusedBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                    borderSide: const BorderSide(
                      color: AppColors.primary,
                      width: 2,
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 24),

              // Niveau + Durée
              Row(
                children: [
                  Expanded(
                    child: _buildLevelSelector(provider, isDark),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _buildDurationSelector(provider, isDark),
                  ),
                ],
              ),
              const SizedBox(height: 32),

              // Bouton
              SizedBox(
                height: 52,
                child: ElevatedButton.icon(
                  onPressed: provider.topic.trim().isEmpty
                      ? null
                      : () => provider.analyzeTopic(),
                  icon: const Icon(Icons.psychology_rounded),
                  label: const Text(
                    'Analyser le sujet',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    foregroundColor: Colors.white,
                    disabledBackgroundColor: AppColors.primary.withValues(alpha: 0.4),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildLevelSelector(VideoGenerationProvider provider, bool isDark) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF5F5F5),
        borderRadius: BorderRadius.circular(12),
      ),
      child: DropdownButtonHideUnderline(
        child: DropdownButton<String>(
          value: provider.level,
          isExpanded: true,
          dropdownColor: isDark ? const Color(0xFF1F1F1F) : Colors.white,
          style: TextStyle(
            color: isDark ? Colors.white : const Color(0xFF0F0F0F),
            fontSize: 14,
          ),
          items: const [
            DropdownMenuItem(value: '6ème', child: Text('6ème')),
            DropdownMenuItem(value: '5ème', child: Text('5ème')),
            DropdownMenuItem(value: '4ème', child: Text('4ème')),
            DropdownMenuItem(value: '3ème', child: Text('3ème')),
            DropdownMenuItem(value: 'Seconde', child: Text('Seconde')),
            DropdownMenuItem(value: 'Première', child: Text('Première')),
            DropdownMenuItem(value: 'Terminale', child: Text('Terminale')),
          ],
          onChanged: (v) => v != null ? provider.setLevel(v) : null,
        ),
      ),
    );
  }

  Widget _buildDurationSelector(VideoGenerationProvider provider, bool isDark) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF5F5F5),
        borderRadius: BorderRadius.circular(12),
      ),
      child: DropdownButtonHideUnderline(
        child: DropdownButton<int>(
          value: provider.durationSeconds,
          isExpanded: true,
          dropdownColor: isDark ? const Color(0xFF1F1F1F) : Colors.white,
          style: TextStyle(
            color: isDark ? Colors.white : const Color(0xFF0F0F0F),
            fontSize: 14,
          ),
          items: const [
            DropdownMenuItem(value: 300, child: Text('5 min')),
            DropdownMenuItem(value: 600, child: Text('10 min')),
            DropdownMenuItem(value: 900, child: Text('15 min')),
            DropdownMenuItem(value: 1200, child: Text('20 min')),
          ],
          onChanged: (v) => v != null ? provider.setDuration(v) : null,
        ),
      ),
    );
  }
}