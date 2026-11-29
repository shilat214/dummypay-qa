import re

from playwright.sync_api import Locator, expect

from pages.base_page import BasePage

CURRENCY_CODE = re.compile(r"^[A-Z]{3}\b")


class SettingsPage(BasePage):
    path = "/settings"
    title = "Profile & Settings"

    @property
    def profile(self) -> Locator:
        return self.page.locator("dl").first

    @property
    def display_name_input(self) -> Locator:
        return self.page.get_by_role("textbox", name="Display name")

    @property
    def save_button(self) -> Locator:
        return self.page.get_by_role("button", name="Save")

    @property
    def currency_select(self) -> Locator:
        return self.page.get_by_label("Currency", exact=True)

    @property
    def change_button(self) -> Locator:
        return self.page.get_by_role("button", name="Change")

    @property
    def confirm_dialog(self) -> Locator:
        return self.page.get_by_role("alertdialog")

    # Opens the page and waits until the profile data arrived from the server.
    # Without this wait, tests can read an empty name / currency on a slow machine (like CI).
    def open(self):
        super().open()
        expect(self.display_name_input).not_to_have_value("")
        expect(self.currency_select).to_contain_text(CURRENCY_CODE)
        return self

    # Waits for the request that saves data to finish successfully.
    # A page reload right after a click can cancel a save that is still in flight.
    def _wait_for_save(self):
        return self.page.expect_response(
            lambda r: r.request.method in ("POST", "PATCH", "PUT") and r.ok)

    # Types a name and clicks Save (use for invalid names too: no request is sent then).
    def rename(self, name: str):
        self.display_name_input.fill(name)
        self.save_button.click()
        return self

    # Types a valid name, clicks Save and waits until the server saved it.
    def save_name(self, name: str):
        self.display_name_input.fill(name)
        with self._wait_for_save():
            self.save_button.click()
        return self

    def current_currency(self) -> str:
        return CURRENCY_CODE.match(self.currency_select.inner_text().strip()).group()

    def different_currency(self) -> str:
        return "USD" if self.current_currency() != "USD" else "ILS"

    # Chooses a currency and clicks Change (the confirmation dialog opens).
    def change_currency(self, currency: str):
        self.currency_select.click()
        self.page.get_by_role("option", name=currency).click()
        self.change_button.click()
        return self

    # Confirms the dialog and waits until the server saved the new currency.
    def confirm_currency_change(self):
        with self._wait_for_save():
            self.confirm_dialog.get_by_role("button", name="Confirm change").click()
        expect(self.confirm_dialog).to_be_hidden()
        return self