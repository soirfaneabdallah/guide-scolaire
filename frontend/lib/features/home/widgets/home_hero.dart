import 'package:flutter/material.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/routing/app_router.dart';
import '../../../core/routing/app_routes.dart';

class HomeHero extends StatelessWidget {
  const HomeHero({super.key});

  @override
  Widget build(BuildContext context) {
    final mobile = MediaQuery.sizeOf(context).width < 600;
    return Container(
      width: double.infinity,
      padding: EdgeInsets.symmetric(horizontal: mobile ? 22 : 64, vertical: mobile ? 72 : 104),
      decoration: const BoxDecoration(gradient: AppColors.brandGradient),
      child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: .13),
            borderRadius: BorderRadius.circular(30),
            border: Border.all(color: Colors.white.withValues(alpha: .25)),
          ),
          child: const Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(Icons.auto_awesome_outlined, color: Colors.white, size: 16),
            SizedBox(width: 9),
            Text('APPRENDRE AVEC PLUS DE CLARTÉ',
              style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: .8)),
          ]),
        ),
        const SizedBox(height: 28),
        Text('Votre apprentissage,\naugmenté par l’IA',
          textAlign: TextAlign.center,
          style: TextStyle(color: Colors.white, fontSize: mobile ? 34 : 52,
            height: 1.15, fontWeight: FontWeight.w700, letterSpacing: -1.1)),
        const SizedBox(height: 18),
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 680),
          child: Text(
            'Cours, exercices et accompagnement intelligent pour progresser à votre rythme, du collège au lycée.',
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.white.withValues(alpha: .9),
              fontSize: mobile ? 16 : 19, height: 1.6),
          ),
        ),
        const SizedBox(height: 34),
        ElevatedButton(
          onPressed: () => AppRouter.pushNamed(context, AppRoutes.register),
          style: ElevatedButton.styleFrom(
            backgroundColor: Colors.white, foregroundColor: AppColors.primary,
            padding: EdgeInsets.symmetric(horizontal: mobile ? 28 : 36, vertical: 18),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          ),
          child: const Row(mainAxisSize: MainAxisSize.min, children: [
            Text('Commencer maintenant'),
            SizedBox(width: 10),
            Icon(Icons.arrow_forward_rounded, size: 19),
          ]),
        ),
      ]),
    );
  }
}
