# Architecture cible — Guide Scolaire

Date: 2026-12-31
Statut: proposition d'architecture et plan de migration
Périmètre: backend FastAPI, service IA, agent pédagogique, génération et diffusion vidéo.

## 1. Décision d'architecture

Guide Scolaire doit évoluer vers un **monolithe modulaire avec des workers asynchrones**, et non vers une collection de microservices prématurée.

Décisions principales:

1. FastAPI reste la porte d'entrée HTTP et ne réalise pas les traitements longs.
2. PostgreSQL devient la source de vérité pour les utilisateurs, conversations, sessions d'agent, jobs vidéo, quotas et événements.
3. Redis sert de broker de tâches, de cache et de stockage partagé pour les limites de débit.
4. Un worker dédié exécute les générations vidéo. Les traitements longs ne sont plus lancés dans des threads daemon ni dans les requêtes HTTP.
5. Le stockage média est séparé de la base de données. En production, utiliser un stockage objet privé compatible S3; le stockage local reste possible en développement.
6. LangGraph orchestre les processus pédagogiques agentiques qui ont un état et plusieurs étapes. LangChain fournit, si nécessaire, les intégrations LLM, prompts, sorties structurées et retrievers. Ils ne sont pas deux solutions concurrentes.
7. La génération vidéo est un workflow métier déterministe, distinct de l'agent conversationnel. LangGraph ne doit pas piloter FFmpeg, les rendus Manim ni les longues tâches média.

## 2. Constats sur l'implémentation actuelle

### 2.1 Génération vidéo

Dans `backend/app/api/v1/routes/videos.py`:

- `POST /videos/generate` crée un `VideoJob`, puis démarre un thread daemon. Le travail peut être perdu lors d'un redémarrage ou d'un arrêt du processus.
- Le worker crée son propre event loop avec `asyncio.run`. Le mécanisme n'est pas une file de tâches durable et ne coordonne pas plusieurs instances du backend.
- Le job est marqué `READY` après la création du `VideoScript`, alors que le MP4 n'a pas encore été rendu.
- Le rendu MP4 est déclenché à la première requête `GET /{script_id}/stream`. Une requête de lecture peut donc déclencher une opération coûteuse et longue.
- Deux requêtes simultanées peuvent lancer deux rendus du même script.
- Le cache est local au processus/à la machine et son nettoyage est lancé dans le lifespan de chaque instance.
- L'annulation change le statut en base mais n'interrompt pas réellement le thread, l'appel IA ou FFmpeg déjà en cours.
- Le quota est contrôlé puis consommé séparément; deux demandes simultanées peuvent passer le contrôle avant que l'usage soit comptabilisé.
- La langue de la requête n'est pas propagée explicitement au job dans le chemin inspecté.
- Le nombre de scènes est fixé à quatre dans le worker, sans tenir compte de la durée et du plan pédagogique.
- Des erreurs externes sont converties en `None`, ce qui perd une partie des informations nécessaires aux retries et au diagnostic.

Dans `backend/app/services/video/stream_renderer.py`:

- Le montage des scènes, la synthèse vocale, le rendu Manim et FFmpeg sont regroupés dans un même service.
- Le rendu exécute des processus externes. Le code Manim provenant d'un modèle doit être traité comme du code non fiable et exécuté dans un environnement isolé.
- Les fichiers temporaires et le cache ne sont pas un stockage durable partagé entre workers.

### 2.2 Agent et chat

Dans `backend/app/api/v1/routes/chat.py`, `backend/app/agent/orchestrator/agent_orchestrator.py` et `backend/app/agent/graph/`:

- `should_use_agent` retourne actuellement `True` dans son chemin par défaut. En pratique, le chemin « simple LLM » n'est donc pas un véritable chemin par défaut.
- Le contexte transmis par le chat à l'orchestrateur n'est pas passé à `agent_graph.execute`; le graphe initialise son contexte à `{}`.
- Le nœud RAG renvoie des exemples simulés et non une recherche documentaire réelle. Ces résultats ne doivent jamais être présentés comme des sources vérifiées.
- La décision du modèle est analysée à partir d'un JSON extrait par expression régulière; les sorties structurées et la validation stricte manquent.
- L'action `clarify` est décrite dans le prompt mais n'a pas de route dédiée dans le graphe.
- Le graphe n'a pas de checkpointer configuré. L'état et les sessions sont conservés en mémoire dans le processus.
- L'orchestrateur conserve aussi les sessions dans un dictionnaire local. Le suivi d'exécution écrit des fichiers JSON locaux et synchrones.
- L'agent retourne parfois les détails d'une exception dans sa réponse interne. Les erreurs doivent être normalisées avant exposition au client.

