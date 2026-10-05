// lib/features/legal/presentation/screens/privacy_policy_screen.dart

import 'package:flutter/material.dart';

import '../../data/content/privacy_content.dart';
import 'legal_page.dart';

class PrivacyPolicyScreen extends StatelessWidget {
  const PrivacyPolicyScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const LegalPage(
      title: PrivacyContent.title,
      lastUpdated: PrivacyContent.lastUpdated,
      intro: PrivacyContent.intro,
      sections: PrivacyContent.sections,
      contact: PrivacyContent.contact,
    );
  }
}