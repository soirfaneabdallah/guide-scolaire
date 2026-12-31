import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/routing/app_router.dart';
import '../../../core/routing/app_routes.dart';

class HomeCTA extends StatelessWidget {
  const HomeCTA({super.key});

  @override
  Widget build(BuildContext context) {
    final mobile = MediaQuery.sizeOf(context).width < 600;
    return Container(
      width: double.infinity,
      padding: EdgeInsets.symmetric(horizontal: mobile ? 20 : 40, vertical: 64),
      decoration: const BoxDecoration(gradient: AppColors.primaryGradient),
      child: Column(children: [
        Text('Prêt à progresser ?', textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.headlineMedium?.copyWith(
            color: Colors.white, fontSize: mobile ? 28 : 38)),
        const SizedBox(height: 14),
        Text('Rejoins E-learningAI et organise tes révisions avec des outils conçus pour apprendre.',
          textAlign: TextAlign.center,
          style: TextStyle(color: Colors.white.withValues(alpha: .9), fontSize: mobile ? 15 : 18, height: 1.5)),
        const SizedBox(height: 28),
        ElevatedButton(
          onPressed: () => AppRouter.pushNamed(context, AppRoutes.register),
          style: ElevatedButton.styleFrom(
            backgroundColor: Colors.white, foregroundColor: AppColors.primary,
            padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 18)),
          child: const Text('Créer mon compte'),
        ),
      ]),
    );
  }
}
