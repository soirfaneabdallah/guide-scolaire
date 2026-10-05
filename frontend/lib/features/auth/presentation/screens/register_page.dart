// frontend/lib/features/auth/presentation/screens/register_page.dart

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:provider/provider.dart';
import 'package:flutter/gestures.dart';
import '../../../../core/routing/app_routes.dart';
import '../../../../core/constants/app_colors.dart';
import '../../../../core/routing/app_routes.dart';
import '../../providers/auth_provider.dart';

class RegisterPage extends StatefulWidget {
  const RegisterPage({super.key});

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage>
    with SingleTickerProviderStateMixin {
  final _formKey = GlobalKey<FormState>();
  final _firstNameController = TextEditingController();
  final _lastNameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();

  final _firstNameFocus = FocusNode();
  final _lastNameFocus = FocusNode();
  final _emailFocus = FocusNode();
  final _passwordFocus = FocusNode();
  final _confirmFocus = FocusNode();

  bool _isPasswordVisible = false;
  bool _isConfirmPasswordVisible = false;
  bool _acceptTerms = false;
  String _selectedLevel = '6ème';

  // Indicateur de force du mot de passe
  double _passwordStrength = 0.0;

  late AnimationController _animationController;
  late Animation<double> _fadeAnimation;
  late Animation<Offset> _slideAnimation;

  final List<String> _levels = [
    '6ème', '5ème', '4ème', '3ème',
    'Seconde', 'Première', 'Terminale',
  ];

  @override
  void initState() {
    super.initState();
    _initAnimations();
    _passwordController.addListener(_updatePasswordStrength);
  }

  void _initAnimations() {
    _animationController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 600),
    );

    _fadeAnimation = CurvedAnimation(
      parent: _animationController,
      curve: Curves.easeOutCubic,
    );

    _slideAnimation = Tween<Offset>(
      begin: const Offset(0, 0.04),
      end: Offset.zero,
    ).animate(CurvedAnimation(
      parent: _animationController,
      curve: Curves.easeOutCubic,
    ));

