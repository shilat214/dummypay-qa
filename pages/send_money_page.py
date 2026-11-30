import re

from playwright.sync_api import Locator, expect

from pages.base_page import BasePage


# Page object representing the send money screen (/send).
class SendMoneyPage(BasePage):
    path = "/send"
    title = "Send Money"

    # Returns the recipient email input field locator.
    @property
    def recipient_email(self) -> Locator:
        return self.page.get_by_label("Recipient's email")

    # Returns the "Find recipient" button locator.
    @property
    def find_button(self) -> Locator:
        return self.page.get_by_role("button", name="Find recipient")

    # Returns the matched recipient card locator.
    @property
    def recipient_card(self) -> Locator:
        return self.page.get_by_test_id("recipient-card")

    # Returns the transfer amount input field locator for send or receive currency.
    @property
    def amount_input(self) -> Locator:
        return self.page.get_by_label(re.compile(r"Amount (to send|they receive) \([A-Z]{3}\)"))

    # Returns the "Review transfer" button locator.
    @property
    def review_button(self) -> Locator:
        return self.page.get_by_role("button", name="Review transfer")

    # Returns the "Confirm & send" button locator.
    @property
    def confirm_button(self) -> Locator:
        return self.page.get_by_role("button", name="Confirm & send")

    # Returns the confirmation alert dialog locator.
    @property
    def confirm_dialog(self) -> Locator:
        return self.page.get_by_role("alertdialog")

    # Returns the transfer summary container locator.
    @property
    def summary(self) -> Locator:
        return self.page.get_by_test_id("transfer-summary")

    # Returns the formatted send amount element inside the summary.
    @property
    def summary_send(self) -> Locator:
        return self.page.get_by_test_id("summary-send")

    # Returns the formatted receive amount element inside the summary.
    @property
    def summary_receive(self) -> Locator:
        return self.page.get_by_test_id("summary-receive")

    # Returns the exchange rate text element inside the summary.
    @property
    def summary_rate(self) -> Locator:
        return self.page.get_by_test_id("summary-rate")

    # Returns the transfer confirmation/success banner locator.
    @property
    def success(self) -> Locator:
        return self.page.get_by_test_id("transfer-success")

    # Fills the recipient email and clicks "Find recipient".
    def find_recipient(self, email: str):
        self.recipient_email.fill(email)
        self.find_button.click()
        return self

    # Clicks "Continue" on the recipient card to move to the amount step.
    def continue_to_amount(self):
        self.recipient_card.get_by_role("button", name="Continue").click()
        return self

    # Fills the transfer amount and clicks "Review transfer".
    def enter_amount_and_review(self, amount: str):
        self.amount_input.fill(amount)
        self.review_button.click()
        return self

    # Opens the confirmation dialog and clicks "Send now" to execute the transfer.
    def confirm_and_send(self):
        self.confirm_button.click()
        self.confirm_dialog.get_by_role("button", name="Send now").click()
        return self

    # Opens the confirmation dialog and clicks "Cancel" to abort the transfer.
    def cancel_confirmation(self):
        self.confirm_button.click()
        self.confirm_dialog.get_by_role("button", name="Cancel").click()
        return self

    # Opens the send page, completes the full transfer flow to a recipient, and waits for confirmation.
    def send_money(self, recipient_email: str, amount: str = "1"):
        self.open()
        self.find_recipient(recipient_email)
        expect(self.recipient_card).to_be_visible()
        self.continue_to_amount()
        self.enter_amount_and_review(amount)
        self.confirm_and_send()
        expect(self.success).to_contain_text("Transfer complete")
        return self