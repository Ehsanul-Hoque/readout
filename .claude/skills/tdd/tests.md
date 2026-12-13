# Good and Bad Tests

## Good Tests

**Integration-style**: Test through real interfaces, not mocks of internal parts.

```kotlin
// GOOD: Tests observable behavior through the public interface
@Test
fun `user can send message with valid chat`() = runTest {
    val chat = createChat()
    val result = chatRepository.sendMessage(chat.id, "Hello")
    assertThat(result).isInstanceOf(Result.Success::class.java)
}
```

Characteristics:

- Tests behavior users/callers care about
- Uses public API only
- Survives internal refactors
- Describes WHAT, not HOW
- One logical assertion per test

## Bad Tests

**Implementation-detail tests**: Coupled to internal structure.

```kotlin
// BAD: Tests that a specific internal method was called
@Test
fun `sendMessage calls apiService_sendMessage`() = runTest {
    val mockApi = mockk<FadFedApiService>()
    chatRepository.sendMessage(chatId, "Hello")
    verify { mockApi.sendMessage(any()) }
}
```

Red flags:

- Mocking internal collaborators
- Testing private methods
- Asserting on call counts/order
- Test breaks when refactoring without behavior change
- Test name describes HOW not WHAT
- Verifying through external means instead of interface

```kotlin
// BAD: Bypasses interface to verify by querying DB directly
@Test
fun `saveMessage writes to database`() = runTest {
    repository.saveMessage(message)
    val row = db.messageDao().getById(message.id)
    assertThat(row).isNotNull()
}

// GOOD: Verifies through the public interface
@Test
fun `saveMessage makes message retrievable`() = runTest {
    repository.saveMessage(message)
    val retrieved = repository.getMessage(message.id)
    assertThat(retrieved?.content).isEqualTo(message.content)
}
```

## Test Setup

Use JUnit4 with MockK and `kotlinx-coroutines-test` for suspend functions:

```kotlin
@RunWith(JUnit4::class)
class ChatRepositoryTest {

    // Use relaxed = true to avoid stubbing every method
    private val apiService = mockk<ChatApiService>(relaxed = true)
    private val repository = ChatRepositoryImpl(apiService)

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `sendMessage returns success on valid input`() = runTest {
        coEvery { apiService.sendMessage(any()) } returns mockResponse

        val result = repository.sendMessage(chatId, "Hello")

        assertThat(result).isInstanceOf(Result.Success::class.java)
    }
}
```

For Flow emissions, use [Turbine](https://github.com/cashapp/turbine):

```kotlin
@Test
fun `messages flow emits new message after send`() = runTest {
    repository.messages(chatId).test {
        repository.sendMessage(chatId, "Hello")
        val item = awaitItem()
        assertThat(item.content).isEqualTo("Hello")
        cancelAndIgnoreRemainingEvents()
    }
}
```

## Python backend (`backend/`)

Use pytest with `pytest-asyncio`. Test through the HTTP API with httpx `AsyncClient` on the ASGI app, so tests exercise routing, validation and streaming exactly as a client sees them:

```python
@pytest.fixture
async def client(tmp_path):
    app = create_app(store=DiskStore(tmp_path), eleven=FakeElevenLabs())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

async def test_second_fetch_of_a_chunk_is_a_cache_hit(client):
    manifest = (await client.post("/v1/documents", json={"text": "Hello there.", "voice_id": "brian"},
                                  headers={"X-ElevenLabs-Key": "test"})).json()
    url = manifest["chunks"][0]["url"]

    first = await client.get(url, headers={"X-ElevenLabs-Key": "test"})
    second = await client.get(url)

    assert first.headers["X-Readout-Cache"] == "miss"
    assert second.headers["X-Readout-Cache"] == "hit"
    assert second.content == first.content
```

Pure logic (text-prep rules, chunking, cache key) gets table-driven tests with `@pytest.mark.parametrize`, one row per case, so a reviewer can read the rules from the test table.