    _animationController.forward();
  }

  void _updatePasswordStrength() {
    final pwd = _passwordController.text;
    double strength = 0.0;
    if (pwd.length >= 6) strength += 0.25;
    if (pwd.length >= 10) strength += 0.25;
    if (pwd.contains(RegExp(r'[A-Z]'))) strength += 0.25;
    if (pwd.contains(RegExp(r'[0-9]'))) strength += 0.15;
    if (pwd.contains(RegExp(r'[^A-Za-z0-9]'))) strength += 0.10;

    setState(() => _passwordStrength = strength.clamp(0.0, 1.0));
  }

  @override
  void dispose() {
    _firstNameController.dispose();
    _lastNameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmPasswordController.dispose();
    _firstNameFocus.dispose();
    _lastNameFocus.dispose();
    _emailFocus.dispose();
    _passwordFocus.dispose();
    _confirmFocus.dispose();
    _animationController.dispose();
    super.dispose();
  }

  // ============================================================
  // ACTIONS
  // ============================================================

  Future<void> _handleRegister() async {
    if (!_formKey.currentState!.validate()) return;

    if (!_acceptTerms) {
      _showSnackBar(
        message: 'Veuillez accepter les conditions d\'utilisation',
        isError: true,
      );
      return;
    }

    FocusScope.of(context).unfocus();

    final authProvider = Provider.of<AuthProvider>(context, listen: false);
    final success = await authProvider.register(
      email: _emailController.text.trim(),
      password: _passwordController.text,
      firstName: _firstNameController.text.trim(),
      lastName: _lastNameController.text.trim(),
      level: _selectedLevel,
    );

    if (!mounted) return;

    if (success) {
      _showSnackBar(message: '🎉 Compte créé avec succès !');
      Navigator.pushNamed(context, AppRoutes.login);
    } else {
      _showSnackBar(
        message: authProvider.error ?? 'Erreur lors de l\'inscription',
        isError: true,
      );
      authProvider.clearError();
    }
  }

  void _showSnackBar({required String message, bool isError = false}) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Row(
            children: [
              Icon(
                isError
                    ? Icons.error_outline
                    : Icons.check_circle_outline,
                color: Colors.white,
                size: 20,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(message, style: const TextStyle(fontSize: 14)),
              ),
            ],
          ),
          backgroundColor: isError
              ? const Color(0xFFDC2626)
              : const Color(0xFF16A34A),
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
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final size = MediaQuery.of(context).size;
    final isDesktop = size.width >= 900;

    return Scaffold(
      backgroundColor: isDark ? const Color(0xFF0A0A0A) : Colors.white,
      body: Consumer<AuthProvider>(
        builder: (context, authProvider, _) {
          return isDesktop
              ? _buildDesktopLayout(authProvider, isDark)
              : _buildMobileLayout(authProvider, isDark);
        },
      ),
    );
  }

  // ============================================================
  // LAYOUT DESKTOP
  // ============================================================

  Widget _buildDesktopLayout(AuthProvider authProvider, bool isDark) {
    return Row(
      children: [
        Expanded(flex: 5, child: _buildBrandPanel(isDark)),
        Expanded(
          flex: 4,
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 48, vertical: 32),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: FadeTransition(
                  opacity: _fadeAnimation,
                  child: SlideTransition(
                    position: _slideAnimation,
                    child: _buildForm(authProvider, isDark),
                  ),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  // ============================================================
  // LAYOUT MOBILE
  // ============================================================

  Widget _buildMobileLayout(AuthProvider authProvider, bool isDark) {
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 440),
          child: FadeTransition(
            opacity: _fadeAnimation,
            child: SlideTransition(
              position: _slideAnimation,
              child: _buildForm(authProvider, isDark),
            ),
          ),
        ),
      ),
    );
  }

  // ============================================================
  // PANNEAU BRANDING
  // ============================================================

  Widget _buildBrandPanel(bool isDark) {
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: isDark
              ? [const Color(0xFF0F172A), const Color(0xFF1E1B4B)]
              : [AppColors.primary, const Color(0xFF6366F1)],
        ),
      ),
      child: Stack(
        children: [
          Positioned(
            top: -80,
            right: -80,
            child: Container(
              width: 300,
              height: 300,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: Colors.white.withOpacity(0.05),
              ),
            ),
          ),
          Positioned(
            bottom: -100,
            left: -60,
            child: Container(
              width: 250,
              height: 250,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: Colors.white.withOpacity(0.05),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(64),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    SvgPicture.asset(
                      'assets/images/logo.svg',
                      width: 36,
                      height: 36,
                      colorFilter: const ColorFilter.mode(
                        Colors.white,
                        BlendMode.srcIn,
                      ),
                    ),
                    const SizedBox(width: 12),
                    const Text(
                      'E-learningAI',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                        letterSpacing: -0.5,
                      ),
                    ),
                  ],
                ),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Rejoins-nous.',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 44,
                        fontWeight: FontWeight.w700,
                        height: 1.15,
                        letterSpacing: -1.5,
                      ),
                    ),
                    const SizedBox(height: 24),
                    Text(
                      'Crée ton compte gratuitement et accède à des '
                      'centaines de vidéos pédagogiques adaptées à ton niveau.',
                      style: TextStyle(
                        color: Colors.white.withOpacity(0.75),
                        fontSize: 16,
                        height: 1.5,
                      ),
                    ),
                    const SizedBox(height: 32),
                    // Bénéfices
                    _buildBenefit(
                      Icons.auto_awesome_rounded,
                      'Vidéos générées à la demande',
                    ),
                    const SizedBox(height: 12),
                    _buildBenefit(
                      Icons.school_rounded,
                      'Adapté à ton niveau scolaire',
                    ),
                    const SizedBox(height: 12),
                    _buildBenefit(
                      Icons.speed_rounded,
                      'Apprentissage à ton rythme',
                    ),
                  ],
                ),
                Text(
                  '© 2026 E-learningAI · Comores',
                  style: TextStyle(
                    color: Colors.white.withOpacity(0.5),
                    fontSize: 13,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildBenefit(IconData icon, String label) {
    return Row(
      children: [
        Container(
          width: 32,
          height: 32,
          decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.12),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Icon(icon, color: Colors.white, size: 16),
        ),
        const SizedBox(width: 12),
        Text(
          label,
          style: TextStyle(
            color: Colors.white.withOpacity(0.9),
            fontSize: 14,
            fontWeight: FontWeight.w500,
          ),
        ),
      ],
    );
  }

  // ============================================================
  // FORMULAIRE
  // ============================================================

  Widget _buildForm(AuthProvider authProvider, bool isDark) {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          // Logo mobile
          if (MediaQuery.of(context).size.width < 900) ...[
            Center(
              child: SvgPicture.asset(
                'assets/images/logo.svg',
                width: 48,
                height: 48,
                colorFilter: const ColorFilter.mode(
                  AppColors.primary,
                  BlendMode.srcIn,
                ),
              ),
            ),
            const SizedBox(height: 32),
          ],

          // Titre
          Text(
            'Créer un compte',
            style: TextStyle(
              fontSize: 28,
              fontWeight: FontWeight.w700,
              letterSpacing: -0.8,
              color: isDark ? Colors.white : const Color(0xFF111827),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Quelques informations et c\'est parti.',
            style: TextStyle(
              fontSize: 15,
              color: isDark ? Colors.grey[400] : const Color(0xFF6B7280),
            ),
          ),

          const SizedBox(height: 32),

          // Prénom + Nom
          Row(
            children: [
              Expanded(
                child: _buildField(
                  controller: _firstNameController,
                  focusNode: _firstNameFocus,
                  label: 'Prénom',
                  hint: 'Youssouf',
                  icon: Icons.person_outline_rounded,
                  isDark: isDark,
                  nextFocus: _lastNameFocus,
                  validator: (v) {
                    if (v == null || v.isEmpty) return 'Requis';
                    if (v.length < 2) return 'Trop court';
                    return null;
                  },
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _buildField(
                  controller: _lastNameController,
                  focusNode: _lastNameFocus,
                  label: 'Nom',
                  hint: 'Mohamed',
                  icon: Icons.person_outline_rounded,
                  isDark: isDark,
                  nextFocus: _emailFocus,
                  validator: (v) {
                    if (v == null || v.isEmpty) return 'Requis';
                    if (v.length < 2) return 'Trop court';
                    return null;
                  },
                ),
              ),
            ],
          ),

          const SizedBox(height: 16),

          // Email
          _buildField(
            controller: _emailController,
            focusNode: _emailFocus,
            label: 'Email',
            hint: 'youssouf@email.com',
            icon: Icons.mail_outline_rounded,
            keyboardType: TextInputType.emailAddress,
            isDark: isDark,
            nextFocus: _passwordFocus,
            validator: (v) {
              if (v == null || v.isEmpty) return 'Email requis';
              if (!v.contains('@') || !v.contains('.')) return 'Email invalide';
              return null;
            },
          ),

          const SizedBox(height: 16),

          // Niveau
          _buildLevelDropdown(isDark),

          const SizedBox(height: 16),

          // Mot de passe
          _buildField(
            controller: _passwordController,
            focusNode: _passwordFocus,
            label: 'Mot de passe',
            hint: '••••••••',
            icon: Icons.lock_outline_rounded,
            obscureText: !_isPasswordVisible,
            isDark: isDark,
            nextFocus: _confirmFocus,
            suffix: IconButton(
              icon: Icon(
                _isPasswordVisible
                    ? Icons.visibility_off_outlined
                    : Icons.visibility_outlined,
                size: 20,
                color: isDark ? Colors.grey[500] : const Color(0xFF9CA3AF),
              ),
              onPressed: () =>
                  setState(() => _isPasswordVisible = !_isPasswordVisible),
            ),
            validator: (v) {
              if (v == null || v.isEmpty) return 'Mot de passe requis';
              if (v.length < 6) return 'Minimum 6 caractères';
              if (!v.contains(RegExp(r'[A-Z]'))) {
                return 'Au moins une majuscule';
              }
              if (!v.contains(RegExp(r'[0-9]'))) {
                return 'Au moins un chiffre';
              }
              return null;
            },
          ),

          // Indicateur de force
          if (_passwordController.text.isNotEmpty) ...[
            const SizedBox(height: 8),
            _buildPasswordStrength(isDark),
          ],

          const SizedBox(height: 16),

          // Confirmation
          _buildField(
            controller: _confirmPasswordController,
            focusNode: _confirmFocus,
            label: 'Confirmer le mot de passe',
            hint: '••••••••',
            icon: Icons.check_circle_outline_rounded,
            obscureText: !_isConfirmPasswordVisible,
            isDark: isDark,
            onSubmitted: (_) => _handleRegister(),
            suffix: IconButton(
              icon: Icon(
                _isConfirmPasswordVisible
                    ? Icons.visibility_off_outlined
                    : Icons.visibility_outlined,
                size: 20,
                color: isDark ? Colors.grey[500] : const Color(0xFF9CA3AF),
              ),
              onPressed: () => setState(
                () => _isConfirmPasswordVisible = !_isConfirmPasswordVisible,
              ),
            ),
            validator: (v) {
              if (v == null || v.isEmpty) return 'Confirmation requise';
              if (v != _passwordController.text) {
                return 'Les mots de passe ne correspondent pas';
              }
              return null;
            },
          ),

          const SizedBox(height: 16),

          // Conditions
          _buildTermsCheckbox(isDark),

          const SizedBox(height: 24),

          // Bouton
          _buildPrimaryButton(authProvider),

          const SizedBox(height: 32),

          // Séparateur
          _buildDivider(isDark),

          const SizedBox(height: 24),

          // Lien connexion
          _buildLoginLink(isDark),
        ],
      ),
    );
  }

  // ============================================================
  // CHAMP DE SAISIE (réutilisable)
  // ============================================================

  Widget _buildField({
    required TextEditingController controller,
    required FocusNode focusNode,
    required String label,
    required String hint,
    required IconData icon,
    required bool isDark,
    bool obscureText = false,
    TextInputType? keyboardType,
    Widget? suffix,
    FocusNode? nextFocus,
    void Function(String)? onSubmitted,
    String? Function(String?)? validator,
  }) {
    final fill = isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF9FAFB);
    final border = isDark ? const Color(0xFF262626) : const Color(0xFFE5E7EB);
    final textColor = isDark ? Colors.white : const Color(0xFF111827);
    final hintColor = isDark ? Colors.grey[600] : const Color(0xFF9CA3AF);

    return TextFormField(
      controller: controller,
      focusNode: focusNode,
      obscureText: obscureText,
      keyboardType: keyboardType,
      textInputAction: nextFocus != null
          ? TextInputAction.next
          : TextInputAction.done,
      onFieldSubmitted: (v) {
        if (onSubmitted != null) {
          onSubmitted(v);
        } else if (nextFocus != null) {
          nextFocus.requestFocus();
        }
      },
      style: TextStyle(color: textColor, fontSize: 15),
      validator: validator,
      decoration: InputDecoration(
        labelText: label,
        hintText: hint,
        hintStyle: TextStyle(color: hintColor, fontSize: 15),
        labelStyle: TextStyle(
          color: isDark ? Colors.grey[400] : const Color(0xFF6B7280),
          fontSize: 14,
          fontWeight: FontWeight.w500,
        ),
        floatingLabelStyle: const TextStyle(
          color: AppColors.primary,
          fontSize: 13,
          fontWeight: FontWeight.w600,
        ),
        prefixIcon: Icon(icon, size: 20, color: hintColor),
        suffixIcon: suffix,
        filled: true,
        fillColor: fill,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 18,
        ),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: border, width: 1),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: border, width: 1),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AppColors.primary, width: 2),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: Color(0xFFDC2626), width: 1.5),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: Color(0xFFDC2626), width: 2),
        ),
        errorStyle: const TextStyle(
          color: Color(0xFFDC2626),
          fontSize: 12,
          fontWeight: FontWeight.w500,
        ),
      ),
    );
  }

  // ============================================================
  // DROPDOWN NIVEAU
  // ============================================================

  Widget _buildLevelDropdown(bool isDark) {
    final fill = isDark ? const Color(0xFF1A1A1A) : const Color(0xFFF9FAFB);
    final border = isDark ? const Color(0xFF262626) : const Color(0xFFE5E7EB);
    final textColor = isDark ? Colors.white : const Color(0xFF111827);

    return DropdownButtonFormField<String>(
      value: _selectedLevel,
      isExpanded: true,
      dropdownColor: isDark ? const Color(0xFF1A1A1A) : Colors.white,
      icon: Icon(
        Icons.keyboard_arrow_down_rounded,
        color: isDark ? Colors.grey[500] : const Color(0xFF9CA3AF),
      ),
      style: TextStyle(color: textColor, fontSize: 15),
      decoration: InputDecoration(
        labelText: 'Niveau scolaire',
        labelStyle: TextStyle(
          color: isDark ? Colors.grey[400] : const Color(0xFF6B7280),
          fontSize: 14,
          fontWeight: FontWeight.w500,
        ),
        floatingLabelStyle: const TextStyle(
          color: AppColors.primary,
          fontSize: 13,
          fontWeight: FontWeight.w600,
        ),
        prefixIcon: Icon(
          Icons.school_outlined,
          size: 20,
          color: isDark ? Colors.grey[500] : const Color(0xFF9CA3AF),
        ),
        filled: true,
        fillColor: fill,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 18,
        ),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: border, width: 1),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: border, width: 1),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AppColors.primary, width: 2),
        ),
      ),
      items: _levels.map((value) {
        return DropdownMenuItem<String>(
          value: value,
          child: Text(value),
        );
      }).toList(),
      onChanged: (value) {
        if (value != null) setState(() => _selectedLevel = value);
      },
    );
  }

  // ============================================================
  // INDICATEUR DE FORCE DU MOT DE PASSE
  // ============================================================

  Widget _buildPasswordStrength(bool isDark) {
    Color color;
    String label;
    if (_passwordStrength < 0.4) {
      color = const Color(0xFFDC2626);
      label = 'Faible';
    } else if (_passwordStrength < 0.7) {
      color = const Color(0xFFF59E0B);
      label = 'Moyen';
    } else {
      color = const Color(0xFF16A34A);
      label = 'Fort';
    }

    return Row(
      children: [
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(3),
            child: LinearProgressIndicator(
              value: _passwordStrength,
              minHeight: 5,
              backgroundColor:
                  isDark ? const Color(0xFF262626) : const Color(0xFFE5E7EB),
              valueColor: AlwaysStoppedAnimation<Color>(color),
            ),
          ),
        ),
        const SizedBox(width: 12),
        Text(
          label,
          style: TextStyle(
            color: color,
            fontSize: 12,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }

  // ============================================================
  // CONDITIONS GÉNÉRALES
  // ============================================================

  Widget _buildTermsCheckbox(bool isDark) {
    return InkWell(
      onTap: () => setState(() => _acceptTerms = !_acceptTerms),
      borderRadius: BorderRadius.circular(8),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 2),
              child: SizedBox(
                width: 18,
                height: 18,
                child: Checkbox(
                  value: _acceptTerms,
                  onChanged: (v) =>
                      setState(() => _acceptTerms = v ?? false),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(4),
                  ),
                  side: BorderSide(
                    color: isDark
                        ? const Color(0xFF404040)
                        : const Color(0xFFD1D5DB),
                    width: 1.5,
                  ),
                  activeColor: AppColors.primary,
                  materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  visualDensity: VisualDensity.compact,
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child:// Dans register_page.dart — fonction _buildTermsCheckbox

    RichText(
      text: TextSpan(
        style: TextStyle(
          fontSize: 13,
          height: 1.5,
          color: isDark ? Colors.grey[400] : const Color(0xFF6B7280),
        ),
        children: [
          const TextSpan(text: 'J\'accepte les '),
          TextSpan(
            text: 'conditions d\'utilisation',
            style: const TextStyle(
              color: AppColors.primary,
              fontWeight: FontWeight.w600,
            ),
            recognizer: TapGestureRecognizer()
              ..onTap = () {
                Navigator.pushNamed(
                  context,
                  AppRoutes.termsOfService,
                );
              },
          ),
          const TextSpan(text: ' et la '),
          TextSpan(
            text: 'politique de confidentialité',
            style: const TextStyle(
              color: AppColors.primary,
              fontWeight: FontWeight.w600,
            ),
            recognizer: TapGestureRecognizer()
              ..onTap = () {
                Navigator.pushNamed(
                  context,
                  AppRoutes.privacyPolicy,
                );
              },
          ),
          const TextSpan(text: '.'),
        ],
      ),
    ),
                ),
              ],
            ),
          ),
        );
      }

  // ============================================================
  // BOUTON PRINCIPAL
  // ============================================================

  Widget _buildPrimaryButton(AuthProvider authProvider) {
    final isLoading = authProvider.isLoading;

    return SizedBox(
      height: 52,
      child: ElevatedButton(
        onPressed: isLoading ? null : _handleRegister,
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.primary,
          foregroundColor: Colors.white,
          disabledBackgroundColor: AppColors.primary.withOpacity(0.6),
          disabledForegroundColor: Colors.white70,
          elevation: 0,
          shadowColor: Colors.transparent,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
        ),
        child: AnimatedSwitcher(
          duration: const Duration(milliseconds: 200),
          child: isLoading
              ? const SizedBox(
                  key: ValueKey('loading'),
                  height: 22,
                  width: 22,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    color: Colors.white,
                  ),
                )
              : const Row(
                  key: ValueKey('label'),
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(
                      'Créer mon compte',
                      style: TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 0.2,
                      ),
                    ),
                    SizedBox(width: 8),
                    Icon(Icons.arrow_forward_rounded, size: 18),
                  ],
                ),
        ),
      ),
    );
  }

  // ============================================================
  // SÉPARATEUR
  // ============================================================

  Widget _buildDivider(bool isDark) {
    final color = isDark ? const Color(0xFF262626) : const Color(0xFFE5E7EB);
    final textColor = isDark ? Colors.grey[500] : const Color(0xFF9CA3AF);

    return Row(
      children: [
        Expanded(child: Divider(color: color, height: 1)),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Text(
            'OU',
            style: TextStyle(
              color: textColor,
              fontSize: 11,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.8,
            ),
          ),
        ),
        Expanded(child: Divider(color: color, height: 1)),
      ],
    );
  }

  // ============================================================
  // LIEN CONNEXION
  // ============================================================

  Widget _buildLoginLink(bool isDark) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Text(
          'Déjà un compte ?',
          style: TextStyle(
            color: isDark ? Colors.grey[400] : const Color(0xFF6B7280),
            fontSize: 14,
          ),
        ),
        TextButton(
          onPressed: () =>
              Navigator.pushNamed(context, AppRoutes.login),
          style: TextButton.styleFrom(
            foregroundColor: AppColors.primary,
            padding: const EdgeInsets.symmetric(horizontal: 8),
            minimumSize: const Size(0, 32),
            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
          ),
          child: const Text(
            'Se connecter',
            style: TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ],
    );
  }
}