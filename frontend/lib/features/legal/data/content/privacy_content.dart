// lib/features/legal/data/content/privacy_content.dart

import '../../presentation/screens/legal_page.dart';

/// Politique de confidentialité de E-learningAI.
class PrivacyContent {
  static const String title = 'Politique de confidentialité';
  static const String lastUpdated = '28 septembre 2026';

  static const String intro =
      'Chez E-learningAI, la protection de vos données personnelles est une '
      'priorité. Cette politique explique quelles données nous collectons, '
      'comment nous les utilisons et quels sont vos droits.';

  static const List<LegalSection> sections = [
    LegalSection(
      title: '1. Données que nous collectons',
      paragraphs: [
        'Nous collectons uniquement les données nécessaires au bon '
            'fonctionnement de la plateforme :',
      ],
      bullets: [
        'Données d\'identification : prénom, nom, adresse email',
        'Données scolaires : niveau scolaire, établissement (optionnel)',
        'Données d\'usage : vidéos regardées, progression, préférences',
        'Données techniques : adresse IP, type d\'appareil, navigateur',
      ],
    ),
    LegalSection(
      title: '2. Utilisation de vos données',
      paragraphs: [
        'Vos données sont utilisées pour :',
      ],
      bullets: [
        'Créer et gérer votre compte utilisateur',
        'Personnaliser les vidéos pédagogiques à votre niveau',
        'Améliorer nos services grâce à l\'analyse d\'usage anonymisée',
        'Vous envoyer des notifications importantes (mises à jour, sécurité)',
        'Respecter nos obligations légales',
      ],
    ),
    LegalSection(
      title: '3. Partage des données',
      paragraphs: [
        'Nous ne vendons jamais vos données personnelles.',
        'Vos données peuvent être partagées uniquement avec :',
      ],
      bullets: [
        'Nos prestataires techniques (hébergement, services IA) soumis à '
            'des obligations de confidentialité strictes',
        'Les autorités compétentes en cas d\'obligation légale',
      ],
    ),
    LegalSection(
      title: '4. Sécurité des données',
      paragraphs: [
        'Nous mettons en œuvre des mesures techniques et organisationnelles '
            'appropriées pour protéger vos données contre tout accès non '
            'autorisé, modification ou destruction.',
        'Vos mots de passe sont chiffrés (bcrypt) et ne sont jamais stockés '
            'en clair.',
        'Les communications sont sécurisées via HTTPS.',
      ],
    ),
    LegalSection(
      title: '5. Durée de conservation',
      paragraphs: [
        'Vos données sont conservées aussi longtemps que votre compte est '
            'actif, puis supprimées dans un délai maximum de 30 jours après '
            'la suppression du compte.',
        'Certaines données peuvent être conservées plus longtemps pour '
            'respecter nos obligations légales.',
      ],
    ),
    LegalSection(
      title: '6. Cookies',
      paragraphs: [
        'Nous utilisons des cookies techniques strictement nécessaires au '
            'fonctionnement de la plateforme (session, préférences).',
        'Aucun cookie publicitaire ou de traçage tiers n\'est utilisé.',
      ],
    ),
    LegalSection(
      title: '7. Vos droits',
      paragraphs: [
        'Conformément aux réglementations applicables, vous disposez des '
            'droits suivants :',
      ],
      bullets: [
        'Droit d\'accès : obtenir une copie de vos données',
        'Droit de rectification : corriger vos données inexactes',
        'Droit à l\'effacement : demander la suppression de votre compte',
        'Droit à la portabilité : recevoir vos données dans un format '
            'structuré',
        'Droit d\'opposition : refuser certains traitements',
      ],
    ),
    LegalSection(
      title: '8. Données des mineurs',
      paragraphs: [
        'La plateforme est destinée aux élèves de 13 ans et plus.',
        'Pour les utilisateurs de moins de 18 ans, nous recommandons '
            'l\'implication d\'un parent ou tuteur légal dans la création du '
            'compte et la gestion des données.',
      ],
    ),
    LegalSection(
      title: '9. Transferts internationaux',
      paragraphs: [
        'Vos données peuvent être traitées sur des serveurs situés hors des '
            'Comores. Dans ce cas, nous nous assurons que des garanties '
            'appropriées sont en place.',
      ],
    ),
    LegalSection(
      title: '10. Modifications de la politique',
      paragraphs: [
        'Cette politique peut être mise à jour périodiquement. En cas de '
            'changement important, vous serez informé par notification dans '
            'l\'application.',
      ],
    ),
  ];

  static const String contact =
      'Pour exercer vos droits ou pour toute question sur vos données, '
      'contactez-nous à privacy@elearningai.km';
}