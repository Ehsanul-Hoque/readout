package dev.ehsanfahad.readout.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.util.Base64
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

class KeyVaultTest {
    private val key = softwareKey()
    private val apiKey = "sk_0123456789abcdef0123456789abcdef"

    @Test
    fun storedKeyReadsBackUnchanged() {
        assertEquals(apiKey, KeyVault.decrypt(key, KeyVault.encrypt(key, apiKey)))
    }

    @Test
    fun storedFormDoesNotContainTheKey() {
        val sealed = KeyVault.encrypt(key, apiKey)
        assertFalse(sealed.contains(apiKey))
        assertFalse(String(Base64.getDecoder().decode(sealed)).contains(apiKey))
    }

    @Test
    fun eachEncryptionUsesAFreshIv() {
        assertNotEquals(KeyVault.encrypt(key, apiKey), KeyVault.encrypt(key, apiKey))
    }

    @Test
    fun alteredCiphertextReadsAsNoKey() {
        val bytes = Base64.getDecoder().decode(KeyVault.encrypt(key, apiKey))
        bytes[bytes.size - 1] = (bytes[bytes.size - 1].toInt() xor 1).toByte()
        assertNull(KeyVault.decrypt(key, Base64.getEncoder().encodeToString(bytes)))
    }

    @Test
    fun anotherKeyOrGarbageReadsAsNoKey() {
        assertNull(KeyVault.decrypt(softwareKey(), KeyVault.encrypt(key, apiKey)))
        assertNull(KeyVault.decrypt(key, "not base64!"))
        assertNull(KeyVault.decrypt(key, "AAAA"))
    }

    private fun softwareKey(): SecretKey = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
}
