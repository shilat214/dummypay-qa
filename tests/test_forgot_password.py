import pytest
from playwright.sync_api import expect

from utilities import config
from utilities.data import unknown_email

pytestmark = pytest.mark.regression


class TestForgotPasswordPositive:
    pytestmark = pytest.mark.positive

    # Verify the forgot-password page displays the email input, send button, and back-to-sign-in link.
    @pytest.mark.smoke
    def test_page_shows_email_field_and_send_button(self, forgot_password_page):
        forgot_password_page.open().expect_loaded()
        expect(forgot_password_page.email).to_be_visible()
        expect(forgot_password_page.back_to_sign_in).to_be_visible()

    # Verify submitting a valid email shows the confirmation message and calls the recovery endpoint.
    def test_valid_email_shows_confirmation_and_calls_recover(self, forgot_password_page):
        email = config.USER1_EMAIL or "someone@test.dummypay.dev"
        tracker = forgot_password_page.mock_recover_endpoint()
        forgot_password_page.open().request_reset(email)
        expect(forgot_password_page.confirmation).to_contain_text(f"If an account exists for {email}")
        assert tracker["called"], "the reset request should reach the auth endpoint"

    # Verify an unregistered email receives the same confirmation message without exposing account existence.
    def test_unregistered_email_gets_the_same_confirmation(self, forgot_password_page):
        email = unknown_email()
        forgot_password_page.mock_recover_endpoint()
        forgot_password_page.open().request_reset(email)
        expect(forgot_password_page.confirmation).to_contain_text(f"If an account exists for {email}")
        expect(forgot_password_page.email).not_to_be_visible()


class TestForgotPasswordNegative:
    pytestmark = pytest.mark.negative

    # Verify an improperly formatted email is rejected without showing a confirmation message.
    def test_malformed_email_is_rejected(self, forgot_password_page):
        forgot_password_page.open().request_reset("not-an-email")
        expect(forgot_password_page.text("Enter a valid email address.")).to_be_visible()
        expect(forgot_password_page.confirmation).to_have_count(0)

    # Verify submitting an empty email field is rejected with a validation message.
    def test_empty_email_is_rejected(self, forgot_password_page):
        forgot_password_page.open().send_button.click()
        expect(forgot_password_page.text("Enter a valid email address.")).to_be_visible()

    # Verify double-clicking the send button triggers only a single password reset request.
    def test_double_click_sends_only_one_request(self, forgot_password_page):
        forgot_password_page.open()
        tracker = forgot_password_page.mock_recover_endpoint()

        forgot_password_page.email.fill("test@example.com")
        forgot_password_page.send_button.dblclick()

        expect(forgot_password_page.confirmation).to_be_visible()
        assert tracker["count"] == 1
