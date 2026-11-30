import pytest
from playwright.sync_api import expect


from utilities import config


pytestmark = pytest.mark.regression


# Restores the original name and currency after a test that changed them.
@pytest.fixture
def restore_profile(settings_page):
    name = settings_page.display_name_input.input_value()
    currency = settings_page.current_currency()
    yield
    settings_page.open()
    if settings_page.display_name_input.input_value() != name:
        settings_page.save_name(name)
    if settings_page.current_currency() != currency:
        settings_page.change_currency(currency).confirm_currency_change()

class TestSettingsPositive:
    pytestmark = pytest.mark.positive

    # Checks that the profile displays the user's account details.
    @pytest.mark.smoke
    def test_profile_shows_account_details(self, settings_page):
        settings_page.expect_loaded()


        for field in ("User ID", "Email", "Display name", "Registered", "Preferred currency"):
            expect(settings_page.profile).to_contain_text(field)
        expect(settings_page.display_name_input).not_to_have_value("")
        if config.USER1_EMAIL:
            expect(settings_page.profile).to_contain_text(config.USER1_EMAIL)

    # Checks that a new display name is saved successfully.
    def test_display_name_can_be_changed(self, settings_page, restore_profile):
        original = settings_page.display_name_input.input_value()
        new_name = "QA Check" if original == "QA Test" else "QA Test"


        settings_page.save_name(new_name)


        settings_page.page.reload()
        expect(settings_page.display_name_input).to_have_value(new_name)

    # Checks that the preferred currency is saved after a page reload.
    def test_preferred_currency_can_be_saved(self, settings_page, restore_profile):
        expect(settings_page.currency_select).to_be_visible()
        expect(settings_page.change_button).to_be_visible()
        new_currency = settings_page.different_currency()


        settings_page.change_currency(new_currency).confirm_currency_change()


        settings_page.page.reload()
        expect(settings_page.currency_select).to_contain_text(new_currency)

    # Checks that a currency change requires confirmation and can be cancelled.
    def test_changing_currency_asks_for_confirmation_and_can_be_cancelled(self, settings_page):
        original = settings_page.current_currency()


        settings_page.change_currency(settings_page.different_currency())
        expect(settings_page.confirm_dialog).to_contain_text("no funds are added")
        settings_page.cancel_currency_change()


        expect(settings_page.confirm_dialog).to_be_hidden()
        settings_page.page.reload()
        expect(settings_page.currency_select).to_contain_text(original)


class TestSettingsNegative:
    pytestmark = pytest.mark.negative

    # Checks that names shorter than 2 or longer than 50 characters are rejected.
    @pytest.mark.parametrize("name, error", [
        ("A", "Display name must be at least 2 characters."),
        ("A" * 51, "Display name must be at most 50 characters."),
    ])
    def test_invalid_name_length(self, settings_page, name, error):
        settings_page.rename(name)


        expect(settings_page.text(error)).to_be_visible()

    # Checks that the Save button is disabled until the name is edited.
    def test_save_is_disabled_until_the_name_is_edited(self, settings_page):
        expect(settings_page.save_button).to_be_disabled()


        settings_page.display_name_input.fill("QA New")


        expect(settings_page.save_button).to_be_enabled()

    # Names with fewer than 2 letters are rejected (known bug: the site accepts them).
    @pytest.mark.xfail(reason="Known bug: the display name accepts fewer than 2 letters https://github.com/shilat214/dummypay-qa/issues/28", strict=True, raises=AssertionError)
    @pytest.mark.parametrize("name", ["12345", "..", "A123"])
    def test_name_without_two_letters(self, settings_page, name):
        settings_page.display_name_input.fill(name)


        expect(settings_page.save_button).to_be_disabled()