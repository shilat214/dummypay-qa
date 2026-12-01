
import re
import pytest
from playwright.sync_api import expect
from datetime import date
pytestmark = pytest.mark.regression


class TestHistoryPositive:
    pytestmark = pytest.mark.positive

    # Checks that the Transaction History page loads successfully.
    @pytest.mark.smoke
    def test_history_page_loads(self, history_page):
        history_page.expect_loaded()

    # Checks that the total transaction count matches all transactions across pages.
    def test_transaction_count_is_correct(self, history_page):
        text = history_page.transaction_count.inner_text()
        expected_count = int(text.split()[0])
        actual_count = history_page.count_all_transactions()
        assert actual_count == expected_count

    # Checks that transaction details show the correct type and amount.
    def test_transaction_details(self, history_page):
        history_page.choose_type("Sent")
        history_page.expect_only_type("Sent")
        if history_page.no_match.is_visible():
            pytest.skip("The user has no sent transactions.")
        amount = history_page.open_first_transaction()
        expect(history_page.detail).to_contain_text("Sent")
        expect(history_page.detail).to_contain_text(amount)
    # Checks that filtering by transaction type displays only Sent or Received transactions, according to the selected filter.  
    @pytest.mark.parametrize("type_name", ["Sent", "Received"])
    def test_filter_by_type(self, history_page, type_name):
        history_page.choose_type(type_name)
        history_page.expect_only_type(type_name)

    # Checks that selecting a currency updates the currency filter.
    @pytest.mark.parametrize("currency", ["ILS", "USD", "EUR", "GBP"])
    def test_filter_by_currency(self, history_page, currency):
        history_page.choose_currency(currency)
        expect(history_page.currency_filter).to_contain_text(currency)
        history_page.expect_only_currency(currency)

    # Checks that Clear resets the currency filter (known bug).
    @pytest.mark.xfail(
        reason="BUG-HIS-01: Clear does not reset the currency filter. "
               "https://github.com/shilat214/dummypay-qa/issues/24",
        strict=True,
        raises=AssertionError
    )
    def test_clear_resets_currency_filter(self, history_page):
        history_page.choose_currency("USD")
        history_page.clear_button.click()
        expect(history_page.currency_filter).to_contain_text("All currencies")


class TestHistoryNegative:
    pytestmark = pytest.mark.negative

    # Checks that selecting a future date is not allowed.
    @pytest.mark.xfail(
        reason="BUG-HIS-02: Future dates can be selected. "
            "https://github.com/shilat214/dummypay-qa/issues/49",
        strict=True,
        raises=AssertionError
    )
    def test_future_date_cannot_be_selected(self, history_page):
        today = date.today().isoformat()
        expect(history_page.from_date).to_have_attribute("max", today)
        expect(history_page.to_date).to_have_attribute("max", today)
        
    # Checks that a user who is not logged in is redirected to Login.
    def test_history_requires_login(self, page):
        page.goto("/history")
        expect(page).to_have_url(re.compile(r"/login$"))

    # Checks that Clear is disabled when no filters are selected.
    def test_clear_disabled_without_filters(self, history_page):
        expect(history_page.clear_button).to_be_disabled()
