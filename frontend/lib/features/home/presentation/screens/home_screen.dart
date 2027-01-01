// frontend/lib/features/home/presentation/screens/home_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:provider/provider.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/routing/app_router.dart';
import '../../../../core/routing/app_routes.dart';
import '../../../../core/widgets/theme_toggle_button.dart';
import '../../../auth/providers/auth_provider.dart';
import '../../../videos/presentation/screens/home_videos_screen.dart';
import '../../widgets/home_cta.dart';
import '../../widgets/home_drawer.dart';
import '../../widgets/home_features.dart';
import '../../widgets/home_footer.dart';
import '../../widgets/home_hero.dart';
import '../../widgets/home_menu_items.dart';
import '../../widgets/home_news.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _scaffoldKey = GlobalKey<ScaffoldState>();
  final _scrollController = ScrollController();

  // Sections clés (pour le scroll vers ancre)
  final _sections = <String, GlobalKey>{
    'hero': GlobalKey(),
    'features': GlobalKey(),
    'news': GlobalKey(),
    'cta': GlobalKey(),
  };

  // État de l'AppBar (transparente en haut, opaque au scroll)
  bool _isScrolled = false;

  @override
  void initState() {
    super.initState();
    _scrollController.addListener(_onScroll);
  }

  @override
  void dispose() {
    _scrollController
      ..removeListener(_onScroll)
      ..dispose();
    super.dispose();
  }

  void _onScroll() {
    final scrolled = _scrollController.offset > 20;
    if (scrolled != _isScrolled) {
      setState(() => _isScrolled = scrolled);
    }
  }

  void _scrollToSection(String section) {
    final key = _sections[section];
    if (key?.currentContext == null) return;

    Scrollable.ensureVisible(
      key!.currentContext!,
      duration: const Duration(milliseconds: 600),
      curve: Curves.easeInOutCubic,
    );
  }

  @override
  Widget build(BuildContext context) {
    // ✅ Utilisateur connecté → app vidéo
    final auth = context.watch<AuthProvider>();
    if (auth.isAuthenticated) {
      return const HomeVideosScreen();
    }

    // ✅ Landing page publique
    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        final isMobile = width < 700;
        final isDesktop = width >= 1100;

        return Scaffold(
          key: _scaffoldKey,
          backgroundColor: Theme.of(context).scaffoldBackgroundColor,
          extendBodyBehindAppBar: false,
          drawer: isMobile ? const HomeDrawer() : null,
          appBar: _buildAppBar(isMobile, isDesktop),
          body: Stack(
            children: [
              SingleChildScrollView(
                controller: _scrollController,
                child: Column(
                  children: [
                    // --- HERO ---
                    Container(
                      key: _sections['hero'],
                      child: const HomeHero(),
                    ),

                    // --- FEATURES ---
                    Container(
                      key: _sections['features'],
                      child: const HomeFeatures(),
                    ),

                    // --- NEWS ---
                    Container(
                      key: _sections['news'],
                      child: const HomeNews(),
                    ),

                    // --- CTA ---
                    Container(
                      key: _sections['cta'],
                      child: const HomeCTA(),
                    ),

                    // --- FOOTER ---
                    const HomeFooter(),
                  ],
                ),
              ),

              // CTA flottant mobile
              if (isMobile) _buildMobileFab(),
            ],
          ),
        );
      },
    );
  }

  // ============================================================
  // APP BAR
  // ============================================================

  PreferredSizeWidget _buildAppBar(bool isMobile, bool isDesktop) {
    final theme = Theme.of(context);
    final bgColor = theme.colorScheme.surface.withValues(alpha: _isScrolled ? 1 : 0.96);

    return AppBar(
      backgroundColor: bgColor,
      foregroundColor: theme.colorScheme.onSurface,
      elevation: 0,
      scrolledUnderElevation: _isScrolled ? 1 : 0,
      surfaceTintColor: Colors.transparent,
      shadowColor: Colors.black.withValues(alpha: 0.06),
      automaticallyImplyLeading: false,
      leading: isMobile
          ? IconButton(
              icon: const Icon(Icons.menu, color: AppColors.primary),
              onPressed: () => _scaffoldKey.currentState?.openDrawer(),
            )
          : null,
      title: _buildLogo(isMobile),
      centerTitle: false,
      actions: isMobile
          ? [
              const ThemeToggleButton(),
              IconButton(
                tooltip: 'Se connecter',
                onPressed: () => AppRouter.pushNamed(context, AppRoutes.login),
                icon: const Icon(Icons.login_outlined),
              ),
              const SizedBox(width: 4),
            ]
          : _buildActions(context, isDesktop),
    );
  }

  // ============================================================
  // LOGO
  // ============================================================

  Widget _buildLogo(bool isMobile) {
    final size = isMobile ? 28.0 : 34.0;
    final textSize = isMobile ? 15.0 : 18.0;

    return Padding(
      padding: EdgeInsets.only(left: isMobile ? 4 : 16),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          SvgPicture.asset(
            'assets/images/logo.svg',
            width: size,
            height: size,
            colorFilter: const ColorFilter.mode(
              AppColors.primary,
              BlendMode.srcIn,
            ),
          ),
          const SizedBox(width: 8),
          Text(
            'E-learningAI',
            style: TextStyle(
              fontSize: textSize,
              fontWeight: FontWeight.w700,
              color: AppColors.primary,
              letterSpacing: -0.3,
            ),
          ),
        ],
      ),
    );
  }

  // ============================================================
  // ACTIONS
  // ============================================================

  List<Widget> _buildActions(BuildContext context, bool isDesktop) {
    return [
      // Menu items (masqués si trop étroit)
      if (isDesktop)
        ...HomeMenuItems.items.map((item) {
          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: 2),
            child: TextButton(
              onPressed: () => _scrollToSection(item['section'] as String),
              style: TextButton.styleFrom(
                foregroundColor: AppColors.textSecondary,
                padding: const EdgeInsets.symmetric(horizontal: 12),
                textStyle: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w500,
                ),
              ),
              child: Text(item['label']!),
            ),
          );
        }),
      const SizedBox(width: 8),
      const ThemeToggleButton(),

      // Bouton "Se connecter"
      TextButton(
        onPressed: () => AppRouter.pushNamed(context, AppRoutes.login),
        style: TextButton.styleFrom(
          foregroundColor: AppColors.primary,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.w600,
          ),
        ),
        child: const Text('Se connecter'),
      ),
      const SizedBox(width: 4),

      // Bouton "S'inscrire"
      Padding(
        padding: const EdgeInsets.only(right: 16),
        child: ElevatedButton(
          onPressed: () => AppRouter.pushNamed(context, AppRoutes.register),
          style: ElevatedButton.styleFrom(
            backgroundColor: AppColors.primary,
            foregroundColor: Colors.white,
            elevation: 0,
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(10),
            ),
            textStyle: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          child: const Text('S\'inscrire'),
        ),
      ),
    ];
  }

  // ============================================================
  // CTA FLOTTANT MOBILE
  // ============================================================

  Widget _buildMobileFab() {
    return Positioned(
      left: 0,
      right: 0,
      bottom: 16,
      child: Center(
        child: Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            boxShadow: [
              BoxShadow(
                color: AppColors.primary.withValues(alpha: 0.3),
                blurRadius: 20,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: ElevatedButton.icon(
            onPressed: () =>
                AppRouter.pushNamed(context, AppRoutes.register),
            icon: const Icon(Icons.arrow_forward_rounded, size: 18),
            label: const Text(
              'Commencer gratuitement',
              style: TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.w600,
              ),
            ),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.primary,
              foregroundColor: Colors.white,
              elevation: 0,
              padding: const EdgeInsets.symmetric(
                horizontal: 28,
                vertical: 16,
              ),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
              ),
            ),
          ),
        ),
      ),
    );
  }
}