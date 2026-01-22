"""Tests for IPC authentication and encryption."""

import pytest
import time
import json
from core.ipc_authentication import (
    CommandAuthenticator, APIKeyAuthenticator, CommandAuthorizationManager,
    AuthenticationMethod, CommandSignature, AuthContext
)
from core.ipc_encryption import (
    MessageEncryptor, FernetEncryptor, EncryptedMessage, EncryptionConfig,
    EncryptionMethod, EncryptionKeyDerivation
)


# ============================ AUTHENTICATION TESTS ============================

class TestCommandAuthenticator:
    """Test HMAC-SHA256 command authentication."""
    
    @pytest.fixture
    def authenticator(self):
        """Create authenticator with test secrets."""
        secrets = {
            "agent_1": "secret_key_1",
            "agent_2": "secret_key_2"
        }
        return CommandAuthenticator(secrets)
    
    def test_generate_signature(self, authenticator):
        """Test signature generation."""
        sig = authenticator.generate_signature("agent_1", "test_command")
        
        assert sig.command_id == "test_command"[:20]
        assert len(sig.signature) == 64  # SHA256 hex
        assert len(sig.nonce) == 16
        assert sig.timestamp > 0
    
    def test_verify_valid_signature(self, authenticator):
        """Test valid signature verification."""
        command_data = "execute_plugin"
        sig = authenticator.generate_signature("agent_1", command_data)
        
        is_valid = authenticator.verify_signature("agent_1", command_data, sig)
        assert is_valid
    
    def test_verify_expired_signature(self, authenticator):
        """Test expired signature rejection."""
        sig = authenticator.generate_signature("agent_1", "command")
        sig.timestamp = time.time() - 400  # 400 seconds old
        
        is_valid = authenticator.verify_signature("agent_1", "command", sig)
        assert not is_valid
    
    def test_verify_replay_attack(self, authenticator):
        """Test replay attack prevention."""
        command_data = "execute"
        sig = authenticator.generate_signature("agent_1", command_data)
        
        # First verification succeeds
        assert authenticator.verify_signature("agent_1", command_data, sig)
        
        # Second with same nonce fails (replay)
        assert not authenticator.verify_signature("agent_1", command_data, sig)
    
    def test_authenticate_command(self, authenticator):
        """Test full command authentication."""
        command = {"type": "execute", "plugin": "test"}
        sig = authenticator.generate_signature("agent_1", json.dumps(command, sort_keys=True))
        
        context = authenticator.authenticate_command("agent_1", command, sig)
        
        assert context.authenticated
        assert context.agent_id == "agent_1"
        assert context.method == AuthenticationMethod.HMAC_SHA256


class TestAPIKeyAuthenticator:
    """Test API key authentication."""
    
    @pytest.fixture
    def authenticator(self):
        """Create API key authenticator."""
        valid_keys = {
            "key_admin_123": ["admin_all", "execute_plugins"],
            "key_user_456": ["query_state", "view_logs"]
        }
        return APIKeyAuthenticator(valid_keys)
    
    def test_valid_api_key(self, authenticator):
        """Test valid API key authentication."""
        context = authenticator.authenticate("key_admin_123")
        
        assert context.authenticated
        assert "admin_all" in context.permissions
        assert "execute_plugins" in context.permissions
    
    def test_invalid_api_key(self, authenticator):
        """Test invalid API key rejection."""
        context = authenticator.authenticate("invalid_key")
        
        assert not context.authenticated
        assert len(context.permissions) == 0


class TestCommandAuthorizationManager:
    """Test command authorization."""
    
    def test_check_execute_permission(self):
        """Test execute command permission."""
        manager = CommandAuthorizationManager()
        context = AuthContext(
            agent_id="agent_1",
            method=AuthenticationMethod.HMAC_SHA256,
            authenticated=True,
            permissions=["execute_plugins"]
        )
        
        has_perm = manager.check_permission(context, "execute")
        assert has_perm
    
    def test_deny_without_authentication(self):
        """Test permission denied without authentication."""
        manager = CommandAuthorizationManager()
        context = AuthContext(
            agent_id="agent_1",
            method=AuthenticationMethod.HMAC_SHA256,
            authenticated=False,
            permissions=["execute_plugins"]
        )
        
        has_perm = manager.check_permission(context, "execute")
        assert not has_perm
    
    def test_authorize_command(self):
        """Test full command authorization."""
        manager = CommandAuthorizationManager()
        context = AuthContext(
            agent_id="agent_1",
            method=AuthenticationMethod.HMAC_SHA256,
            authenticated=True,
            permissions=["execute_plugins", "manage_system"]
        )
        command = {"type": "execute", "action": "run_plugin"}
        
        authorized = manager.authorize_command(context, command)
        assert authorized


