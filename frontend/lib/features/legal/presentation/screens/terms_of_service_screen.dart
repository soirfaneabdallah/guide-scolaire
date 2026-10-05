// lib/features/legal/presentation/screens/terms_of_service_screen.dart

import 'package:flutter/material.dart';

import '../../data/content/terms_content.dart';
import 'legal_page.dart';

class TermsOfServiceScreen extends StatelessWidget {
  const TermsOfServiceScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const LegalPage(
      title: TermsContent.title,
      lastUpdated: TermsContent.lastUpdated,
      intro: TermsContent.intro,
      sections: TermsContent.sections,
      contact: TermsContent.contact,
    );
  }
}