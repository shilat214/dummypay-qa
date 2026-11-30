import re


from playwright.sync_api import Locator, expect


from pages.base_page import BasePage


CURRENCY_CODE = re.compile(r"^[A-Z]{3}\b")




class SettingsPage(BasePage):
    path = "/settings"
    title = "Profile & Settings"


    # The profile details list (User ID, Email, Display name, Registered, Preferred currency).
    @property
    def profile(self) -> Locator:
        return self.page.locator("dl").first


    # The display name field.
    @property
    def display_name_input(self) -> Locator:
        return self.page.get_by_role("textbox", name="Display name")


    # The Save button of the display name.
    @property
    def save_button(self) -> Locator:
        return self.page.get_by_role("button", name="Save")


    # The preferred currency list.
    @property
    def currency_select(self) -> Locator:
        return self.page.get_by_label("Currency", exact=True)


    # The Change button of the preferred currency.
    @property
    def change_button(self) -> Locator:
        return self.page.get_by_role("button", name="Change")


    # The dialog that asks to confirm a currency change.
    @property
    def confirm_dialog(self) -> Locator:
        return self.page.get_by_role("alertdialog")


    # Opens the page and waits until the name and currency arrived from the server.
    def open(self):
        super().open()
        expect(self.display_name_input).not_to_have_value("")
        expect(self.currency_select).to_contain_text(CURRENCY_CODE)
        return self


    # Waits until the server answers a save request successfully (a reload before that cancels the save).
    def _wait_for_save(self):
        return self.page.expect_response(
            lambda r: "/rest/v1/" in r.url and r.request.method in ("POST", "PATCH", "PUT") and r.ok)


    # Types a name and clicks Save, without waiting (for invalid names, where nothing is sent).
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


    # The code of the currency chosen now (e.g. ILS).
    def current_currency(self) -> str:
        return CURRENCY_CODE.match(self.currency_select.inner_text().strip()).group()


    # A currency different from the current one (USD, or ILS if the current one is USD).
    def different_currency(self) -> str:
        return "USD" if self.current_currency() != "USD" else "ILS"


    # Chooses a currency and clicks Change (the confirmation dialog opens).
    def change_currency(self, currency: str):
        self.currency_select.click()
        self.page.get_by_role("option", name=currency).click()
        self.change_button.click()
        return self


    # Confirms the currency change and waits until the server saved it.
    def confirm_currency_change(self):
        with self._wait_for_save():
            self.confirm_dialog.get_by_role("button", name="Confirm change").click()
        expect(self.confirm_dialog).to_be_hidden()
        return self


    # Cancels the currency change in the confirmation dialog.
    def cancel_currency_change(self):
        self.confirm_dialog.get_by_role("button", name="Cancel").click()
        return self