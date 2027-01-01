import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/network/api_client.dart';
import '../../../auth/providers/auth_provider.dart';
import '../../providers/exercices_provider.dart';
import '../widgets/exercice_stats.dart';
import '../widgets/exercice_filter.dart';
import '../widgets/exercice_card.dart';
import 'exercice_detail_screen.dart';
import 'teacher_exercise_console.dart';

class ExercicesScreen extends StatefulWidget {
  const ExercicesScreen({super.key});

  @override
  State<ExercicesScreen> createState() => _ExercicesScreenState();
}

class _ExercicesScreenState extends State<ExercicesScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<ExercicesProvider>().loadExercices();
    });
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<ExercicesProvider>();
    final role = context.watch<AuthProvider>().user?.role?.toLowerCase();
    final canManageExercises = {'teacher', 'educator', 'admin'}.contains(role);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final isMobile = MediaQuery.of(context).size.width < 600;

    return Scaffold(
      backgroundColor: isDark ? AppColors.darkBackground : AppColors.background,
      appBar: AppBar(
        title: const Text('Exercices'),
        backgroundColor: isDark ? AppColors.surfaceDark : AppColors.surface,
        elevation: 0,
        actions: [
          if (canManageExercises)
            IconButton(
              icon: const Icon(Icons.school_outlined),
              tooltip: 'Espace enseignant',
              onPressed: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => TeacherExerciseConsole(
                      apiClient: context.read<ApiClient>(),
                    ),
                  ),
                );
              },
            ),
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Actualiser',
            onPressed: provider.isLoading ? null : provider.loadExercices,
          ),
        ],
      ),
      body: provider.isLoading && provider.allExercices.isEmpty
          ? const Center(child: CircularProgressIndicator())
          : Padding(
              padding: EdgeInsets.all(isMobile ? 12 : 16),
              child: Column(
                children: [
                  const ExerciceStats(),
                  const SizedBox(height: 16),
                  const ExerciceFilter(),
                  const SizedBox(height: 16),
                  Expanded(
                    child: _buildExerciseContent(provider),
                  ),
                ],
              ),
            ),
    );
  }

  Widget _buildExerciseContent(ExercicesProvider provider) {
    if (provider.errorMessage != null && provider.allExercices.isEmpty) {
      return Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.cloud_off_outlined, size: 48),
              const SizedBox(height: 12),
              const Text(
                'Impossible de charger les exercices',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 8),
              Text(provider.errorMessage!, textAlign: TextAlign.center),
              const SizedBox(height: 16),
              FilledButton.icon(
                onPressed: provider.isLoading ? null : provider.loadExercices,
                icon: const Icon(Icons.refresh),
                label: const Text('Réessayer'),
              ),
            ],
          ),
        ),
      );
    }

    if (!provider.hasExercices) {
      return Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.menu_book_outlined, size: 48),
              const SizedBox(height: 12),
              const Text(
                'Aucun exercice publié pour le moment',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 8),
              Text(
                'Les exercices apparaîtront ici après leur validation et leur publication par un enseignant.',
                textAlign: TextAlign.center,
                style: TextStyle(color: AppColors.textSecondary, height: 1.4),
              ),
              const SizedBox(height: 16),
              OutlinedButton.icon(
                onPressed: provider.isLoading ? null : provider.loadExercices,
                icon: const Icon(Icons.refresh),
                label: const Text('Actualiser'),
              ),
            ],
          ),
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: provider.loadExercices,
      child: ListView.builder(
        physics: const AlwaysScrollableScrollPhysics(),
        itemCount: provider.exercices.length,
        itemBuilder: (context, index) {
          final exercice = provider.exercices[index];
          return Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: ExerciceCard(
              exercice: exercice,
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => ExerciceDetailScreen(exercice: exercice),
                  ),
                );
              },
            ),
          );
        },
      ),
    );
  }
}