### 2.3 Frontières actuelles

- Les routes HTTP contiennent encore de la logique de génération et de coordination.
- Le backend communique avec un service IA via des clients HTTP, mais les responsabilités entre backend et service IA doivent être formalisées par des contrats versionnés.
- Le statut « script prêt » et le statut « média prêt à lire » sont confondus.
- Les jobs, événements, quotas et fichiers ne disposent pas encore d'un cycle de vie cohérent et durable.

## 3. Architecture cible

```mermaid
flowchart TB
    UI[Flutter application] --> API[FastAPI API]
    API --> AUTH[Authentication and authorization]
    API --> APP[Application use cases]
    APP --> DB[(PostgreSQL)]
    APP --> REDIS[(Redis broker and cache)]
    APP --> OUTBOX[Transactional outbox]
    OUTBOX --> QUEUE[Task queue]
    QUEUE --> VW[Video workers]
    QUEUE --> AW[Agent workers]
    VW --> IA[IA service adapters]
    AW --> LG[LangGraph workflows]
    LG --> LLM[LLM provider adapter]
    LG --> RET[Retrieval and approved tools]
    VW --> MANIM[Isolated Manim renderer]
    VW --> TTS[TTS adapter]
    VW --> FFMPEG[FFmpeg assembler]
    VW --> STORE[(Private object storage)]
    API --> STORE
    API --> EVENTS[Job status and event API]
    EVENTS --> UI
```

### 3.1 Couches du backend

- **API**: validation HTTP, authentification, autorisation, pagination et codes de réponse. Aucune orchestration de tâches longues.
- **Application**: cas d'usage explicites, par exemple `SubmitVideoGeneration`, `GetVideoJob`, `CancelVideoJob`, `AskTutor`.
- **Domain**: états, transitions, quotas, règles de visibilité, contrats de génération.
- **Infrastructure**: SQLAlchemy, Redis, broker, stockage objet, clients HTTP IA, LangGraph, Manim et FFmpeg.
- **Workers**: consommateurs indépendants des tâches longues. Ils réutilisent les mêmes cas d'usage et règles métier que l'API.

Les routes ne doivent pas importer directement les implémentations Manim, FFmpeg ou les graphes d'agent.

## 4. Décision LangChain / LangGraph

### LangGraph: oui, pour l'agent pédagogique

À utiliser pour les tâches réellement multi-étapes, avec état explicite et décisions conditionnelles:

1. classifier l'intention et vérifier si une clarification est nécessaire;
2. construire le contexte autorisé de l'élève;
3. rechercher dans les contenus pédagogiques réellement indexés;
4. produire une réponse structurée avec références internes;
5. vérifier la cohérence et adapter l'explication au niveau;
6. terminer ou demander une clarification.

Le graphe doit être borné par un nombre d'étapes, un timeout, un budget de tokens et une liste d'outils autorisés. Un checkpointer PostgreSQL doit permettre la reprise et la persistance. Les outils ont des schémas validés et des permissions explicites.

### LangChain: uniquement comme couche d'intégration

Utiliser les composants LangChain lorsque leur valeur est réelle: adaptateurs de modèles, prompts réutilisables, structured output, retrievers ou outils compatibles. Ne pas créer une seconde orchestration concurrente à LangGraph.

Le code métier ne doit pas dépendre directement des objets internes de LangChain. Définir des interfaces propres (`LLMClient`, `StructuredGenerator`, `KnowledgeRetriever`) et les implémenter avec un adaptateur.

### Chat simple: sans agent

Le chemin courant doit être un appel direct au service IA pour les demandes simples. Le choix entre réponse directe et workflow agentique doit venir d'une classification d'intention explicite et testée, pas d'une longue liste de mots-clés dont le défaut déclenche l'agent.

