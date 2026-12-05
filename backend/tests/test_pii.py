"""Unit tests for PII detection and redaction."""
import pytest
from app.security.pii import detect_pii, redact_pii


class TestPIIDetection:
    def test_detects_credit_card(self):
        assert detect_pii("Card number: 4111 1111 1111 1111") is True

    def test_detects_ssn(self):
        assert detect_pii("SSN: 123-45-6789") is True

    def test_detects_email(self):
        assert detect_pii("Email: user@example.com") is True

    def test_detects_phone(self):
        assert detect_pii("Call me at 555-123-4567") is True

    def test_detects_password(self):
        assert detect_pii("password: mySecretPass") is True

    def test_no_pii_in_clean_text(self):
        assert detect_pii("Hello, how can I help you today?") is False

    def test_no_pii_in_policy_text(self):
        assert detect_pii("Policy violations require immediate review by compliance.") is False


class TestPIIRedaction:
    def test_redacts_credit_card(self):
        result = redact_pii("Your card 4111 1111 1111 1111 is charged")
        assert "4111" not in result
        assert "CARD_NUMBER_REDACTED" in result

    def test_redacts_email(self):
        result = redact_pii("Contact user@example.com for details")
        assert "user@example.com" not in result
        assert "REDACTED" in result

    def test_redacts_ssn(self):
        result = redact_pii("SSN is 123-45-6789 for verification")
        assert "123-45-6789" not in result

    def test_redacts_password(self):
        result = redact_pii("Your password: TestPassword123")
        assert "TestPassword123" not in result

    def test_preserves_non_pii_text(self):
        original = "Hello, how can I assist you today?"
        result = redact_pii(original)
        assert result == original

    def test_multiple_pii_items_all_redacted(self):
        text = "Email: user@example.com, Card: 4111 1111 1111 1111"
        result = redact_pii(text)
        assert "user@example.com" not in result
        assert "4111" not in result
