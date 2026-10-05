// frontend/lib/features/auth/data/services/remember_me_service.dart

import 'package:shared_preferences/shared_preferences.dart';

/// Service pour la fonctionnalité "Se souvenir de moi".
///
/// ⚠️ On ne stocke JAMAIS le mot de passe. Uniquement l'email
/// (et éventuellement un flag "remember me").
class RememberMeService {
  static const _keyEmail = 'remember_me_email';
  static const _keyEnabled = 'remember_me_enabled';

  /// Sauvegarde l'email si "Se souvenir de moi" est coché.
  static Future<void> save(String email) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_keyEmail, email);
    await prefs.setBool(_keyEnabled, true);
  }

  /// Efface l'email mémorisé (si décoché).
  static Future<void> clear() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_keyEmail);
    await prefs.setBool(_keyEnabled, false);
  }

  /// Récupère l'email mémorisé (ou null).
  static Future<String?> getEmail() async {
    final prefs = await SharedPreferences.getInstance();
    final enabled = prefs.getBool(_keyEnabled) ?? false;
    if (!enabled) return null;
    return prefs.getString(_keyEmail);
  }

  /// Vérifie si "Se souvenir de moi" était activé.
  static Future<bool> isEnabled() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_keyEnabled) ?? false;
  }
}