### Génération vidéo: pas un agent autonome

La génération vidéo suit un pipeline déterministe piloté par le worker. Le modèle génère des données structurées (plan, scènes, narration et instructions de rendu), mais ne choisit pas librement des outils ou des commandes système. LangGraph ne sera ajouté à cette partie que si une vraie décision adaptative justifie un graphe; le rendu reste un job isolé et contrôlé.

## 5. Pipeline vidéo cible

### Étape A — Soumission

1. Authentifier l'utilisateur et vérifier ses droits sur la matière et le niveau.
2. Valider la langue, la durée, la taille du prompt et les limites métier.
3. Vérifier et réserver le quota dans une transaction PostgreSQL, avec verrouillage de la ligne ou mise à jour conditionnelle.
4. Exiger une clé d'idempotence afin qu'un double clic ou un retry HTTP ne crée pas plusieurs générations.
5. Créer `VideoJob` avec statut `QUEUED`, version du pipeline et paramètres immuables.
6. Insérer un événement outbox dans la même transaction.
7. Un dispatcher publie l'événement dans Redis; un worker le consomme.
8. Répondre immédiatement avec `job_id` et une URL de suivi.

### Étape B — Planification et script

1. Construire un brief pédagogique à partir du sujet, du niveau, de la langue et de la durée.
2. Appeler le service IA via un adaptateur avec timeout, limites et identifiant de corrélation.
3. Exiger une sortie JSON conforme à un schéma versionné: titre, objectifs, scènes ordonnées, narration, durée, type visuel et paramètres de rendu autorisés.
4. Valider les durées cumulées, le nombre de scènes, les champs obligatoires et les contenus dangereux ou hors sujet.
5. Enregistrer une version immuable du script.
6. En cas d'échec de validation, demander une correction limitée puis échouer proprement.

### Étape C — Production média

1. Générer les pistes de narration avec un adaptateur TTS.
2. Rendre chaque scène dans un conteneur isolé et non privilégié.
3. Interdire le réseau sortant du renderer; limiter CPU, mémoire, disque, durée et taille des fichiers.
4. N'exposer aucun secret ni répertoire de l'application au code Manim généré.
5. Vérifier le type réel, la durée, la résolution, les codecs et la taille des fichiers produits.
6. Assembler les scènes avec FFmpeg dans une étape distincte.
7. Vérifier le MP4 final, calculer son checksum et le transférer vers le stockage objet privé.
8. Générer la miniature comme étape indépendante, non bloquante pour le MP4 si la politique produit le permet.

### Étape D — Publication

- Passer le job à `READY` uniquement lorsque le MP4 final a été validé et durablement stocké.
- Enregistrer `asset_key`, taille, durée, checksum, codecs et version du renderer.
- La route de streaming ne fait que vérifier l'accès et servir le fichier avec prise en charge HTTP Range. Elle ne déclenche jamais de génération.
- Le client suit le job via polling borné au départ; SSE pourra être ajouté ensuite.

### États de job recommandés

`QUEUED → PLANNING → SCRIPT_VALIDATING → SCRIPT_READY → RENDERING → SYNTHESIZING → ASSEMBLING → PUBLISHING → READY`

États terminaux alternatifs: `FAILED`, `CANCELLED`.

Chaque transition est validée et horodatée. Le pourcentage est calculé depuis des étapes réelles; ne jamais annoncer 100% avant la publication.

## 6. Fiabilité et cohérence

- **Queue durable**: workers séparés, acknowledgements après traitement, retries avec backoff exponentiel et jitter.
- **Idempotence**: clé unique par demande; chaque étape possède une clé de sortie stable.
- **Outbox**: évite de créer un job en base sans publier la tâche correspondante.
- **Leasing et heartbeat**: un job bloqué peut être repris après expiration du lease.
- **Cancellation**: drapeau en base vérifié entre les étapes; processus enfants terminés explicitement.
- **Retry ciblé**: ne pas régénérer le script si seule la miniature a échoué.
- **Quota**: réserver à la soumission, consommer à la règle métier décidée, rembourser automatiquement les échecs éligibles via un ledger auditable.
- **Concurrence**: limite par utilisateur et limite globale de rendus; verrou distribué par job.
- **Observabilité**: correlation_id, job_id, user_id interne, étape, durée, modèle, tokens/coût et erreur normalisée. Ne jamais journaliser les prompts privés complets, tokens ou secrets.
- **Transactions**: sessions SQL courtes; aucune session DB gardée ouverte pendant un appel LLM, TTS ou FFmpeg.
- **Migrations**: Alembic pour faire évoluer le schéma; éviter `Base.metadata.create_all` comme mécanisme de migration en production.

