// frontend/lib/main.dart

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_web_plugins/url_strategy.dart';
import 'package:provider/provider.dart';

import 'core/l10n/app_localizations.dart';
import 'core/network/api_client.dart';
import 'core/routing/app_router.dart';
import 'core/themes/app_theme.dart';
import 'features/auth/providers/auth_provider.dart';
import 'features/chat/presentation/providers/chat_provider.dart';
import 'features/chat/repositories/chat_repository.dart';
import 'features/dashboard/providers/dashboard_provider.dart';
import 'features/exercises/providers/exercices_provider.dart';
import 'features/library/providers/library_provider.dart';
import 'features/settings/providers/settings_provider.dart';
import 'features/home/presentation/screens/home_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // ✅ Path URL strategy (pas de # dans l'URL)
  setUrlStrategy(PathUrlStrategy());

  // await Firebase.initializeApp(); // à réactiver plus tard

  runApp(const MyApp());
}

class MyApp extends StatefulWidget {
  const MyApp({super.key});

  @override
  State<MyApp> createState() => _MyAppState();
}

class _MyAppState extends State<MyApp> {
  late AuthProvider authProvider;
  late ApiClient apiClient;
  late SettingsProvider settingsProvider;

  @override
  void initState() {
    super.initState();

    authProvider = AuthProvider();
    apiClient = ApiClient(authProvider: authProvider);
    authProvider.setApiClient(apiClient);
    // authProvider.init();

    settingsProvider = SettingsProvider();
  }

  @override
  void dispose() {
    authProvider.dispose();
    settingsProvider.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: authProvider),
        ChangeNotifierProvider.value(value: settingsProvider),
        Provider<ApiClient>.value(value: apiClient),
        ChangeNotifierProvider(
          create: (context) => DashboardProvider(apiClient: apiClient),
        ),
        ChangeNotifierProvider(
          create: (context) => LibraryProvider(apiClient: apiClient),
        ),
        ChangeNotifierProvider<ExercicesProvider>(
          create: (_) => ExercicesProvider(apiClient: apiClient),
        ),
        ChangeNotifierProxyProvider2<AuthProvider, DashboardProvider, ChatProvider>(
          create: (context) {
            final auth = context.read<AuthProvider>();
            final dashboard = context.read<DashboardProvider>();
            final api = context.read<ApiClient>();
            return ChatProvider(
              chatRepository: ChatRepository(apiClient: api),
              authProvider: auth,
              subjectId: dashboard.selectedSubject?.id ?? 1,
            );
          },
          update: (context, auth, dashboard, previous) {
            final api = context.read<ApiClient>();
            final newSubjectId = dashboard.selectedSubject?.id ?? 1;
            if (previous != null && previous.subjectId != newSubjectId) {
              return ChatProvider(
                chatRepository: ChatRepository(apiClient: api),
                authProvider: auth,
                subjectId: newSubjectId,
              );
            }
            return previous ??
                ChatProvider(
                  chatRepository: ChatRepository(apiClient: api),
                  authProvider: auth,
                  subjectId: newSubjectId,
                );
          },
        ),
      ],
      child: Consumer2<AuthProvider, SettingsProvider>(
        builder: (context, auth, settings, _) {
          // ---------- Écran de chargement ----------
          if (!auth.isInitialized) {
            return MaterialApp(
              debugShowCheckedModeBanner: false,
              theme: AppTheme.light,
              darkTheme: AppTheme.dark,
              themeMode: settings.darkMode
                  ? ThemeMode.dark
                  : ThemeMode.light,
              home: const _SplashScreen(),
            );
          }

          // ---------- App principale ----------
          return MaterialApp(
            title: 'E-learningAI',
            debugShowCheckedModeBanner: false,

            // ✅ Support des langues
            locale: Locale(settings.language),
            supportedLocales: const [
              Locale('fr'),
              Locale('en'),
              Locale('es'),
              Locale('ar'),
            ],
            localizationsDelegates: const [
              AppLocalizations.delegate,
              GlobalMaterialLocalizations.delegate,
              GlobalWidgetsLocalizations.delegate,
              GlobalCupertinoLocalizations.delegate,
            ],

            // ✅ Thème unifié (design system)
            themeMode:
                settings.darkMode ? ThemeMode.dark : ThemeMode.light,
            theme: AppTheme.light,
            darkTheme: AppTheme.dark,

            // ✅ Route par défaut + routes nommées
            home:  HomeScreen(),
            onGenerateRoute: AppRouter.generateRoute,
          );
        },
      ),
    );
  }
}

// ============================================================
// ÉCRAN DE CHARGEMENT (splash)
// ============================================================

class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return Scaffold(
      backgroundColor: isDark ? const Color(0xFF0A0A0A) : Colors.white,
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            SizedBox(
              width: 40,
              height: 40,
              child: CircularProgressIndicator(
                strokeWidth: 2.5,
                color: Theme.of(context).colorScheme.primary,
              ),
            ),
            const SizedBox(height: 20),
            Text(
              'Chargement…',
              style: TextStyle(
                fontSize: 14,
                letterSpacing: 0.2,
                color: isDark ? Colors.grey[400] : Colors.grey[600],
              ),
            ),
          ],
        ),
      ),
    );
  }
}