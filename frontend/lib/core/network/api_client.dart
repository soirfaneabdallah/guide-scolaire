// frontend/lib/core/network/api_client.dart

import 'package:dio/dio.dart';
import '../config/environment.dart';
import '../../features/auth/providers/auth_provider.dart';

class ApiClient {
  ApiClient({
    required AuthProvider authProvider,
  }) : _authProvider = authProvider {
    _dio = Dio(
      BaseOptions(
        // 🔥 CORRECTION ICI : Utiliser apiBase au lieu de baseUrl
        baseUrl: EnvironmentConfig.apiBase,  // 👈 http://localhost:8000/api/v1
        connectTimeout: const Duration(seconds: 30),
        receiveTimeout: const Duration(minutes: 5),  // 5 minutes
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
      ),
    );

    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          final token = _authProvider.token;
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          return handler.next(options);
        },
        onError: (error, handler) async {
          if (error.response?.statusCode == 401) {
            _authProvider.logout();
          }
          return handler.next(error);
        },
      ),
    );


  }

  late final Dio _dio;
  final AuthProvider _authProvider;

  Dio get dio => _dio;

  /// Construit une URL API à partir de la base réellement utilisée par Dio.
  /// Évite les divergences entre les requêtes HTTP et les lecteurs média.
  Uri buildApiUri(
    String path, {
    Map<String, String>? queryParameters,
  }) {
    final base = _dio.options.baseUrl.replaceFirst(RegExp(r'/+
  Future<Response> get(String path, {Map<String, dynamic>? queryParameters}) {
    return _dio.get(path, queryParameters: queryParameters);
  }

  Future<Response> post(String path, {dynamic data}) {
    return _dio.post(path, data: data);
  }

  Future<Response> put(String path, {dynamic data}) {
    return _dio.put(path, data: data);
  }

  Future<Response> delete(String path) {
    return _dio.delete(path);
  }

  Future<Response> patch(String path, {dynamic data}) {
    return _dio.patch(path, data: data);
  }
}), '');
    final relativePath = path.startsWith('/') ? path.substring(1) : path;
    return Uri.parse('$base/$relativePath').replace(
      queryParameters: queryParameters,
    );
  }

  /// Résout une URL de fichier sur l'origine du serveur API.
  /// Les anciennes URLs absolues enregistrées en localhost sont adaptées
  /// à l'hôte courant lorsque l'application est ouverte depuis un autre poste.
  Uri resolveServerUri(String value) {
    final parsed = Uri.tryParse(value.trim());
    if (parsed == null) {
      throw FormatException('URL de fichier invalide', value);
    }

    final apiUri = Uri.parse(_dio.options.baseUrl);
    final origin = apiUri.replace(
      path: '/',
      query: null,
      fragment: null,
    );

    if (parsed.hasScheme) {
      final localHost = parsed.host.toLowerCase() == 'localhost' ||
          parsed.host == '127.0.0.1' ||
          parsed.host == '0.0.0.0';
      if (localHost) {
        return origin.replace(
          path: parsed.path,
          query: parsed.hasQuery ? parsed.query : null,
          fragment: parsed.hasFragment ? parsed.fragment : null,
        );
      }
      return parsed;
    }

    return origin.resolveUri(parsed);
  }

  Future<Response> get(String path, {Map<String, dynamic>? queryParameters}) {
    return _dio.get(path, queryParameters: queryParameters);
  }

  Future<Response> post(String path, {dynamic data}) {
    return _dio.post(path, data: data);
  }

  Future<Response> put(String path, {dynamic data}) {
    return _dio.put(path, data: data);
  }

  Future<Response> delete(String path) {
    return _dio.delete(path);
  }

  Future<Response> patch(String path, {dynamic data}) {
    return _dio.patch(path, data: data);
  }
}