# ============================ ENCRYPTION TESTS ================================

class TestFernetEncryptor:
    """Test Fernet symmetric encryption."""
    
    def test_generate_key(self):
        """Test key generation."""
        key1 = FernetEncryptor.generate_key()
        key2 = FernetEncryptor.generate_key()
        
        assert key1 != key2
        assert len(key1) > 0
    
    def test_encrypt_decrypt(self):
        """Test encrypt/decrypt roundtrip."""
        encryptor = FernetEncryptor()
        data = {"message": "hello", "value": 42}
        
        encrypted = encryptor.encrypt(data)
        decrypted = encryptor.decrypt(encrypted)
        
        assert decrypted == data
        assert encrypted.method == EncryptionMethod.FERNET
    
    def test_decrypt_wrong_key(self):
        """Test decryption with wrong key fails."""
        key1 = FernetEncryptor.generate_key()
        key2 = FernetEncryptor.generate_key()
        
        enc1 = FernetEncryptor(key1)
        enc2 = FernetEncryptor(key2)
        
        data = {"secret": "data"}
        encrypted = enc1.encrypt(data)
        
        with pytest.raises(Exception):
            enc2.decrypt(encrypted)


class TestEncryptionKeyDerivation:
    """Test key derivation from passwords."""
    
    def test_derive_key_pbkdf2(self):
        """Test PBKDF2 key derivation."""
        key, salt = EncryptionKeyDerivation.derive_key_pbkdf2("password123")
        
        assert len(key) > 0
        assert len(salt) > 0
    
    def test_restore_derived_key(self):
        """Test key restoration from password and salt."""
        password = "secure_password"
        key1, salt = EncryptionKeyDerivation.derive_key_pbkdf2(password)
        key2 = EncryptionKeyDerivation.restore_key_pbkdf2(password, salt)
        
        assert key1 == key2
    
    def test_derived_key_wrong_password(self):
        """Test derived key with wrong password differs."""
        key1, salt = EncryptionKeyDerivation.derive_key_pbkdf2("correct_password")
        key2 = EncryptionKeyDerivation.restore_key_pbkdf2("wrong_password", salt)
        
        assert key1 != key2


class TestMessageEncryptor:
    """Test message encryption manager."""
    
    def test_encrypt_message(self):
        """Test message encryption."""
        config = EncryptionConfig(enabled=True)
        encryptor = MessageEncryptor(config)
        message = {"type": "command", "data": "test"}
        
        encrypted = encryptor.encrypt(message)
        
        assert encrypted.method == EncryptionMethod.FERNET
        assert encrypted.timestamp > 0
    
    def test_decrypt_message(self):
        """Test message decryption."""
        config = EncryptionConfig(enabled=True)
        encryptor = MessageEncryptor(config)
        original = {"type": "command", "data": "test"}
        
        encrypted = encryptor.encrypt(original)
        decrypted = encryptor.decrypt(encrypted)
        
        assert decrypted == original
    
    def test_decrypt_old_message_rejected(self):
        """Test old messages rejected."""
        config = EncryptionConfig(enabled=True, max_message_age_seconds=1)
        encryptor = MessageEncryptor(config)
        message = {"type": "test"}
        
        encrypted = encryptor.encrypt(message)
        time.sleep(2)
        
        with pytest.raises(ValueError):
            encryptor.decrypt(encrypted)
    
    def test_encryption_disabled(self):
        """Test encryption can be disabled."""
        config = EncryptionConfig(enabled=False)
        encryptor = MessageEncryptor(config)
        message = {"type": "test", "data": "value"}
        
        encrypted = encryptor.encrypt(message)
        decrypted = encryptor.decrypt(encrypted)
        
        assert decrypted == message
        assert encrypted.method == EncryptionMethod.NONE
    
    def test_key_rotation(self):
        """Test encryption key rotation."""
        config = EncryptionConfig(enabled=True)
        encryptor = MessageEncryptor(config)
        old_key = encryptor.active_key
        
        new_key = encryptor.rotate_key()
        
        assert new_key != old_key
        assert old_key in encryptor.key_history
    
    def test_decrypt_with_rotated_key(self):
        """Test decrypting message with rotated key."""
        config = EncryptionConfig(enabled=True)
        encryptor = MessageEncryptor(config)
        message = {"type": "test"}
        
        # Encrypt with current key
        encrypted = encryptor.encrypt(message)
        
        # Rotate key
        encryptor.rotate_key()
        
        # Should still decrypt with historical key
        decrypted = encryptor.decrypt(encrypted)
        assert decrypted == message
