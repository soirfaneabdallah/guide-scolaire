// frontend/lib/features/videos/presentation/screens/video_player_screen.dart

import 'dart:async';

import 'package:chewie/chewie.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:video_player/video_player.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/network/api_client.dart';
import '../../data/models/comment_model.dart';
import '../../data/repositories/video_player_repository.dart';
import '../../data/repositories/video_repository.dart';
import '../providers/video_player_provider.dart';
import '../widgets/video_comments_section.dart';
import '../widgets/video_info_section.dart';
import '../widgets/video_player_section.dart';
import '../widgets/video_suggestions_sidebar.dart';

class VideoPlayerScreen extends StatefulWidget {
  const VideoPlayerScreen({
    super.key,
    required this.scriptId,
    this.title,
    this.subjectName,
    this.description,
    this.level,
    this.duration,
  });

  final String scriptId;
  final String? title;
  final String? subjectName;
  final String? description;
  final String? level;
  final int? duration;

  @override
  State<VideoPlayerScreen> createState() => _VideoPlayerScreenState();
}

class _VideoPlayerScreenState extends State<VideoPlayerScreen> {
  // ============================================================
  // LECTEUR
  // ============================================================
  VideoPlayerController? _videoController;
  ChewieController? _chewieController;
  bool _isLoadingPlayer = true;
  String? _playerError;

  late VideoRepository _videoRepository;
  late ApiClient _apiClient;
  Timer? _progressSyncTimer;
  double _resumePositionSeconds = 0;
  double _watchedSeconds = 0;
  double _lastObservedPositionSeconds = 0;
  bool _progressSyncInFlight = false;
  bool _progressCompleted = false;
  bool _wasPlaying = false;
  List<String> _learningObjectives = const [];
  List<String> _prerequisites = const [];
  String? _loadedDescription;

  // ============================================================
  // UI
  // ============================================================
  bool _isSidebarVisible = true;

  // ============================================================
  // COMMENTAIRES
  // ============================================================
  final TextEditingController _commentController = TextEditingController();

  /// ID du commentaire parent quand on répond à un commentaire.
  /// `null` → nouveau thread.
  String? _replyToCommentId;

  late VideoPlayerProvider _provider;

  // ============================================================
  // INITIALISATION
  // ============================================================

