import 'package:flutter_test/flutter_test.dart';
import 'package:mockito/mockito.dart';
import 'package:guide_scolaire/features/chat/domain/entities/message.dart';
import 'package:guide_scolaire/features/chat/repositories/chat_repository.dart';
import 'package:guide_scolaire/features/chat/presentation/providers/chat_provider.dart';
import 'package:guide_scolaire/features/auth/providers/auth_provider.dart';

class MockChatRepository extends Mock implements ChatRepository {}
class MockAuthProvider extends Mock implements AuthProvider {}

void main() {
  late ChatProvider provider;
  late MockChatRepository mockRepository;
  late MockAuthProvider mockAuthProvider;

  setUp(() async {
    mockRepository = MockChatRepository();
    mockAuthProvider = MockAuthProvider();
    when(mockRepository.getHistory(subjectId: 1, limit: 100))
        .thenAnswer((_) async => <Message>[]);

    provider = ChatProvider(
      chatRepository: mockRepository,
      authProvider: mockAuthProvider,
      subjectId: 1,
    );
    await Future<void>.delayed(Duration.zero);
  });

  test('sendMessage adds the user message and repository response', () async {
    const question = "Qu'est-ce qu'une fraction ?";
    final responseMessage = Message(
      id: '123',
      content: 'Une fraction est une division...',
      isUser: false,
      timestamp: DateTime.now(),
    );
    when(mockRepository.sendMessage(question: question, subjectId: 1))
        .thenAnswer((_) async => responseMessage);

    await provider.sendMessage(question);

    expect(provider.messages.length, 2);
    expect(provider.messages[0].content, question);
    expect(provider.messages[1].content, responseMessage.content);
    expect(provider.isLoading, false);
  });

  test('sendMessage handles repository errors without exposing details', () async {
    const question = "Qu'est-ce qu'une fraction ?";
    when(mockRepository.sendMessage(question: question, subjectId: 1))
        .thenThrow(Exception('Network error'));

    await provider.sendMessage(question);

    expect(provider.messages.length, 2);
    expect(provider.messages[1].isError, true);
    expect(provider.messages[1].content, contains('Veuillez réessayer'));
    expect(provider.error, isNotNull);
    expect(provider.isLoading, false);
  });

  test('clearConversation removes all messages', () async {
    when(mockRepository.sendMessage(question: 'Bonjour', subjectId: 1))
        .thenAnswer((_) async => Message(
              id: '456',
              content: 'Bonjour !',
              isUser: false,
              timestamp: DateTime.now(),
            ));
    await provider.sendMessage('Bonjour');

    provider.clearConversation();

    expect(provider.messages, isEmpty);
  });
}
