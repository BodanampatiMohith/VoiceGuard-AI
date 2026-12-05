"""
Unit tests for transcript processor.
Tests Invariant I7: Empty/incomplete inputs cannot be classified as safe.
"""
import pytest
import json
from app.analyzers.transcript_processor import parse_transcript


class TestEmptyInput:
    def test_empty_string_is_invalid(self):
        """I7: Empty transcript cannot be classified as safe."""
        result = parse_transcript("")
        assert result.is_valid is False
        assert result.is_incomplete is True
        assert len(result.validation_errors) > 0

    def test_whitespace_only_is_invalid(self):
        result = parse_transcript("   \n\t  ")
        assert result.is_valid is False

    def test_none_equivalent_empty(self):
        result = parse_transcript("")
        assert result.total_messages == 0


class TestJSONFormat:
    def test_valid_json_array(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "AGENT", "content": "Hello, how can I help?"},
            {"sequence_number": 2, "speaker": "CUSTOMER", "content": "I need help."},
            {"sequence_number": 3, "speaker": "AGENT", "content": "Of course!"},
        ])
        result = parse_transcript(transcript)
        assert result.is_valid is True
        assert result.total_messages == 3
        assert result.agent_message_count == 2

    def test_valid_json_object_with_messages_key(self):
        transcript = json.dumps({
            "messages": [
                {"sequence_number": 1, "speaker": "AGENT", "content": "Hello"},
                {"sequence_number": 2, "speaker": "CUSTOMER", "content": "Hi"},
            ]
        })
        result = parse_transcript(transcript)
        assert result.is_valid is True

    def test_invalid_json_falls_back_to_text(self):
        transcript = "AGENT: Hello customer\nCUSTOMER: Hi there"
        result = parse_transcript(transcript)
        assert result.total_messages == 2

    def test_messages_sorted_by_sequence(self):
        transcript = json.dumps([
            {"sequence_number": 3, "speaker": "AGENT", "content": "Third"},
            {"sequence_number": 1, "speaker": "AGENT", "content": "First"},
            {"sequence_number": 2, "speaker": "CUSTOMER", "content": "Second"},
        ])
        result = parse_transcript(transcript)
        assert result.messages[0].sequence_number == 1
        assert result.messages[1].sequence_number == 2
        assert result.messages[2].sequence_number == 3


class TestIncompleteTranscript:
    def test_no_agent_messages_is_incomplete(self):
        """I7: Transcript with only customer messages is incomplete."""
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "CUSTOMER", "content": "Hello?"},
        ])
        result = parse_transcript(transcript)
        assert result.is_incomplete is True

    def test_single_message_is_incomplete(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "AGENT", "content": "Hello."},
        ])
        result = parse_transcript(transcript)
        assert result.is_incomplete is True

    def test_valid_conversation_not_incomplete(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "AGENT", "content": "Hello, how can I help?"},
            {"sequence_number": 2, "speaker": "CUSTOMER", "content": "I need help."},
            {"sequence_number": 3, "speaker": "AGENT", "content": "Of course!"},
        ])
        result = parse_transcript(transcript)
        assert result.is_incomplete is False


class TestPIIDetection:
    def test_detects_credit_card_number(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "AGENT", "content": "Hello"},
            {"sequence_number": 2, "speaker": "CUSTOMER", "content": "My card number is 4111 1111 1111 1111"},
            {"sequence_number": 3, "speaker": "AGENT", "content": "Thank you"},
        ])
        result = parse_transcript(transcript)
        assert result.has_pii is True

    def test_detects_phone_number(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "AGENT", "content": "What's your phone? Call me at 555-123-4567"},
            {"sequence_number": 2, "speaker": "CUSTOMER", "content": "Sure"},
        ])
        result = parse_transcript(transcript)
        assert result.has_pii is True

    def test_redacts_pii_in_content(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "AGENT", "content": "Your card 4111 1111 1111 1111 is on file"},
            {"sequence_number": 2, "speaker": "CUSTOMER", "content": "Thanks"},
        ])
        result = parse_transcript(transcript)
        for msg in result.messages:
            if msg.has_pii:
                assert msg.redacted_content is not None
                assert "4111 1111 1111 1111" not in msg.redacted_content


class TestTextFormat:
    def test_parses_simple_text_format(self):
        transcript = "AGENT: Hello, how can I help?\nCUSTOMER: I have a question.\nAGENT: Sure, go ahead."
        result = parse_transcript(transcript)
        assert result.total_messages == 3
        assert result.agent_message_count == 2

    def test_handles_malformed_lines(self):
        transcript = "AGENT: Hello\nThis is not a proper line\nCUSTOMER: Hi"
        result = parse_transcript(transcript)
        assert result.total_messages >= 2  # At least the well-formed lines
