import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../features/settings/providers/settings_provider.dart';

/// Contrôle compact du thème, disponible avant et après authentification.
class ThemeToggleButton extends StatelessWidget {
  const ThemeToggleButton({super.key, this.showLabel = false});

  final bool showLabel;

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsProvider>();
    final isDark = settings.darkMode;
    final foreground = Theme.of(context).colorScheme.onSurface;

    return Tooltip(
      message: isDark ? 'Activer le thème clair' : 'Activer le thème sombre',
      child: IconButton(
        onPressed: () => settings.toggleDarkMode(!isDark),
        icon: Icon(
          isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
          color: foreground,
        ),
        style: IconButton.styleFrom(
          minimumSize: const Size(44, 44),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
    );
  }
}
