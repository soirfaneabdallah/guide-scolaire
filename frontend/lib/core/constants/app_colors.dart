// lib/core/theme/app_colors.dart
import 'package:flutter/material.dart';

/// Design system pro — palette light + dark cohérente.
///
/// Référence visuelle : Linear, Vercel, Notion.
/// Le dark mode est aligné sur la page VideoPlayer (#0A0A0A).
class AppColors {
  AppColors._();

  // ============================================================
  //  MARQUE (Primary)
  // ============================================================
  /// Indigo profond — couleur de marque principale.
  static const Color primary = Color(0xFF4F46E5);
  static const Color primaryHover = Color(0xFF4338CA);
  static const Color primaryLight = Color(0xFF818CF8);
  static const Color primarySoft = Color(0xFFEEF2FF);

  /// Accent secondaire (violet) — pour les dégradés.
  static const Color secondary = Color(0xFF7C3AED);
  static const Color secondarySoft = Color(0xFFF3E8FF);

  // ============================================================
  //  LIGHT MODE — Surfaces & Backgrounds
  // ============================================================
  static const Color lightBackground = Color(0xFFFFFFFF);
  static const Color lightSurface = Color(0xFFF9FAFB);
  static const Color lightSurfaceAlt = Color(0xFFF3F4F6);
  static const Color lightBorder = Color(0xFFE5E7EB);
  static const Color lightBorderStrong = Color(0xFFD1D5DB);

  // ============================================================
  //  DARK MODE — Surfaces & Backgrounds (aligné VideoPlayer)
  // ============================================================
  /// Fond principal dark (noir profond).
  static const Color darkBackground = Color(0xFF0A0A0A);

  /// Surface légèrement plus claire (cartes, panneaux).
  static const Color darkSurface = Color(0xFF141414);

  /// Surface alternative (inputs, hover).
  static const Color darkSurfaceAlt = Color(0xFF1A1A1A);

  /// Bordure discrète en dark.
  static const Color darkBorder = Color(0xFF262626);

  /// Bordure plus marquée.
  static const Color darkBorderStrong = Color(0xFF404040);

  // ============================================================
  //  TEXTE — Light mode
  // ============================================================
  static const Color textPrimaryLight = Color(0xFF111827);
  static const Color textSecondaryLight = Color(0xFF6B7280);
  static const Color textTertiaryLight = Color(0xFF9CA3AF);
  static const Color textDisabledLight = Color(0xFFD1D5DB);

  // ============================================================
  //  TEXTE — Dark mode (aligné VideoPlayer)
  // ============================================================
  static const Color textPrimaryDark = Color(0xFFF9FAFB);
  static const Color textSecondaryDark = Color(0xFFA1A1AA);
  static const Color textTertiaryDark = Color(0xFF71717A);
  static const Color textDisabledDark = Color(0xFF52525B);

  // ============================================================
  //  COULEURS SÉMANTIQUES (identiques light/dark)
  // ============================================================
  static const Color error = Color(0xFFDC2626);
  static const Color errorSoft = Color(0xFFFEE2E2);
  static const Color success = Color(0xFF16A34A);
  static const Color successSoft = Color(0xFFDCFCE7);
  static const Color warning = Color(0xFFF59E0B);
  static const Color warningSoft = Color(0xFFFEF3C7);
  static const Color info = Color(0xFF3B82F6);
  static const Color infoSoft = Color(0xFFDBEAFE);

  // ============================================================
  //  ACCENTS
  // ============================================================
  static const Color accentBlue = Color(0xFF3B82F6);
  static const Color accentGreen = Color(0xFF22C55E);
  static const Color accentOrange = Color(0xFFF59E0B);
  static const Color accentRed = Color(0xFFEF4444);
  static const Color accentPurple = Color(0xFF8B5CF6);
  static const Color accentPink = Color(0xFFEC4899);
  static const Color accentTeal = Color(0xFF14B8A6);
  static const Color accentIndigo = Color(0xFF6366F1);

