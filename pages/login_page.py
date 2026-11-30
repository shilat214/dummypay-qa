from playwright.sync_api import Locator

from pages.base_page import BasePage


class LoginPage(BasePage):
    # Relative route for the sign-in screen
    path = "/login"

    @property
    def title_text(self) -> Locator:
        # Main "Sign in" heading/label on the page
        return self.page.get_by_text("Sign in", exact=True).first

    @property
    def email(self) -> Locator:
        # Email input field matched by its accessible label
        return self.page.get_by_label("Email")

    @property
    def password(self) -> Locator:
        # Password input field matched by its accessible label
        return self.page.get_by_label("Password")

    @property
    def sign_in_button(self) -> Locator:
        # Primary submit button to sign in
        return self.page.get_by_role("button", name="Sign in")

    @property
    def forgot_password_link(self) -> Locator:
        # Link navigating to the forgot-password flow
        return self.page.get_by_role("link", name="Forgot password?")

    @property
    def create_account_link(self) -> Locator:
        # Link navigating to account registration
        return self.page.get_by_role("link", name="Create an account")

    # Wait until the sign-in title is present before interacting
    def expect_loaded(self):
        self.title_text.wait_for()

    # Fill credentials, submit the form, and return self for method chaining
    def login(self, email: str, password: str):
        self.email.fill(email)
        self.password.fill(password)
        self.sign_in_button.click()
        return self