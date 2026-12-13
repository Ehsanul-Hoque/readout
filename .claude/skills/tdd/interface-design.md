# Interface Design for Testability

Good interfaces make testing natural:

**1. Accept dependencies, don't create them (constructor injection)**

```kotlin
// Testable — inject via constructor (Dagger provides these in production)
class SendMessageUseCase(
    private val chatRepository: ChatRepository,
    private val clock: Clock
)

// Hard to test — creates its own dependencies
class SendMessageUseCase {
    private val chatRepository = ChatRepositoryImpl(MyRetrofit.instance)
}
```

**2. Return results, don't produce hidden side effects**

```kotlin
// Testable — result is observable via return value
suspend fun validateMessage(content: String): ValidationResult

// Hard to test — side effect is invisible to the caller
suspend fun validateAndSendMessage(content: String): Unit {
    if (content.isBlank()) showToast("Empty message") // untestable
}
```

**3. Use sealed classes for outcomes instead of exceptions**

```kotlin
// Testable — caller can pattern-match the result
sealed class SendResult {
    data class Success(val message: Message) : SendResult()
    data class Failure(val error: Throwable) : SendResult()
}

suspend fun sendMessage(content: String): SendResult

// In test:
val result = useCase.sendMessage("Hello")
assertThat(result).isInstanceOf(SendResult.Success::class.java)
```

**4. Expose Flow for observable state, not callbacks**

```kotlin
// Testable with Turbine
interface ChatRepository {
    fun observeMessages(chatId: String): Flow<List<Message>>
}

// Hard to test — callback threading is unpredictable
interface ChatRepository {
    fun observeMessages(chatId: String, callback: (List<Message>) -> Unit)
}
```

**5. Small surface area**

- Fewer methods = fewer tests needed
- Fewer params = simpler test setup
- If a class needs more than 3–4 dependencies injected, it's doing too much — split it
