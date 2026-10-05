// frontend/lib/features/videos/presentation/widgets/video_player_section.dart

import 'package:chewie/chewie.dart';
import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

import '../../../../../core/constants/app_colors.dart';

/// Section lecteur vidéo avec gestion loading / error / lecture.
class VideoPlayerSection extends StatelessWidget {
  final VideoPlayerController? videoController;
  final ChewieController? chewieController;
  final bool isLoading;
  final String? error;
  final VoidCallback onRetry;

  const VideoPlayerSection({
    super.key,
    required this.videoController,
    required this.chewieController,
    required this.isLoading,
    required this.error,
    required this.onRetry,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.black,
      child: AspectRatio(
        aspectRatio: 16 / 9,
        child: _buildContent(),
      ),
    );
  }

  Widget _buildContent() {
    if (isLoading) return const _LoadingState();
    if (error != null) return _ErrorState(message: error!, onRetry: onRetry);
    if (chewieController != null &&
        chewieController!.videoPlayerController.value.isInitialized) {
      return Chewie(controller: chewieController!);
    }
    return const SizedBox.shrink();
  }
}

// ============================================================
// ÉTATS
// ============================================================

class _LoadingState extends StatelessWidget {
  const _LoadingState();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          CircularProgressIndicator(color: Colors.white),
          SizedBox(height: 16),
          Text(
            'Chargement de la vidéo...',
            style: TextStyle(color: Colors.white),
          ),
          SizedBox(height: 8),
          Text(
            'La génération peut prendre plusieurs minutes',
            style: TextStyle(color: Colors.grey, fontSize: 12),
          ),
        ],
      ),
    );
  }
}

class _ErrorState extends StatelessWidget {
  final String message;
  final VoidCallback onRetry;

  const _ErrorState({required this.message, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, color: AppColors.error, size: 64),
            const SizedBox(height: 16),
            const Text(
              'Impossible de charger la vidéo',
              style: TextStyle(color: Colors.white, fontSize: 18),
            ),
            const SizedBox(height: 8),
            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.grey),
            ),
            const SizedBox(height: 24),
            ElevatedButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh),
              label: const Text('Réessayer'),
            ),
          ],
        ),
      ),
    );
  }
}