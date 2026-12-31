// frontend/lib/features/videos/presentation/screens/video_player_screen.dart

import 'package:chewie/chewie.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:video_player/video_player.dart';

import '../../../auth/providers/auth_provider.dart';
import '../../../../../core/constants/app_colors.dart';
import '../../../../../core/config/environment.dart';
import '../../../../../core/network/api_client.dart';
import '../../data/models/comment_model.dart';
import '../../data/repositories/video_player_repository.dart';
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
    final apiClient = context.read<ApiClient>();
    _provider = VideoPlayerProvider(
      repository: VideoPlayerRepository(apiClient: apiClient),
      scriptId: widget.scriptId,
    );
    _provider.onSceneRegenerated = _reloadPlayer;
    _provider.loadAll();
  }

  @override
  void dispose() {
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
      final token = context.read<AuthProvider>().token;
      if (token == null || token.isEmpty) {
        throw Exception('Token manquant. Veuillez vous reconnecter.');
      }

      // Utiliser la même URL de base que les autres appels API.
      // La query string transmet le token car le lecteur Web ne garantit
      // pas l'envoi des en-têtes Authorization personnalisés.
      final streamUri = Uri.parse(
        '${EnvironmentConfig.baseUrl}/api/v1/videos/${Uri.encodeComponent(widget.scriptId)}/stream',
      ).replace(queryParameters: {'token': token});

      _videoController = VideoPlayerController.networkUrl(
        streamUri,
        httpHeaders: {'Authorization': 'Bearer $token'},
      );

      await _videoController!.initialize();
      if (!mounted) return;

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
    _chewieController?.dispose();
    _videoController?.dispose();
    _chewieController = null;
    _videoController = null;

    if (mounted) setState(() => _isLoadingPlayer = true);

    await _initializePlayer();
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
      description: widget.description,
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