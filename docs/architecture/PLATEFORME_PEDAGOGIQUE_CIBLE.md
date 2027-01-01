# Architecture cible — Guide Scolaire

Version de travail : 2 janvier 2027  
Statut : architecture cible et état d'implémentation de la branche `refactor/pedagogical-platform-2027-01`.

## 1. Finalité du produit

Guide Scolaire doit aider un élève à apprendre, s'entraîner, comprendre ses erreurs et progresser. Une bibliothèque de vidéos et un chatbot ne constituent pas, à eux seuls, une plateforme d'enseignement.

Le produit doit organiser une boucle pédagogique vérifiable :

1. déterminer le niveau et la notion travaillée ;
2. présenter un cours ou une ressource validée ;
3. vérifier les prérequis ;
4. proposer une activité adaptée ;
5. recueillir la réponse de l'élève ;
6. fournir un retour proportionné au type de réponse ;
7. enregistrer la progression ;
8. proposer une remédiation ou une activité suivante.

L'IA accompagne ce processus. Elle ne remplace ni le programme scolaire, ni le jugement d'un enseignant, ni une source pédagogique vérifiée.

## 2. Architecture d'exécution

Le choix retenu est un **monolithe modulaire pour le domaine scolaire**, accompagné de services spécialisés pour les tâches lourdes.

- **Flutter Web** : interface élève, enseignant et administration.
- **Backend FastAPI** : authentification, autorisations, données scolaires, contenus, exercices, tentatives, suivi, bibliothèque et point d'entrée unique vers l'IA.
- **PostgreSQL en production** : source de vérité pour les comptes, contenus, publications, évaluations et traces d'apprentissage. SQLite reste un mode de développement/test, pas une base de production multi-utilisateur.
- **Service IA privé** : fournisseur LLM interchangeable (Ollama ou fournisseur compatible), génération de scripts et fonctions de tutorat. Il ne doit pas être appelé directement depuis le navigateur.
- **Workers persistants** : vidéo, audio, export PDF et tâches coûteuses. Un résultat n'est visible comme prêt qu'après validation de son artefact final.
- **Stockage de fichiers privé** : médias et documents servis via des routes autorisées, sans exposer les chemins physiques.

Il n'est pas nécessaire de découper immédiatement chaque domaine en microservice. Les frontières doivent d'abord être claires dans le code et les schémas de données.

## 3. Modules métier

| Module | Responsabilité | Source de vérité |
|---|---|---|
| Identité et rôles | comptes, sessions, autorisations | utilisateurs et jetons du backend |
| Référentiel scolaire | matières, niveaux, chapitres, objectifs | référentiel versionné |
| Contenus | cours, ressources, vidéos et documents | contenus persistés et publiés |
| Exercices | consignes, choix, corrigés, indices | exercices créés par les enseignants |
| Évaluations | tentatives, notes, corrections humaines | historique immuable des tentatives |
| Progression | acquis par notion, difficultés, remédiation | événements d'apprentissage |
| Tuteur IA | explication, indices, dialogue contextualisé | modèle + contexte explicitement autorisé |
| Sources pédagogiques | documents officiels et ressources approuvées | corpus identifié, daté et versionné |
| Exploitation | tâches, logs, santé, stockage | métriques et journaux techniques |

Les prochaines entités scolaires à introduire sont notamment les établissements, classes, inscriptions, unités de cours, objectifs et prérequis. Elles ne doivent pas être simulées par de simples chaînes de texte.

## 4. Rôles et autorisations

- **Élève** : consulte le contenu publié, réalise les exercices qui lui sont accessibles, consulte ses propres tentatives et sa progression.
- **Enseignant** : prépare des contenus et exercices en brouillon, vérifie les réponses, corrige les travaux rédigés et publie les ressources.
- **Administrateur** : gère les comptes, les référentiels et les autorisations institutionnelles.

Le rôle ne doit jamais être accordé par un champ libre dans une inscription publique. Toute opération d'écriture doit vérifier le rôle côté backend ; masquer un bouton dans Flutter n'est pas une mesure de sécurité.

## 5. Cycle de vie des contenus

Tout contenu pédagogique suit le cycle :

`draft → reviewed → published → archived`

Une génération IA est un **brouillon**. Elle ne devient jamais automatiquement une ressource officielle ou un corrigé de référence. La publication requiert une vérification humaine portant au minimum sur :

- la conformité au niveau et à la progression enseignée ;
- l'exactitude du raisonnement et du corrigé ;
- la qualité du français ou de la langue d'enseignement ;
- l'absence de source ou de donnée inventée ;
- l'adéquation de la difficulté et des prérequis ;
- l'accessibilité de l'énoncé et des médias.

Une correction générée doit être relue avant d'être présentée comme officielle.

## 6. Contrat pédagogique du tuteur IA

Le tuteur doit recevoir, lorsque ces informations existent et sont autorisées : le niveau scolaire, la matière, le chapitre, les objectifs, le texte du cours validé, la question de l'élève et un contexte de dialogue borné.

Il doit :