  // ============================================================
  //  DÉGRADÉS (Gradients)
  // ============================================================
  /// Dégradé de marque (indigo → violet).
  static const LinearGradient primaryGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFF4F46E5), Color(0xFF7C3AED)],
  );

  /// Dégradé du panneau branding (auth pages).
  static const LinearGradient brandGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFF4F46E5), Color(0xFF6366F1)],
  );

  /// Dégradé du panneau branding en dark (plus subtil).
  static const LinearGradient brandGradientDark = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFF0F172A), Color(0xFF1E1B4B)],
  );

  static const LinearGradient successGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFF22C55E), Color(0xFF10B981)],
  );

  static const LinearGradient warningGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFFF59E0B), Color(0xFFF97316)],
  );

  static const LinearGradient errorGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFFEF4444), Color(0xFFDC2626)],
  );

  // ============================================================
  //  OMBRES (adaptées light/dark)
  // ============================================================
  static List<BoxShadow> get shadowSmall => [
        BoxShadow(
          color: Colors.black.withValues(alpha: 0.04),
          blurRadius: 4,
          offset: const Offset(0, 1),
        ),
      ];

  static List<BoxShadow> get shadowMedium => [
        BoxShadow(
          color: Colors.black.withValues(alpha: 0.06),
          blurRadius: 12,
          offset: const Offset(0, 4),
        ),
      ];

  static List<BoxShadow> get shadowLarge => [
        BoxShadow(
          color: Colors.black.withValues(alpha: 0.10),
          blurRadius: 24,
          offset: const Offset(0, 8),
        ),
      ];

  // ============================================================
  //  RADIUS (cohérence des arrondis)
  // ============================================================
  static const double radiusSmall = 6.0;
  static const double radiusMedium = 10.0;
  static const double radiusLarge = 14.0;
  static const double radiusXLarge = 20.0;

  // ============================================================
  //  ESPACEMENTS (échelle 4)
  // ============================================================
  static const double space4 = 4.0;
  static const double space8 = 8.0;
  static const double space12 = 12.0;
  static const double space16 = 16.0;
  static const double space24 = 24.0;
  static const double space32 = 32.0;
  static const double space48 = 48.0;

  // ============================================================
  //  HELPERS (adaptatifs au contexte)
  // ============================================================

  /// Retourne la couleur de texte primaire selon le thème.
  static Color textPrimaryOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? textPrimaryDark
          : textPrimaryLight;

  static Color textSecondaryOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? textSecondaryDark
          : textSecondaryLight;

  static Color textTertiaryOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? textTertiaryDark
          : textTertiaryLight;

  static Color borderOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? darkBorder
          : lightBorder;

  static Color surfaceOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? darkSurface
          : lightSurface;

  static Color backgroundOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? darkBackground
          : lightBackground;

  // ============================================================
  //  ⚠️ ALIAS DE COMPATIBILITÉ (migration progressive)
  //  --------------------------------------------------------
  //  Ces constantes existaient dans l'ancienne version de
  //  AppColors. Elles sont conservées pour ne PAS casser le code
  //  existant pendant la migration vers le design system.
  //
  //  🎯 À TERME : supprimer ces alias et remplacer partout par
  //  les helpers `xxxOf(context)` ou les constantes explicites
  //  `lightXxx` / `darkXxx`.
  // ============================================================

  /// @deprecated Utiliser `lightBackground` ou `darkBackground`,
  /// ou `AppColors.backgroundOf(context)`.
  @Deprecated('Utiliser lightBackground/darkBackground ou backgroundOf(context)')
  static const Color background = lightSurface;

  /// @deprecated Utiliser `lightSurface` ou `darkSurface`.
  @Deprecated('Utiliser lightSurface/darkSurface ou surfaceOf(context)')
  static const Color surface = lightSurface;

  /// @deprecated Utiliser `lightSurfaceAlt` ou `darkSurfaceAlt`.
  @Deprecated('Utiliser lightSurfaceAlt/darkSurfaceAlt')
  static const Color cardBackground = Colors.white;

  /// @deprecated Utiliser `textPrimaryLight` ou `textPrimaryDark`.
  @Deprecated('Utiliser textPrimaryLight/textPrimaryDark ou textPrimaryOf(context)')
  static const Color textPrimary = textPrimaryLight;

  /// @deprecated Utiliser `textSecondaryLight` ou `textSecondaryDark`.
  @Deprecated('Utiliser textSecondaryLight/textSecondaryDark ou textSecondaryOf(context)')
  static const Color textSecondary = textSecondaryLight;

  /// @deprecated Utiliser `textTertiaryLight` ou `textTertiaryDark`.
  @Deprecated('Utiliser textTertiaryLight/textTertiaryDark ou textTertiaryOf(context)')
  static const Color textTertiary = textTertiaryLight;

  /// @deprecated Utiliser `textTertiaryLight`.
  @Deprecated('Utiliser textTertiaryLight')
  static const Color textLight = textTertiaryLight;

  /// @deprecated Utiliser `textDisabledLight`.
  @Deprecated('Utiliser textDisabledLight')
  static const Color textDisabled = textDisabledLight;

  /// @deprecated Utiliser `textPrimaryLight` ou `textPrimaryDark`.
  @Deprecated('Utiliser textPrimaryLight/textPrimaryDark')
  static const Color textDark = textPrimaryLight;

  /// @deprecated Utiliser `Colors.white`.
  @Deprecated('Utiliser Colors.white')
  static const Color textWhite = Colors.white;

  /// @deprecated Utiliser `lightBorder` ou `darkBorder`.
  @Deprecated('Utiliser lightBorder/darkBorder ou borderOf(context)')
  static const Color divider = lightBorder;

  /// @deprecated Utiliser `lightBorder` ou `darkBorder`.
  @Deprecated('Utiliser lightBorder/darkBorder ou borderOf(context)')
  static const Color border = lightBorder;

  /// @deprecated Utiliser `lightBorder`.
  @Deprecated('Utiliser lightBorder')
  static const Color borderLight = lightBorder;

  /// @deprecated Utiliser `darkBorderStrong`.
  @Deprecated('Utiliser darkBorderStrong')
  static const Color borderDark = darkBorderStrong;

  /// @deprecated Utiliser `lightSurfaceAlt`.
  @Deprecated('Utiliser lightSurfaceAlt')
  static const Color surfaceLight = lightSurfaceAlt;

  /// @deprecated Utiliser `darkSurfaceAlt`.
  @Deprecated('Utiliser darkSurfaceAlt')
  static const Color surfaceDark = darkSurfaceAlt;

  /// @deprecated Utiliser `brandGradient`.
  @Deprecated('Utiliser brandGradient')
  static const LinearGradient heroGradient = brandGradient;

  /// @deprecated Utiliser `primaryGradient`.
  @Deprecated('Utiliser primaryGradient')
  static const LinearGradient secondaryGradient = primaryGradient;

  /// @deprecated Utiliser `darkGradient` (à définir).
  @Deprecated('Utiliser un gradient explicite')
  static const LinearGradient darkGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFF0A0A0A), Color(0xFF141414)],
  );

  /// @deprecated Utiliser `lightSurfaceAlt`.
  @Deprecated('Utiliser lightSurfaceAlt')
  static const Color hoverLight = lightSurfaceAlt;

  /// @deprecated Utiliser `lightBorder`.
  @Deprecated('Utiliser lightBorder')
  static const Color pressedLight = lightBorder;

  /// @deprecated Utiliser `darkBorderStrong`.
  @Deprecated('Utiliser darkBorderStrong')
  static const Color hoverDark = darkBorderStrong;

  /// @deprecated Utiliser `darkBorderStrong`.
  @Deprecated('Utiliser darkBorderStrong')
  static const Color pressedDark = darkBorderStrong;
}