"""IPC Message Encryption - End-to-end encryption for gRPC messages."""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional
from enum import Enum
import json
from cryptography.fernet import Fernet
import base64
import os
import time
import hashlib


class EncryptionMethod(Enum):
    """Message encryption methods."""
    FERNET = "fernet_symmetric"
    AES_256_GCM = "aes_256_gcm"
    NONE = "none"


@dataclass
class EncryptedMessage:
    """Encrypted IPC message."""
    encrypted_data: str  # base64 encoded
    timestamp: float
    method: EncryptionMethod
    nonce: str = ""  # For GCM
    tag: str = ""  # For GCM authentication

    def is_fresh(self, max_age_seconds: int = 300) -> bool:
        """Check if message timestamp is recent."""
        return (time.time() - self.timestamp) <= max_age_seconds


class FernetEncryptor:
    """Symmetric encryption using Fernet (AES-128)."""

    def __init__(self, key: Optional[str] = None):
        """Initialize with Fernet key (base64 encoded)."""
        if key is None:
            key = Fernet.generate_key().decode()
        self.key = key
        self.cipher = Fernet(key.encode())

    @staticmethod
    def generate_key() -> str:
        """Generate new Fernet key."""
        return Fernet.generate_key().decode()

    def encrypt(self, data: Dict[str, Any]) -> EncryptedMessage:
        """Encrypt message data."""
        json_data = json.dumps(data)
        encrypted = self.cipher.encrypt(json_data.encode())

        return EncryptedMessage(
            encrypted_data=encrypted.decode(),
            timestamp=time.time(),
            method=EncryptionMethod.FERNET
        )

    def decrypt(self, message: EncryptedMessage) -> Dict[str, Any]:
        """Decrypt message data."""
        if not message.is_fresh():
            raise ValueError("Message timestamp too old")

        decrypted = self.cipher.decrypt(message.encrypted_data.encode())
        return json.loads(decrypted.decode())


class EncryptionKeyDerivation:
    """Derive encryption keys from passwords/seeds."""

    @staticmethod
    def derive_key_pbkdf2(password: str, salt: Optional[bytes] = None,
                          iterations: int = 100000) -> tuple:
        """Derive encryption key using PBKDF2."""
        if salt is None:
            salt = os.urandom(16)

        # Use hashlib.pbkdf2_hmac for key derivation
        key_bytes = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode(),
            salt,
            iterations
        )

        key = base64.b64encode(key_bytes)
        return key.decode(), salt.hex()

    @staticmethod
    def restore_key_pbkdf2(password: str, salt_hex: str,
                           iterations: int = 100000) -> str:
        """Restore derived key from password and salt."""
        salt = bytes.fromhex(salt_hex)

        key_bytes = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode(),
            salt,
            iterations
        )

        key = base64.b64encode(key_bytes)
        return key.decode()


@dataclass
class EncryptionConfig:
    """Configuration for message encryption."""
    method: EncryptionMethod = EncryptionMethod.FERNET
    enabled: bool = True
    key_rotation_days: int = 90
    max_message_age_seconds: int = 300
    use_compression: bool = False


class MessageEncryptor:
    """Encrypts/decrypts IPC messages with key management."""

    def __init__(self, config: EncryptionConfig, key: Optional[str] = None):
        """Initialize message encryptor."""
        self.config = config
        self.active_key = key or FernetEncryptor.generate_key()
        self.key_history: Dict[str, float] = {self.active_key: time.time()}

        if config.method == EncryptionMethod.FERNET:
            self.encryptor = FernetEncryptor(self.active_key)

    def encrypt(self, message: Dict[str, Any]) -> EncryptedMessage:
        """Encrypt outgoing message."""
        if not self.config.enabled:
            return EncryptedMessage(
                encrypted_data=json.dumps(message),
                timestamp=time.time(),
                method=EncryptionMethod.NONE
            )

        if self.config.method == EncryptionMethod.FERNET:
            return self.encryptor.encrypt(message)

        raise ValueError(f"Unsupported encryption method: {self.config.method}")

    def decrypt(self, message: EncryptedMessage) -> Dict[str, Any]:
        """Decrypt incoming message."""
        if not message.is_fresh(self.config.max_message_age_seconds):
            raise ValueError("Message too old, possible replay attack")

        if message.method == EncryptionMethod.NONE:
            return json.loads(message.encrypted_data)

        if message.method == EncryptionMethod.FERNET:
            try:
                return self.encryptor.decrypt(message)
            except Exception as e:
                # Try with historical keys
                for old_key, _ in self.key_history.items():
                    try:
                        old_encryptor = FernetEncryptor(old_key)
                        return old_encryptor.decrypt(message)
                    except Exception:
                        continue
                raise ValueError(f"Decryption failed: {e}")

        raise ValueError(f"Unsupported encryption method: {message.method}")

    def rotate_key(self) -> str:
        """Rotate encryption key."""
        new_key = FernetEncryptor.generate_key()
        self.key_history[self.active_key] = time.time()
        self.active_key = new_key
        self.encryptor = FernetEncryptor(new_key)
        return new_key

    def cleanup_old_keys(self, retention_days: int = 30):
        """Remove old keys outside retention period."""
        cutoff_time = time.time() - (retention_days * 86400)
        keys_to_remove = []
        for k, t in self.key_history.items():
            if t < cutoff_time and k != self.active_key:
                keys_to_remove.append(k)
        for k in keys_to_remove:
            del self.key_history[k]