## 7. Modèle de données à faire évoluer

- `video_jobs`: propriétaire, paramètres de génération, statut, étape, progression, idempotency_key, lease, tentatives, erreurs normalisées, timestamps.
- `video_scripts`: script versionné et immuable après validation.
- `video_assets`: fichier final et métadonnées média; stockage séparé du script.
- `video_job_events`: historique append-only des transitions et étapes.
- `quota_ledger`: réservations, consommations et remboursements.
- `agent_threads` / checkpointer LangGraph: état durable et propriété utilisateur.
- `agent_runs`: statut, durée, modèle, coût, erreurs et traces expurgées.

## 8. Plan de migration sans régression

### Phase 1 — Contrats et tests (priorité immédiate)
- Documenter les contrats API actuels et le contrat du service IA.
- Ajouter tests de transition de statut, quotas concurrents, double soumission, annulation, accès aux vidéos et erreurs du service IA.
- Corriger le routage du chat: chemin simple réel; agent seulement quand l'intention le justifie.
- Corriger le passage du contexte au graphe et supprimer le RAG simulé ou le désactiver explicitement.

### Phase 2 — Rendre les jobs durables
- Introduire Redis + worker et l'outbox.
- Remplacer les threads daemon par des tâches persistantes.
- Ajouter idempotence, réservation du quota, heartbeat, retry et cancellation.
- Garder temporairement les mêmes endpoints pour ne pas casser Flutter.

### Phase 3 — Rendre la vidéo réellement prête avant publication
- Séparer génération de script, rendu, assemblage et publication.
- Déplacer le rendu hors de la route de streaming.
- Stocker les MP4 de manière durable et privée.
- Exécuter Manim dans un sandbox strict.

### Phase 4 — Fiabiliser l'agent
- Définir un graphe petit, explicite et borné.
- Ajouter checkpointer PostgreSQL et outils validés.
- Remplacer le suivi JSON local par des tables persistantes.
- Séparer le LLM simple de l'agent et ajouter des tests de routage.

### Phase 5 — Production
- Ajouter métriques, alertes, traces, sauvegardes et tests de charge.
- Tester plusieurs workers et redémarrages au milieu de jobs.
- Définir les limites de coût, quotas, rétention et politique de purge.

## 9. Critères d'acceptation avant mise en production

- Un redémarrage du backend n'efface ni ne perd les jobs en cours.
- Une même clé d'idempotence ne crée jamais deux jobs ni deux réservations.
- Un job ne devient `READY` qu'après vérification du MP4 dans le stockage durable.
- Deux lectures simultanées ne déclenchent aucun rendu.
- Un utilisateur ne peut ni lire ni annuler le job ou le média d'un autre.
- Une annulation arrête les étapes suivantes et termine les processus enfants.
- Les rendus Manim ne peuvent pas accéder au système hôte ni au réseau.
- Les quotas restent exacts sous requêtes concurrentes et les remboursements sont traçables.
- Le chat simple n'exécute pas le graphe; les tâches agentiques ont une limite de coût et d'étapes.
- Le RAG ne retourne que des documents réellement récupérés et traçables.
- Les tests couvrent les pannes IA, TTS, renderer, FFmpeg, Redis, stockage et PostgreSQL.

## 10. Hors périmètre de la première migration

Ne pas introduire immédiatement Kubernetes, un grand nombre de microservices, un système multi-agent, ni une architecture événementielle complexe. Le monolithe modulaire, PostgreSQL, Redis, un worker vidéo et un worker agentique suffisent pour obtenir une base robuste et évolutive.
