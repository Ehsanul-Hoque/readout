# When to Mock

Mock at **system boundaries** only:

- External APIs (Retrofit services, WebSocket)
- Room DAOs (sometimes — prefer in-memory Room DB)
- Time/randomness
- Android system services (Context, ConnectivityManager, etc.)
- Backend: the ElevenLabs API (use the `FakeElevenLabs` client, or `respx` to test the real `HttpElevenLabs` client's request shape) and R2 (use `DiskStore` on a `tmp_path`)

Don't mock:

- Your own domain classes or models
- Internal collaborators
- Anything you control and can instantiate directly

## Designing for Mockability

At system boundaries, design interfaces that are easy to mock:

**1. Use constructor injection (Dagger 2 pattern)**

Pass external dependencies in rather than creating them internally:

```kotlin
// Easy to mock — dependency comes in via constructor
class ChatRepositoryImpl(
    private val apiService: ChatApiService,
    private val messageDao: MessageDao
) : ChatRepository

// Hard to mock — creates its own dependency
class ChatRepositoryImpl : ChatRepository {
    private val apiService = ChatApiService(retrofit) // untestable
}
```

**2. Depend on interfaces, not concrete classes**

```kotlin
// GOOD: Mock the interface in tests
interface ChatRepository {
    suspend fun sendMessage(chatId: String, content: String): Result<Message>
}

class ChatRepositoryImpl(private val api: ChatApiService) : ChatRepository { ... }

// In test:
val repo = mockk<ChatRepository>()
coEvery { repo.sendMessage(any(), any()) } returns Result.Success(fakeMessage)
```

**3. Prefer specific interfaces over generic fetchers**

Create specific suspend functions or Flow properties per operation instead of one generic dispatcher:

```kotlin
// GOOD: Each function is independently mockable
interface ChatApiService {
    suspend fun getMessages(chatId: String): List<MessageDto>
    suspend fun sendMessage(request: SendMessageRequest): MessageDto
    suspend fun deleteMessage(messageId: String)
}

// BAD: Mocking requires conditional logic inside the mock
interface ApiService {
    suspend fun <T> execute(endpoint: String, params: Map<String, Any>): T
}
```

The specific interface approach means:

- Each mock returns one specific shape
- No conditional logic in test setup
- Easier to see which operations a test exercises
- Full type safety per operation

## MockK Quick Reference

```kotlin
// Create a mock
val dao = mockk<MessageDao>()

// Stub a suspend function
coEvery { dao.getMessages(any()) } returns listOf(fakeMessage)

// Stub a Flow
every { dao.observeMessages(any()) } returns flowOf(listOf(fakeMessage))

// Stub to throw
coEvery { api.sendMessage(any()) } throws IOException("Network error")

// Verify a call was made
coVerify { dao.insertMessage(fakeMessage) }

// Relaxed mock (all methods return defaults, no stubbing needed)
val relaxedMock = mockk<ChatApiService>(relaxed = true)
```
