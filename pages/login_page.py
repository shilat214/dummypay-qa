from playwright.sync_api import Locator

from pages.base_page import BasePage


class LoginPage(BasePage):
    # Relative route for the sign-in screen
    path = "/login"

    # Main "Sign in" heading/label on the page
    @property
    def title_text(self) -> Locator:
        return self.page.get_by_text("Sign in", exact=True).first

    # Email input field matched by its accessible label
    @property
    def email(self) -> Locator:
        return self.page.get_by_label("Email")

    # Password input field matched by its accessible label
    @property
    def password(self) -> Locator:
        return self.page.get_by_label("Password")

    # Primary submit button to sign in
    @property
    def sign_in_button(self) -> Locator:
        return self.page.get_by_role("button", name="Sign in")

    # Link navigating to the forgot-password flow
    @property
    def forgot_password_link(self) -> Locator:
        return self.page.get_by_role("link", name="Forgot password?")

    # Link navigating to account registration
    @property
    def create_account_link(self) -> Locator:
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