  @override
  void initState() {
    super.initState();

    // ✅ 1. Initialiser le provider SYNCHRONEMENT (avant le 1er build)
    _initProvider();

    // ✅ 2. Lancer l'init du player après le 1er frame
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _initializePlayer();
    });
  }

  void _initProvider() {
    _apiClient = context.read<ApiClient>();
    _videoRepository = VideoRepository(apiClient: _apiClient);
    _provider = VideoPlayerProvider(
      repository: VideoPlayerRepository(apiClient: _apiClient),
      scriptId: widget.scriptId,
    );
    _provider.onSceneRegenerated = _reloadPlayer;
    _provider.loadAll();
  }

  @override
  void dispose() {
    _progressSyncTimer?.cancel();
    final controller = _videoController;
    if (controller != null) {
      controller.removeListener(_handleVideoProgress);
      unawaited(_saveVideoProgress());
    }
    _commentController.dispose();
    _videoController?.dispose();
    _chewieController?.dispose();
    _provider.dispose();
    super.dispose();
  }

  // ============================================================
  // LECTEUR
  // ============================================================

  Future<void> _initializePlayer() async {
    try {
      // Charger la position enregistrée. Une erreur de métadonnées ne doit
      // jamais empêcher la lecture du MP4.
      try {
        final savedVideo = await _videoRepository.getVideoById(widget.scriptId);
        final savedProgress = savedVideo.userProgress;
        _resumePositionSeconds =
            savedProgress?.lastPositionSeconds ?? 0;
        _watchedSeconds = savedProgress?.watchedSeconds ?? 0;
        _learningObjectives = List<String>.from(savedVideo.learningObjectives);
        _prerequisites = List<String>.from(savedVideo.prerequisites);
        _loadedDescription = savedVideo.description;
      } catch (e) {
        debugPrint('[VideoPlayer] Progression indisponible : $e');
      }

      // Le navigateur ne sait pas toujours ajouter Authorization à une
      // balise vidéo. Demander un jeton court, limité à cette seule vidéo.
      // Ne jamais placer le JWT d'accès du compte dans une URL.
      final playbackResponse = await _apiClient.dio.post(
        '/videos/${Uri.encodeComponent(widget.scriptId)}/playback-token',
      );
      final mediaToken = playbackResponse.data['token'] as String?;
      if (mediaToken == null || mediaToken.isEmpty) {
        throw Exception('Le serveur n’a pas délivré de jeton de lecture.');
      }

      final streamUri = _apiClient.buildApiUri(
        'videos/${Uri.encodeComponent(widget.scriptId)}/stream',
        queryParameters: {'token': mediaToken},
      );

      _videoController = VideoPlayerController.networkUrl(streamUri);

      await _videoController!.initialize();
      if (!mounted) return;

      final durationSeconds =
          _videoController!.value.duration.inMilliseconds / 1000;
      if (_resumePositionSeconds > 0 &&
          _resumePositionSeconds < durationSeconds - 1) {
        await _videoController!.seekTo(
          Duration(milliseconds: (_resumePositionSeconds * 1000).round()),
        );
      }

      _lastObservedPositionSeconds = _resumePositionSeconds;
      _videoController!.addListener(_handleVideoProgress);
      _progressSyncTimer?.cancel();
      _progressSyncTimer = Timer.periodic(
        const Duration(seconds: 15),
        (_) => _saveVideoProgress(),
      );

      _chewieController = ChewieController(
        videoPlayerController: _videoController!,
        autoPlay: true,
        looping: false,
        aspectRatio: _videoController!.value.aspectRatio,
        allowFullScreen: true,
        allowMuting: true,
        showControls: true,
        materialProgressColors: ChewieProgressColors(
          playedColor: AppColors.primary,
          handleColor: AppColors.primary,
          backgroundColor: Colors.grey,
          bufferedColor: Colors.grey[600]!,
        ),
        placeholder: Container(
          color: Colors.black,
          child: const Center(
            child: CircularProgressIndicator(color: Colors.white),
          ),
        ),
        autoInitialize: false,
      );

      if (mounted) setState(() => _isLoadingPlayer = false);
    } catch (e) {
      debugPrint('❌ [VideoPlayer] Erreur : $e');
      if (mounted) {
        setState(() {
          _isLoadingPlayer = false;
          _playerError = e.toString();
        });
      }
    }
  }

  Future<void> _reloadPlayer() async {
    _progressSyncTimer?.cancel();
    final oldController = _videoController;
    if (oldController != null) {
      oldController.removeListener(_handleVideoProgress);
      await _saveVideoProgress();
    }
    _chewieController?.dispose();
    _videoController?.dispose();
    _chewieController = null;
    _videoController = null;
    _resumePositionSeconds = 0;
    _lastObservedPositionSeconds = 0;
    _progressCompleted = false;
    _wasPlaying = false;

    if (mounted) setState(() => _isLoadingPlayer = true);

    await _initializePlayer();
  }

  /// Accumule uniquement le temps réellement regardé. Les sauts de position
  /// liés à un seek ne sont pas comptabilisés comme du temps visionné.
  void _handleVideoProgress() {
    final controller = _videoController;
    if (controller == null || !controller.value.isInitialized) return;

    final value = controller.value;
    final positionSeconds = value.position.inMilliseconds / 1000;
    final delta = positionSeconds - _lastObservedPositionSeconds;

    if (value.isPlaying && delta > 0 && delta <= 1.5) {
      _watchedSeconds += delta;
    }

    _lastObservedPositionSeconds = positionSeconds;

    if (value.isCompleted && !_progressCompleted) {
      _progressCompleted = true;
      unawaited(_saveVideoProgress(completed: true));
    } else if (_wasPlaying && !value.isPlaying) {
      unawaited(_saveVideoProgress());
    }

    _wasPlaying = value.isPlaying;
  }

  Future<void> _saveVideoProgress({bool? completed}) async {
    final controller = _videoController;
    if (controller == null || !controller.value.isInitialized) return;
    if (_progressSyncInFlight) return;

    final positionSeconds =
        controller.value.position.inMilliseconds / 1000;
    final durationSeconds =
        controller.value.duration.inMilliseconds / 1000;
    final isCompleted = completed ??
        controller.value.isCompleted ||
        (durationSeconds > 0 && positionSeconds >= durationSeconds - 1);

    _progressSyncInFlight = true;
    try {
      await _videoRepository.updateProgress(
        scriptId: widget.scriptId,
        lastPosition: positionSeconds,
        watchedSeconds: _watchedSeconds,
        completed: isCompleted,
      );
    } catch (e) {
      debugPrint('[VideoPlayer] Enregistrement progression impossible : $e');
    } finally {
      _progressSyncInFlight = false;
    }
  }

  // ============================================================
  // ACTIONS COMMENTAIRES
  // ============================================================

  Future<void> _handleSubmitComment(String text) async {
    final result = await _provider.submitComment(
      text,
      parentId: _replyToCommentId,
    );

    if (result == null) {
      _showSnackBar('Erreur lors de l\'envoi', isError: true);
      return;
    }

    // Reset
    _commentController.clear();
    _replyToCommentId = null;

    _showSnackBar(result.message);
  }

  Future<void> _handleDeleteComment(CommentModel comment) async {
    final confirmed = await _confirmDelete();
    if (!confirmed) return;

    final ok = await _provider.deleteComment(comment);
    _showSnackBar(
      ok ? 'Commentaire supprimé' : 'Impossible de supprimer',
      isError: !ok,
    );
  }

  /// Déclenché quand l'utilisateur clique "Répondre" sous un commentaire.
  void _handleReply(CommentModel parent) {
    // Pré-remplir le champ avec "@Auteur "
    final firstName = parent.author.split(' ').first;
    _commentController.text = '@$firstName ';
    _commentController.selection = TextSelection.fromPosition(
      TextPosition(offset: _commentController.text.length),
    );

    // Mémoriser l'ID du parent
    _replyToCommentId = parent.id;

    // Feedback utilisateur
    _showSnackBar('Réponse à ${parent.author}', isInfo: true);
  }

  Future<bool> _confirmDelete() async {
    final result = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.darkSurface,
        title: const Text(
          'Supprimer le commentaire ?',
          style: TextStyle(color: Colors.white),
        ),
        content: const Text(
          'Cette action est irréversible.',
          style: TextStyle(color: Colors.white70),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Annuler'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            style: TextButton.styleFrom(foregroundColor: AppColors.error),
            child: const Text('Supprimer'),
          ),
        ],
      ),
    );
    return result ?? false;
  }

  // ============================================================
  // SNACKBAR
  // ============================================================

  void _showSnackBar(
    String message, {
    bool isError = false,
    bool isInfo = false,
  }) {
    final bg = isError
        ? AppColors.error
        : isInfo
            ? AppColors.info
            : AppColors.success;

    final icon = isError
        ? Icons.error_outline
        : isInfo
            ? Icons.info_outline
            : Icons.check_circle_outline;

    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Row(
            children: [
              Icon(icon, color: Colors.white, size: 20),
              const SizedBox(width: 12),
              Expanded(
                child: Text(message, style: const TextStyle(fontSize: 14)),
              ),
            ],
          ),
          backgroundColor: bg,
          behavior: SnackBarBehavior.floating,
          margin: const EdgeInsets.all(16),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          duration: const Duration(seconds: 4),
        ),
      );
  }

  // ============================================================
  // BUILD
  // ============================================================

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<VideoPlayerProvider>.value(
      value: _provider,
      child: Scaffold(
        backgroundColor: AppColors.darkBackground,
        appBar: _buildAppBar(),
        body: LayoutBuilder(
          builder: (context, constraints) {
            final isWide = constraints.maxWidth >= 1100;
            final isMedium = constraints.maxWidth >= 768 && !isWide;

            if (isWide) return _buildWideLayout();
            if (isMedium) return _buildMediumLayout();
            return _buildMobileLayout();
          },
        ),
      ),
    );
  }

  PreferredSizeWidget _buildAppBar() {
    return AppBar(
      backgroundColor: AppColors.darkBackground,
      foregroundColor: Colors.white,
      elevation: 0,
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            widget.title ?? 'Vidéo',
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
          if (widget.subjectName != null)
            Text(
              widget.subjectName!,
              style: const TextStyle(
                fontSize: 12,
                color: AppColors.textSecondaryDark,
              ),
            ),
        ],
      ),
      actions: [
        if (MediaQuery.of(context).size.width >= 1100)
          IconButton(
            icon: Icon(_isSidebarVisible ? Icons.menu_open : Icons.menu),
            tooltip: _isSidebarVisible
                ? 'Masquer les suggestions'
                : 'Afficher les suggestions',
            onPressed: () =>
                setState(() => _isSidebarVisible = !_isSidebarVisible),
          ),
      ],
    );
  }

  // ============================================================
  // LAYOUTS
  // ============================================================

  Widget _buildWideLayout() {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          flex: _isSidebarVisible ? 3 : 1,
          child: _buildMainColumn(),
        ),
        if (_isSidebarVisible)
          Container(
            width: 400,
            decoration: BoxDecoration(
              border: Border(
                left: BorderSide(color: AppColors.darkBorder, width: 1),
              ),
            ),
            child: const VideoSuggestionsSidebar(),
          ),
      ],
    );
  }

  Widget _buildMediumLayout() {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(flex: 2, child: _buildMainColumn()),
        Container(
          width: 300,
          decoration: BoxDecoration(
            border: Border(
              left: BorderSide(color: AppColors.darkBorder, width: 1),
            ),
          ),
          child: const VideoSuggestionsSidebar(),
        ),
      ],
    );
  }

  Widget _buildMobileLayout() {
    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildPlayer(),
          _buildVideoInfo(),
          const VideoSuggestionsSectionMobile(),
          _buildComments(),
        ],
      ),
    );
  }

  Widget _buildMainColumn() {
    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildPlayer(),
          _buildVideoInfo(),
          _buildComments(),
        ],
      ),
    );
  }

  // ============================================================
  // SECTIONS
  // ============================================================

  Widget _buildPlayer() {
    return VideoPlayerSection(
      videoController: _videoController,
      chewieController: _chewieController,
      isLoading: _isLoadingPlayer,
      error: _playerError,
      onRetry: _reloadPlayer,
    );
  }

  Widget _buildVideoInfo() {
    return VideoInfoSection(
      title: widget.title,
      level: widget.level,
      duration: widget.duration,
      description: widget.description ?? _loadedDescription,
      learningObjectives: _learningObjectives,
      prerequisites: _prerequisites,
    );
  }

  /// ⚠️ `VideoCommentsSection` gère lui-même le `Consumer` interne.
  /// On lui passe uniquement les callbacks et le controller.
  Widget _buildComments() {
    return VideoCommentsSection(
      controller: _commentController,
      onSubmit: _handleSubmitComment,
      onDelete: _handleDeleteComment,
      onReply: _handleReply,
    );
  }
}