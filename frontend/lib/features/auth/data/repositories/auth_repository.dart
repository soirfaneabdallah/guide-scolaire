// frontend/lib/features/auth/data/repositories/auth_repository.dart

import 'package:dio/dio.dart';

import '../../../../core/network/api_client.dart';

/// Repository pour l'authentification.
///
/// Toutes les requêtes passent par [ApiClient.dio] qui gère
/// automatiquement le header `Authorization: Bearer <token>`.
class AuthRepository {
  final ApiClient apiClient;

  AuthRepository({required this.apiClient});

  Dio get _dio => apiClient.dio;

  // ============================================================
  // AUTHENTIFICATION
  // ============================================================

  /// Connexion : retourne les données utilisateur + le token.
  Future<AuthResult> login({
    required String email,
    required String password,
  }) async {
    final response = await _dio.post(
      '/auth/login',
      data: {
        'email': email.trim().toLowerCase(),
        'password': password,
      },
    );

    final data = response.data;
    return AuthResult(
      token: data['access_token'],
      user: data['user'] ?? {},
    );
  }

  /// Inscription : crée un compte et retourne les données utilisateur.
  Future<AuthResult> register({
    required String email,
    required String password,
    required String firstName,
    required String lastName,
    String? level,
  }) async {
    final response = await _dio.post(
      '/auth/register',
      data: {
        'email': email.trim().toLowerCase(),
        'password': password,
        'first_name': firstName.trim(),
        'last_name': lastName.trim(),
        if (level != null) 'level': level,
      },
    );

    final data = response.data;
    return AuthResult(
      token: data['access_token'],
      user: data['user'] ?? {},
    );
  }

  /// Récupère le profil de l'utilisateur connecté.
  Future<Map<String, dynamic>> getCurrentUser() async {
    final response = await _dio.get('/auth/me');
    return response.data;
  }

  /// Met à jour le profil de l'utilisateur.
  Future<Map<String, dynamic>> updateProfile({
    String? firstName,
    String? lastName,
    String? level,
    String? bio,
    String? school,
    String? phoneNumber,
    String? avatarUrl,
  }) async {
    final data = <String, dynamic>{};
    if (firstName != null) data['first_name'] = firstName;
    if (lastName != null) data['last_name'] = lastName;
    if (level != null) data['level'] = level;
    if (bio != null) data['bio'] = bio;
    if (school != null) data['school'] = school;
    if (phoneNumber != null) data['phone_number'] = phoneNumber;
    if (avatarUrl != null) data['avatar_url'] = avatarUrl;

    final response = await _dio.patch('/auth/me', data: data);
    return response.data;
  }

  /// Déconnexion (côté serveur, si l'API gère les sessions).
  Future<void> logout() async {
    try {
      await _dio.post('/auth/logout');
    } catch (_) {
      // On ignore les erreurs — le token est supprimé côté client
    }
  }

  // ============================================================
  // MOT DE PASSE OUBLIÉ
  // ============================================================

  /// Demande l'envoi d'un email de réinitialisation.
  ///
  /// Retourne `true` si la demande a été prise en compte
  /// (le backend renvoie toujours `sent: true` pour éviter
  /// l'énumération des comptes).
  Future<bool> forgotPassword(String email) async {
    final response = await _dio.post(
      '/auth/forgot-password',
      data: {'email': email.trim().toLowerCase()},
    );
    return response.data['sent'] == true;
  }

  /// Vérifie qu'un token de réinitialisation est valide.
  ///
  /// Retourne un objet avec `valid: true` et l'email masqué, ou `null`.
  Future<Map<String, dynamic>?> verifyResetToken(String token) async {
    try {
      final response = await _dio.get('/auth/verify-reset-token/$token');
      return response.data;
    } catch (e) {
      return null;
    }
  }

  /// Réinitialise le mot de passe avec un token valide.
  Future<bool> resetPassword({
    required String token,
    required String newPassword,
  }) async {
    final response = await _dio.post(
      '/auth/reset-password',
      data: {
        'token': token,
        'new_password': newPassword,
      },
    );
    return response.data['success'] == true;
  }
}

// ============================================================
// RÉSULTAT D'AUTHENTIFICATION
// ============================================================

/// Résultat d'un login ou register.
class AuthResult {
  final String token;
  final Map<String, dynamic> user;

  const AuthResult({
    required this.token,
    required this.user,
  });

  /// Extrait le rôle de l'utilisateur (STUDENT, TEACHER, ADMIN).
  String get role => (user['role'] as String?) ?? 'STUDENT';

  /// Extrait l'email.
  String get email => (user['email'] as String?) ?? '';

  /// Extrait le prénom.
  String get firstName => (user['first_name'] as String?) ?? '';

  /// Extrait le nom.
  String get lastName => (user['last_name'] as String?) ?? '';

  /// Extrait le niveau scolaire.
  String? get level => user['level'] as String?;
}