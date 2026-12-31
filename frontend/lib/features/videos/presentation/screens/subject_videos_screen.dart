// frontend/lib/features/videos/presentation/screens/subject_videos_screen.dart

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/routing/app_routes.dart';
import '../providers/video_provider.dart';
import '../widgets/video_card.dart';

class SubjectVideosScreen extends StatefulWidget {
  const SubjectVideosScreen({
    super.key,
    required this.subjectId,
    required this.subjectName,
    required this.subjectIcon,
    required this.subjectColor,
  });

  final int subjectId;
  final String subjectName;
  final String subjectIcon;
  final Color subjectColor;

  @override
  State<SubjectVideosScreen> createState() => _SubjectVideosScreenState();
}

class _SubjectVideosScreenState extends State<SubjectVideosScreen> {
  final _scrollController = ScrollController();
  final _searchController = TextEditingController();

  String _selectedLevel = '4ème';
  String _sortBy = 'recent';
  String _searchQuery = '';

  final List<String> _levels = [
    '6ème', '5ème', '4ème', '3ème',
    'Seconde', 'Première', 'Terminale',
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _loadVideos();
    });
  }

  @override
  void dispose() {
    _scrollController.dispose();
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadVideos() async {
    final provider = context.read<VideoProvider>();
    await provider.loadVideosBySubject(
      subjectId: widget.subjectId,
      level: _selectedLevel,
    );
  }

  // ============================================================
  // BUILD
  // ============================================================

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final bgColor = isDark ? const Color(0xFF0A0A0A) : Colors.white;

    return Scaffold(
      backgroundColor: bgColor,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final isMobile = width < 700;
            final isTablet = width >= 700 && width < 1100;
            final isDesktop = width >= 1100;

            return Column(
              children: [
                // ============================================================
                // HEADER
                // ============================================================
                _buildHeader(isMobile, isTablet, isDesktop),

                // ============================================================
                // FILTRES (recherche + tri)
                // ============================================================
                if (!isMobile) _buildFilters(isTablet, isDesktop),

                // ============================================================
                // CONTENU (GRILLE)
                // ============================================================
                Expanded(
                  child: Consumer<VideoProvider>(
                    builder: (context, provider, _) {
                      if (provider.isLoading) {
                        return _buildLoadingState();
                      }

                      if (provider.error != null) {
                        return _buildErrorState(provider.error!);
                      }

                      final videos = _filteredVideos(provider.videos);

                      if (videos.isEmpty) {
                        return _buildEmptyState(isMobile);
                      }

                      return _buildVideosGrid(
                        videos: videos,
                        isMobile: isMobile,
                        isTablet: isTablet,
                        isDesktop: isDesktop,
                      );
                    },
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }

  // ============================================================
  // HEADER
  // ============================================================

  Widget _buildHeader(bool isMobile, bool isTablet, bool isDesktop) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final textPrimary = isDark ? Colors.white : const Color(0xFF0F0F0F);
    final textSecondary =
        isDark ? const Color(0xFFAAAAAA) : const Color(0xFF606060);

    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: isDesktop ? 32 : (isTablet ? 24 : 16),
        vertical: 16,
      ),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF0A0A0A) : Colors.white,
        border: Border(
          bottom: BorderSide(
            color: isDark ? const Color(0xFF272727) : const Color(0xFFE5E5E5),
          ),
        ),
      ),
      child: Row(
        children: [
          // Bouton retour (mobile)
          if (isMobile)
            IconButton(
              icon: Icon(Icons.arrow_back_rounded, color: textPrimary),
              onPressed: () => Navigator.pop(context),
            ),

          // Icône matière
          Container(
            width: isDesktop ? 56 : (isTablet ? 48 : 44),
            height: isDesktop ? 56 : (isTablet ? 48 : 44),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  widget.subjectColor,
                  widget.subjectColor.withValues(alpha: 0.7),
                ],
              ),
              borderRadius: BorderRadius.circular(12),
            ),
            child: Center(
              child: Text(
                widget.subjectIcon,
                style: TextStyle(fontSize: isDesktop ? 28 : 22),
              ),
            ),
          ),
          const SizedBox(width: 16),

          // Titre + stats
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  widget.subjectName,
                  style: TextStyle(
                    fontSize: isDesktop ? 24 : (isTablet ? 20 : 18),
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.5,
                    color: textPrimary,
                  ),
                ),
                const SizedBox(height: 4),
                Consumer<VideoProvider>(
                  builder: (context, provider, _) => Text(
                    '${provider.videos.length} vidéo${provider.videos.length > 1 ? 's' : ''} • $_selectedLevel',
                    style: TextStyle(fontSize: 13, color: textSecondary),
                  ),
                ),
              ],
            ),
          ),

          // Recherche (tablette/desktop)
          if (!isMobile) ...[
            _buildSearchBar(isTablet),
            const SizedBox(width: 12),
            _buildLevelSelector(),
            const SizedBox(width: 12),
            _buildCreateButton(isDesktop),
          ],

          // Menu mobile
          if (isMobile)
            IconButton(
              icon: Icon(Icons.more_vert, color: textPrimary),
              onPressed: _showMobileMenu,
            ),
        ],
      ),
    );
  }

  // ============================================================
  // RECHERCHE
  // ============================================================

  Widget _buildSearchBar(bool isTablet) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Container(
      width: isTablet ? 200 : 280,
      height: 40,
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF2F2F2),
        borderRadius: BorderRadius.circular(20),
      ),
      child: TextField(
        controller: _searchController,
        onChanged: (value) => setState(() => _searchQuery = value),
        style: TextStyle(
          fontSize: 14,
          color: isDark ? Colors.white : const Color(0xFF0F0F0F),
        ),
        decoration: InputDecoration(
          hintText: 'Rechercher...',
          hintStyle: TextStyle(
            fontSize: 14,
            color: isDark ? const Color(0xFF888888) : const Color(0xFF909090),
          ),
          prefixIcon: Icon(
            Icons.search,
            size: 20,
            color: isDark ? const Color(0xFF888888) : const Color(0xFF909090),
          ),
          suffixIcon: _searchQuery.isNotEmpty
              ? IconButton(
                  icon: const Icon(Icons.clear, size: 18),
                  onPressed: () {
                    _searchController.clear();
                    setState(() => _searchQuery = '');
                  },
                )
              : null,
          border: InputBorder.none,
          contentPadding: const EdgeInsets.symmetric(vertical: 10),
        ),
      ),
    );
  }

  // ============================================================
  // SÉLECTEUR DE NIVEAU
  // ============================================================

  Widget _buildLevelSelector() {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Container(
      height: 40,
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF2F2F2),
        borderRadius: BorderRadius.circular(20),
      ),
      child: DropdownButtonHideUnderline(
        child: DropdownButton<String>(
          value: _selectedLevel,
          isDense: true,
          icon: Icon(
            Icons.keyboard_arrow_down_rounded,
            size: 18,
            color: isDark ? Colors.white70 : Colors.black54,
          ),
          dropdownColor: isDark ? const Color(0xFF1F1F1F) : Colors.white,
          style: TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.w500,
            color: isDark ? Colors.white : const Color(0xFF0F0F0F),
          ),
          items: _levels.map((level) {
            return DropdownMenuItem<String>(
              value: level,
              child: Text(level),
            );
          }).toList(),
          onChanged: (value) {
            if (value != null) {
              setState(() => _selectedLevel = value);
              _loadVideos();
            }
          },
        ),
      ),
    );
  }

  // ============================================================
  // BOUTON CRÉER
  // ============================================================

  Widget _buildCreateButton(bool isDesktop) {
    return ElevatedButton.icon(
      onPressed: () => Navigator.pushNamed(
        context,
        AppRoutes.createVideo,
        arguments: {
          'subjectId': widget.subjectId,
          'subjectName': widget.subjectName,
          'subjectColor': widget.subjectColor,
        },
      ),
      icon: const Icon(Icons.add_rounded, size: 18),
      label: Text(isDesktop ? 'Créer une vidéo' : 'Créer'),
      style: ElevatedButton.styleFrom(
        backgroundColor: widget.subjectColor,
        foregroundColor: Colors.white,
        elevation: 0,
        padding: EdgeInsets.symmetric(
          horizontal: isDesktop ? 20 : 16,
          vertical: 12,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
        ),
        textStyle: const TextStyle(
          fontSize: 14,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }

  // ============================================================
  // FILTRES (tri)
  // ============================================================

  Widget _buildFilters(bool isTablet, bool isDesktop) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: isDesktop ? 32 : 24,
        vertical: 12,
      ),
      child: Row(
        children: [
          _buildSortChip('recent', 'Récentes', isDark),
          const SizedBox(width: 8),
          _buildSortChip('popular', 'Populaires', isDark),
          const SizedBox(width: 8),
          _buildSortChip('rating', 'Mieux notées', isDark),
        ],
      ),
    );
  }

  Widget _buildSortChip(String value, String label, bool isDark) {
    final isSelected = _sortBy == value;

    return InkWell(
      onTap: () => setState(() => _sortBy = value),
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          color: isSelected
              ? (isDark ? Colors.white : const Color(0xFF0F0F0F))
              : (isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF2F2F2)),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w600,
            color: isSelected
                ? (isDark ? const Color(0xFF0F0F0F) : Colors.white)
                : (isDark ? Colors.white70 : const Color(0xFF0F0F0F)),
          ),
        ),
      ),
    );
  }

  // ============================================================
  // GRILLE RESPONSIVE DES VIDÉOS
  // ============================================================

  Widget _buildVideosGrid({
    required List videos,
    required bool isMobile,
    required bool isTablet,
    required bool isDesktop,
  }) {
    // Calcul du nombre de colonnes
    int crossAxisCount;
    if (isDesktop) {
      crossAxisCount = 3;
    } else if (isTablet) {
      crossAxisCount = 2;
    } else {
      crossAxisCount = 1;
    }

    // Padding horizontal adaptatif
    final horizontalPadding = isDesktop ? 32.0 : (isTablet ? 24.0 : 16.0);

    // Ratio d'aspect : plus la carte est petite, plus il faut de hauteur
    // Mobile : carte pleine largeur (ratio 1.4)
    // Tablette : 2 colonnes (ratio 1.3)
    // Desktop : 3 colonnes (ratio 1.3)
    final aspectRatio = isMobile ? 1.5 : 1.3;

    return GridView.builder(
      controller: _scrollController,
      padding: EdgeInsets.symmetric(
        horizontal: horizontalPadding,
        vertical: 16,
      ),
      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: crossAxisCount,
        crossAxisSpacing: 16,
        mainAxisSpacing: 20,
        childAspectRatio: aspectRatio,
      ),
      itemCount: videos.length,
      itemBuilder: (context, index) {
        final video = videos[index];
        return VideoCard(
          video: video,
          subjectColor: widget.subjectColor,
          onTap: () => _openVideo(video),
        );
      },
    );
  }

  // ============================================================
  // ÉTATS
  // ============================================================

  Widget _buildLoadingState() {
    return const Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          CircularProgressIndicator(),
          SizedBox(height: 16),
          Text(
            'Chargement des vidéos...',
            style: TextStyle(color: Colors.grey),
          ),
        ],
      ),
    );
  }

  Widget _buildErrorState(String error) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline,
                color: AppColors.error, size: 64),
            const SizedBox(height: 16),
            const Text(
              'Impossible de charger les vidéos',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 8),
            Text(
              error,
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.grey),
            ),
            const SizedBox(height: 24),
            ElevatedButton.icon(
              onPressed: _loadVideos,
              icon: const Icon(Icons.refresh),
              label: const Text('Réessayer'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildEmptyState(bool isMobile) {
    return Center(
      child: Padding(
        padding: EdgeInsets.all(isMobile ? 24 : 48),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              Icons.video_library_outlined,
              size: isMobile ? 64 : 96,
              color: widget.subjectColor.withValues(alpha: 0.4),
            ),
            const SizedBox(height: 24),
            Text(
              'Aucune vidéo pour $_selectedLevel',
              style: TextStyle(
                fontSize: isMobile ? 18 : 20,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Sois le premier à créer une vidéo sur ${widget.subjectName} !',
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.grey),
            ),
            const SizedBox(height: 32),
            ElevatedButton.icon(
              onPressed: () => Navigator.pushNamed(
                context,
                AppRoutes.createVideo,
                arguments: {
                  'subjectId': widget.subjectId,
                  'subjectName': widget.subjectName,
                  'subjectColor': widget.subjectColor,
                },
              ),
              icon: const Icon(Icons.add),
              label: const Text('Créer une vidéo'),
              style: ElevatedButton.styleFrom(
                backgroundColor: widget.subjectColor,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(
                  horizontal: 24,
                  vertical: 14,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ============================================================
  // MENU MOBILE
  // ============================================================

  void _showMobileMenu() {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (context) => Container(
        decoration: BoxDecoration(
          color: isDark ? const Color(0xFF1A1A1A) : Colors.white,
          borderRadius: const BorderRadius.vertical(
            top: Radius.circular(20),
          ),
        ),
        child: SafeArea(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Handle
              Container(
                margin: const EdgeInsets.symmetric(vertical: 12),
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: Colors.grey.withValues(alpha: 0.4),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),

              // Recherche
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                child: Container(
                  decoration: BoxDecoration(
                    color: isDark
                        ? const Color(0xFF2A2A2A)
                        : const Color(0xFFF2F2F2),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: TextField(
                    controller: _searchController,
                    onChanged: (value) => setState(() => _searchQuery = value),
                    style: TextStyle(
                      fontSize: 14,
                      color: isDark ? Colors.white : const Color(0xFF0F0F0F),
                    ),
                    decoration: InputDecoration(
                      hintText: 'Rechercher...',
                      hintStyle: TextStyle(
                        fontSize: 14,
                        color: isDark
                            ? const Color(0xFF888888)
                            : const Color(0xFF909090),
                      ),
                      prefixIcon: const Icon(Icons.search, size: 20),
                      border: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 14,
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 8),

              // Niveau
              ListTile(
                leading: const Icon(Icons.school_outlined),
                title: const Text('Niveau'),
                trailing: Text(
                  _selectedLevel,
                  style: TextStyle(
                    color: widget.subjectColor,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                onTap: () {
                  // Fermer d'abord le menu mobile, puis ouvrir le sélecteur.
                  // Enchaîner deux routes modales dans le même callback peut
                  // faire disparaître le second bottom sheet immédiatement.
                  Navigator.pop(context);
                  WidgetsBinding.instance.addPostFrameCallback((_) {
                    if (mounted) _showLevelPicker();
                  });
                },
              ),

              // Créer
              ListTile(
                leading: Icon(
                  Icons.add_circle_outline,
                  color: widget.subjectColor,
                ),
                title: const Text('Créer une vidéo'),
                onTap: () {
                  Navigator.pop(context);
                  Navigator.pushNamed(
                    context,
                    AppRoutes.createVideo,
                    arguments: {
                      'subjectId': widget.subjectId,
                      'subjectName': widget.subjectName,
                      'subjectColor': widget.subjectColor,
                    },
                  );
                },
              ),

              const SizedBox(height: 8),
            ],
          ),
        ),
      ),
    );
  }

  void _showLevelPicker() {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (context) => Container(
        decoration: BoxDecoration(
          color: isDark ? const Color(0xFF1A1A1A) : Colors.white,
          borderRadius: const BorderRadius.vertical(
            top: Radius.circular(20),
          ),
        ),
        child: SafeArea(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const SizedBox(height: 16),
              const Text(
                'Choisir un niveau',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 16),
              ..._levels.map((level) {
                final isSelected = level == _selectedLevel;
                return ListTile(
                  title: Text(level),
                  trailing: isSelected
                      ? Icon(Icons.check, color: widget.subjectColor)
                      : null,
                  onTap: () {
                    Navigator.pop(context);
                    setState(() => _selectedLevel = level);
                    _loadVideos();
                  },
                );
              }),
              const SizedBox(height: 16),
            ],
          ),
        ),
      ),
    );
  }

  // ============================================================
  // UTILITAIRES
  // ============================================================

  List _filteredVideos(List videos) {
    var result = videos.where((v) {
      if (_searchQuery.isEmpty) return true;
      return v.title.toLowerCase().contains(_searchQuery.toLowerCase());
    }).toList();

    switch (_sortBy) {
      case 'popular':
        result.sort((a, b) =>
            (b.viewsCount ?? 0).compareTo(a.viewsCount ?? 0));
        break;
      case 'rating':
        result.sort((a, b) =>
            (b.ratingAverage ?? 0).compareTo(a.ratingAverage ?? 0));
        break;
      default: // recent
        result.sort((a, b) {
          if (a.createdAt == null || b.createdAt == null) return 0;
          return b.createdAt!.compareTo(a.createdAt!);
        });
    }

    return result;
  }

  void _openVideo(dynamic video) {
    final scriptId = video.id?.toString().trim() ?? '';
    if (scriptId.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Cette vidéo ne possède pas d’identifiant valide.'),
        ),
      );
      return;
    }

    Navigator.of(context, rootNavigator: true).pushNamed(
      AppRoutes.videoPlayer,
      arguments: {
        'scriptId': scriptId,
        'title': video.title,
        'subjectName': widget.subjectName,
        'description': video.description,
        'level': video.level,
        'duration': video.estimatedDurationSeconds,
      },
    );
  }
}