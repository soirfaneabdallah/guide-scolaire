// lib/features/legal/data/content/terms_content.dart

import '../../presentation/screens/legal_page.dart';

/// Conditions Générales d'Utilisation de E-learningAI.
class TermsContent {
  static const String title = 'Conditions d\'utilisation';
  static const String lastUpdated = '28 septembre 2026';

  static const String intro =
      'Bienvenue sur E-learningAI. Les présentes Conditions Générales '
      'd\'Utilisation (« CGU ») régissent votre accès et votre utilisation '
      'de la plateforme E-learningAI, accessible à l\'adresse '
      'elearningai.km, ainsi que de tous les services qui y sont proposés.';

  static const List<LegalSection> sections = [
    LegalSection(
      title: '1. Acceptation des conditions',
      paragraphs: [
        'En créant un compte ou en utilisant la plateforme E-learningAI, '
            'vous acceptez sans réserve les présentes CGU.',
        'Si vous n\'acceptez pas ces conditions, vous devez cesser '
            'immédiatement d\'utiliser nos services.',
        'L\'utilisation de la plateforme est réservée aux personnes âgées '
            'de 13 ans ou plus. Les mineurs doivent obtenir l\'autorisation '
            'préalable d\'un parent ou tuteur légal.',
      ],
    ),
    LegalSection(
      title: '2. Description du service',
      paragraphs: [
        'E-learningAI est une plateforme d\'apprentissage intelligente qui '
            'génère automatiquement des vidéos pédagogiques personnalisées '
            'pour les élèves du collège et du lycée aux Comores.',
        'Les vidéos sont générées à la demande à partir d\'un script stocké '
            'sur nos serveurs, en utilisant des technologies d\'intelligence '
            'artificielle open source.',
      ],
    ),
    LegalSection(
      title: '3. Compte utilisateur',
      paragraphs: [
        'Pour accéder à certaines fonctionnalités, vous devez créer un '
            'compte en fournissant des informations exactes et à jour.',
        'Vous êtes seul responsable de la confidentialité de votre mot de '
            'passe et de toutes les activités effectuées depuis votre compte.',
        'Vous vous engagez à nous informer immédiatement de toute '
            'utilisation non autorisée de votre compte.',
      ],
    ),
    LegalSection(
      title: '4. Utilisation acceptable',
      paragraphs: [
        'Vous vous engagez à utiliser la plateforme de manière loyale et '
            'conforme à la loi. Il est notamment interdit de :',
      ],
      bullets: [
        'Reproduire, distribuer ou revendre le contenu sans autorisation',
        'Contourner les limitations techniques ou les quotas d\'utilisation',
        'Utiliser la plateforme à des fins commerciales sans accord écrit',
        'Publier des contenus illégaux, haineux, diffamatoires ou violents',
        'Tenter de porter atteinte à la sécurité ou à l\'intégrité du service',
      ],
    ),
    LegalSection(
      title: '5. Quota et utilisation équitable',
      paragraphs: [
        'Chaque utilisateur dispose d\'un quota journalier de génération '
            'vidéo, actuellement fixé à 30 minutes par jour.',
        'Ce quota peut évoluer selon les capacités techniques de la '
            'plateforme et sera notifié aux utilisateurs.',
      ],
    ),
    LegalSection(
      title: '6. Propriété intellectuelle',
      paragraphs: [
        'L\'ensemble des éléments de la plateforme (code, interface, '
            'algorithmes, bases de données) est la propriété exclusive '
            'd\'E-learningAI.',
        'Les vidéos générées à votre demande sont mises à votre disposition '
            'pour un usage personnel et éducatif non commercial.',
      ],
    ),
    LegalSection(
      title: '7. Responsabilité',
      paragraphs: [
        'E-learningAI s\'efforce de fournir un service de qualité mais ne '
            'peut garantir l\'exactitude absolue du contenu généré par '
            'l\'intelligence artificielle.',
        'Les vidéos générées sont fournies à titre pédagogique et ne '
            'remplacent pas l\'enseignement officiel.',
        'Nous ne saurions être tenus responsables des dommages indirects '
            'résultant de l\'utilisation de la plateforme.',
      ],
    ),
    LegalSection(
      title: '8. Modification des conditions',
      paragraphs: [
        'Nous nous réservons le droit de modifier les présentes CGU à tout '
            'moment. Les utilisateurs seront informés des changements '
            'importants par notification dans l\'application.',
        'La poursuite de l\'utilisation de la plateforme après modification '
            'vaut acceptation des nouvelles conditions.',
      ],
    ),
    LegalSection(
      title: '9. Droit applicable',
      paragraphs: [
        'Les présentes CGU sont régies par le droit comorien.',
        'Tout litige sera soumis à la compétence exclusive des tribunaux '
            'de Moroni.',
      ],
    ),
  ];

  static const String contact =
      'Pour toute question concernant ces conditions, contactez-nous à '
      'legal@elearningai.km';
}