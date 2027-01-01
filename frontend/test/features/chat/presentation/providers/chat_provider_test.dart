import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:mockito/mockito.dart';
import 'package:guide_scolaire/features/chat/domain/entities/message.dart';
import 'package:guide_scolaire/features/chat/repositories/chat_repository.dart';
import 'package:guide_scolaire/features/chat/presentation/providers/chat_provider.dart';
import 'package:guide_scolaire/features/auth/providers/auth_provider.dart';

class FakeChatRepository implements ChatRepository {
  Future<List<Message>> Function({required int subjectId, int limit, int offset})?
      onGetHistory;
  Future<Message> Function({required String question, required int subjectId})?
      onSendMessage;

  @override
  Future<List<Message>> getHistory({
    required int subjectId,
    int limit = 100,
    int offset = 0,
  }) async {
    return onGetHistory?.call(
          subjectId: subjectId,
          limit: limit,
          offset: offset,
        ) ??
        <Message>[];
  }

  @override
  Future<Message> sendMessage({
    required String question,
    required int subjectId,
  }) async {
    final handler = onSendMessage;
    if (handler == null) {
      throw StateError('sendMessage handler was not configured');
    }
    return handler(question: question, subjectId: subjectId);
  }

  @override
  Future<Message> requestVideo({
    required String prompt,
    required int subjectId,
  }) async {
    throw UnimplementedError();
  }

  @override
  Future<void> clearHistory({required int subjectId}) async {}
}

class FakeAuthProvider extends Mock implements AuthProvider {}

void main() {
  late ChatProvider provider;
  late FakeChatRepository repository;

  setUp(() async {
    repository = FakeChatRepository();
    provider = ChatProvider(
      chatRepository: repository,
      authProvider: FakeAuthProvider(),
      subjectId: 1,
    );
    await provider.loadHistory();
  });

  test('sendInitialQuestion waits for history and is sent only once', () async {
    final historyCompleter = Completer<List<Message>>();
    var sentMessages = 0;
    repository.onGetHistory = ({required int subjectId, int limit = 100, int offset = 0}) {
      return historyCompleter.future;
    };
    final contextualProvider = ChatProvider(
      chatRepository: repository,
      authProvider: FakeAuthProvider(),
      subjectId: 9,
    );
    repository.onSendMessage = ({required String question, required int subjectId}) async {
      expect(subjectId, 9);
      expect(question, 'Aide-moi avec un indice progressif.');
      sentMessages++;
      return Message(
        id: 'context-answer',
        content: 'Commençons par identifier les données.',
        isUser: false,
        timestamp: DateTime.now(),
      );
    };

    final sending = contextualProvider.sendInitialQuestion(
      'Aide-moi avec un indice progressif.',
    );
    await Future<void>.delayed(Duration.zero);
    expect(sentMessages, 0);

    historyCompleter.complete(<Message>[]);
    await sending;
    await contextualProvider.sendInitialQuestion('Ne pas envoyer une seconde fois.');

    expect(sentMessages, 1);
    expect(contextualProvider.messages.length, 2);
    contextualProvider.dispose();
  });

  test('sendMessage adds the user message and repository response', () async {
    const question = "Qu'est-ce qu'une fraction ?";
    final responseMessage = Message(
      id: '123',
      content: 'Une fraction est une division...',
      isUser: false,
      timestamp: DateTime.now(),
    );
    repository.onSendMessage = ({required String question, required int subjectId}) async {
      expect(subjectId, 1);
      expect(question, "Qu'est-ce qu'une fraction ?");
      return responseMessage;
    };

    await provider.sendMessage(question);

    expect(provider.messages.length, 2);
    expect(provider.messages[0].content, question);
    expect(provider.messages[1].content, responseMessage.content);
    expect(provider.isLoading, false);
  });

  test('sendMessage handles repository errors without exposing details', () async {
    repository.onSendMessage = ({required question, required subjectId}) async {
      throw Exception('Network error');
    };

    await provider.sendMessage("Qu'est-ce qu'une fraction ?");

    expect(provider.messages.length, 2);
    expect(provider.messages[1].isError, true);
    expect(provider.messages[1].content, contains('Veuillez réessayer'));
    expect(provider.error, isNotNull);
    expect(provider.isLoading, false);
  });

  test('clearConversation removes all messages', () async {
    repository.onSendMessage = ({required question, required subjectId}) async {
      return Message(
        id: '456',
        content: 'Bonjour !',
        isUser: false,
        timestamp: DateTime.now(),
      );
    };
    await provider.sendMessage('Bonjour');

    provider.clearConversation();

    expect(provider.messages, isEmpty);
  });
}
