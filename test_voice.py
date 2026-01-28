#!/usr/bin/env python3
"""
Test suite for AAS-283: Voice Input/Output Support
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'plugins'))

from voice import (AudioFormat, Language, VoiceConfig, TextToSpeechEngine,
                   SpeechRecognitionEngine, VoiceInteraction,
                   VoiceCommandDispatcher)


def test_voice_config():
    """Test voice configuration"""
    print("\n📝 Testing Voice Configuration...")
    
    config = VoiceConfig(
        language=Language.EN_US,
        audio_format=AudioFormat.MP3,
        sample_rate=44100,
        enable_echo_cancellation=True
    )
    
    assert config.language == Language.EN_US
    assert config.audio_format == AudioFormat.MP3
    assert config.sample_rate == 44100
    print("  ✓ Voice configuration works")


def test_text_to_speech_engine():
    """Test TTS engine initialization and methods"""
    print("\n📝 Testing Text-to-Speech Engine...")
    
    config = VoiceConfig(language=Language.EN_US)
    engine = TextToSpeechEngine(config)
    
    # Test synthesize method
    audio_data = engine.synthesize("Hello, world!")
    assert isinstance(audio_data, bytes)
    print("  ✓ Text synthesis works")
    
    # Test voice parameter adjustment
    engine.set_voice_params(pitch=1.2, rate=0.9, volume=0.8)
    print("  ✓ Voice parameter adjustment works")


def test_speech_recognition_engine():
    """Test speech recognition engine"""
    print("\n📝 Testing Speech Recognition Engine...")
    
    config = VoiceConfig(language=Language.EN_US)
    engine = SpeechRecognitionEngine(config)
    
    # Test basic recognition
    recognized = engine.recognize(b"audio_data")
    assert isinstance(recognized, str)
    print("  ✓ Speech recognition works")
    
    # Test continuous recognition control
    assert not engine.is_listening
    engine.start_continuous_recognition(lambda text: None)
    assert engine.is_listening
    engine.stop_continuous_recognition()
    assert not engine.is_listening
    print("  ✓ Continuous recognition control works")
    
    # Test confidence threshold
    engine.set_confidence_threshold(0.85)
    print("  ✓ Confidence threshold setting works")


def test_voice_interaction():
    """Test unified voice interface"""
    print("\n📝 Testing Voice Interaction...")
    
    config = VoiceConfig(
        language=Language.ES,
        audio_format=AudioFormat.WAV
    )
    interaction = VoiceInteraction(config)
    
    # Test engine initialization
    assert interaction.tts_engine is not None
    assert interaction.asr_engine is not None
    print("  ✓ Voice interaction engines initialized")
    
    # Test voice configuration update
    interaction.configure_voice(Language.FR, AudioFormat.OGG, 48000)
    assert interaction.config.language == Language.FR
    assert interaction.config.audio_format == AudioFormat.OGG
    print("  ✓ Voice reconfiguration works")


def test_voice_command_dispatcher():
    """Test voice command matching and dispatch"""
    print("\n📝 Testing Voice Command Dispatcher...")
    
    dispatcher = VoiceCommandDispatcher()
    
    # Register commands
    def handle_play(text):
        return "Playing music"
    
    def handle_pause(text):
        return "Paused"
    
    dispatcher.register_command("play", handle_play)
    dispatcher.register_command("halt", handle_pause)
    print("  ✓ Command registration works")
    
    # Test dispatch
    result = dispatcher.dispatch("Please play my favorite song")
    assert result == "Playing music", f"Expected 'Playing music', got {result}"
    print("  ✓ Command dispatch with pattern matching works")
    
    result = dispatcher.dispatch("please halt everything")
    assert result == "Paused", f"Expected 'Paused', got {result}"
    print("  ✓ Command dispatch with varied input works")


def test_multi_language_support():
    """Test multi-language voice support"""
    print("\n📝 Testing Multi-Language Support...")
    
    languages = [
        (Language.EN_US, "English"),
        (Language.ES, "Spanish"),
        (Language.FR, "French"),
        (Language.DE, "German"),
        (Language.ZH_CN, "Chinese"),
        (Language.JA, "Japanese"),
    ]
    
    for lang, name in languages:
        config = VoiceConfig(language=lang)
        interaction = VoiceInteraction(config)
        assert interaction.config.language == lang
    
    print(f"  ✓ All {len(languages)} languages supported")


def test_audio_format_support():
    """Test multi-format audio support"""
    print("\n📝 Testing Audio Format Support...")
    
    formats = [AudioFormat.WAV, AudioFormat.MP3, AudioFormat.OGG, AudioFormat.FLAC]
    
    for fmt in formats:
        config = VoiceConfig(audio_format=fmt)
        engine = TextToSpeechEngine(config)
        assert engine.config.audio_format == fmt
    
    print(f"  ✓ All {len(formats)} audio formats supported")


def main():
    print("=" * 60)
    print("🧪 AAS-283: Voice Input/Output Support Tests")
    print("=" * 60)
    
    try:
        test_voice_config()
        test_text_to_speech_engine()
        test_speech_recognition_engine()
        test_voice_interaction()
        test_voice_command_dispatcher()
        test_multi_language_support()
        test_audio_format_support()
        
        print("\n" + "=" * 60)
        print("[OK] ALL VOICE I/O TESTS PASSED!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
