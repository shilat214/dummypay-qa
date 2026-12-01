from playwright.sync_api import Locator

from pages.base_page import BasePage


# Page object representing the forgot-password screen (/forgot-password).
class ForgotPasswordPage(BasePage):
    path = "/forgot-password"

    # Returns the email input field locator.
    @property
    def email(self) -> Locator:
        return self.page.get_by_label("Email")

    # Returns the "Send reset link" submit button locator.
    @property
    def send_button(self) -> Locator:
        return self.page.get_by_role("button", name="Send reset link")

    # Returns the confirmation message element shown after requesting a reset link.
    @property
    def confirmation(self) -> Locator:
        return self.page.get_by_test_id("reset-sent")

    # Returns the "Back to sign in" link locator.
    @property
    def back_to_sign_in(self) -> Locator:
        return self.page.get_by_role("link", name="Back to sign in")

    # Waits until the submit button is loaded on the page.
    def expect_loaded(self):
        self.send_button.wait_for()

    # Fills the email field and clicks the send reset link button.
    def request_reset(self, email: str):
        self.email.fill(email)
        self.send_button.click()
        return self

    # Intercepts the password recovery API call and tracks whether and how many times it was called.
    def mock_recover_endpoint(self) -> dict:
        tracker = {"called": False, "count": 0}

        def handler(route):
            tracker["called"] = True
            tracker["count"] += 1
            route.fulfill(status=200, content_type="application/json", body="{}")

        self.page.route("**/auth/v1/recover**", handler)
        return tracker