- expliquer les notions avec un vocabulaire adapté au niveau ;
- privilégier les indices progressifs et les questions guidées ;
- montrer les étapes d'un raisonnement, pas uniquement le résultat ;
- signaler explicitement les incertitudes ;
- distinguer un fait du programme, une hypothèse et un exemple ;
- ne jamais inventer une citation, une source ou un contenu prétendument officiel ;
- éviter de noter automatiquement les réponses ouvertes sans barème validé.

### RAG et sources

La recherche documentaire ne doit être activée que lorsqu'un corpus réel est importé, identifié, dédoublonné, découpé, indexé et soumis à des contrôles de droits. Chaque source doit garder son titre, son organisme, sa date, sa version, sa page ou section et son URL ou identifiant de document.

En l'absence de source pertinente, le tuteur doit répondre sans prétendre citer le programme officiel. La route RAG actuelle reste volontairement indisponible tant qu'un tel corpus n'est pas opérationnel : c'est plus fiable qu'un faux RAG.

## 7. Évaluation et progression

Les réponses à correction objective (QCM, valeur numérique, réponse courte configurée) peuvent recevoir une correction déterministe, documentée et testée.

Les réponses rédigées sont stockées comme tentatives en attente de revue. L'enseignant attribue la note et son appréciation. Une IA peut aider à proposer des pistes, mais l'appréciation officielle reste traçable et révisable par l'enseignant.

Une progression fiable doit évoluer au-delà du seul visionnage des vidéos. À terme, elle doit agréger les tentatives par objectif et chapitre, les acquis démontrés, les erreurs fréquentes, les travaux à corriger et la dernière activité. Un taux de complétion global ne doit pas être présenté comme une mesure de maîtrise.

## 8. API et sécurité

- Toutes les opérations élève sont authentifiées.
- Les listes d'exercices ne renvoient que les ressources publiées.
- Les brouillons ne sont visibles que par leur créateur et les administrateurs.
- Les clés de correction ne sont jamais renvoyées dans les réponses de consultation.
- Les tentatives sont historisées et protégées contre le rejeu d'une même soumission grâce à une clé idempotente.
- Le service IA est privé, sans CORS navigateur permissif, et exige un secret interne transmis par le backend.
- Les clés, jetons, réponses personnelles et secrets ne doivent pas être écrits dans les logs.
- Les uploads sont validés en taille et en type, et les documents privés sont servis via des routes autorisées.
- Les modifications de schéma sont versionnées par Alembic ; les migrations de données d'élèves ne doivent pas être annulées par une suppression destructive.

## 9. Fiabilité et exploitation

Chaque service doit distinguer :

- **liveness** : le processus est vivant ;
- **readiness** : ses dépendances nécessaires sont disponibles ;
- **état d'une tâche** : en attente, en cours, prête, en échec ou annulée.

Une tâche vidéo ou audio n'est prête qu'après écriture et vérification du fichier final. La consultation d'un média existant est une lecture simple ; elle ne déclenche jamais une nouvelle génération IA.

Les erreurs retournées à l'élève sont compréhensibles. Les détails techniques restent dans les logs internes, avec un identifiant de corrélation. Les workers doivent pouvoir reprendre après redémarrage et ne doivent pas marquer comme terminé un artefact absent ou vide.

## 10. État de cette refonte

### Mis en place dans cette branche

- modèles persistants d'exercices et de tentatives ;
- API d'exercices authentifiée, pagination et filtrage ;
- brouillons enseignants et publication explicite ;
- correction objective déterministe pour QCM, valeurs numériques et réponses courtes ;
- conservation des réponses ouvertes pour revue humaine ;
- file d'attente API des réponses à corriger et route de correction enseignant ;
- statistiques de tentatives calculées depuis les enregistrements serveur ;
- remplacement du jeu d'exercices fictifs Flutter par l'API ;
- écran de réponse avec retour de correction ;
- accès contextualisé au tuteur IA depuis un exercice, avec envoi automatique après chargement de l'historique ;
- espace enseignant Flutter pour créer des brouillons, publier après confirmation et corriger les réponses rédigées ;
- commande opérateur locale pour attribuer un rôle enseignant ou administrateur à un compte existant, sans route publique de promotion ;
- tests CI du barème déterministe, de l'authentification interne IA et des garde-fous de prompts ;
- authentification interne des routes de tutorat, script, TTS et miniatures ;
- suppression du CORS permissif du service IA ;
- sonde `/ready` qui vérifie le secret interne et la disponibilité du modèle.

### À construire avant de considérer la plateforme scolaire complète

1. Gestion complète des brouillons enseignants déjà enregistrés : liste, reprise, modification, versionnement et archivage.
2. Vraies entités de cours/leçons, objectifs, prérequis, chapitres et séquences.
3. Référentiel des programmes comoriens avec documents officiels versionnés et validation des enseignants.
4. Gestion des établissements, classes et inscriptions.
5. Progression par compétence et objectif, avec diagnostic et remédiation.
6. Corpus RAG réel, traçabilité des sources et tests anti-hallucination.
7. Tests d'intégration backend–IA–Flutter, migrations sur base existante et parcours navigateur réel.
8. Déploiement production séparant API, workers, base, stockage privé et renderer isolé.

Cette liste est intentionnelle : aucun programme national, établissement, cours ou source officielle n'est déclaré intégré tant que les documents correspondants n'ont pas été fournis et vérifiés.
