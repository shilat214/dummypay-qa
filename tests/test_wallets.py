import random
import re

import pytest
from playwright.sync_api import expect

from utilities.money import to_minor, ui_amount_to_minor

pytestmark = pytest.mark.regression

ALL_CURRENCIES = {"ILS", "USD", "EUR", "GBP"}
SWAP_AMOUNT = "100"


class TestWalletsPositive:
    pytestmark = pytest.mark.positive

    # Every wallet card and the total balance show the amounts stored on the server.
    @pytest.mark.smoke
    def test_wallets_and_total_match_server(self, wallets_page, api_user1):
        wallets = api_user1.wallets()

        assert wallets_page.shown_currencies() == set(wallets)
        for currency, balance in wallets.items():
            assert wallets_page.balance_minor(currency) == balance
        assert wallets_page.total_minor() == api_user1.wallet_summary()["total_minor"]

    # Only the wallet of the user's preferred currency is marked "Preferred".
    def test_preferred_wallet_is_marked(self, wallets_page, api_user1):
        preferred = api_user1.preferred_currency()

        expect(wallets_page.wallet_card(preferred)).to_contain_text("Preferred")
        expect(wallets_page.wallet_cards.filter(has_text="Preferred")).to_have_count(1)

    # The conversion preview shows the same result as the server calculates.
    @pytest.mark.parametrize("amount", ["1", "100", "1,234.56", "1000000"])
    def test_conversion_preview_matches_server(self, wallets_page, api_user1, amount):
        frm, to = wallets_page.preview_currencies()

        wallets_page.set_preview_amount(amount)

        expected = api_user1.preview(ui_amount_to_minor(amount), frm, to)["receiving_amount_minor"]
        wallets_page.expect_preview_result(expected)

    # Swap reverses the currencies, and the result is recalculated in the new direction.
    def test_swap_reverses_the_conversion(self, wallets_page, api_user1):
        frm, to = wallets_page.preview_currencies()
        wallets_page.set_preview_amount(SWAP_AMOUNT)

        wallets_page.swap()

        assert wallets_page.preview_currencies() == (to, frm)
        expected = api_user1.preview(ui_amount_to_minor(SWAP_AMOUNT), to, frm)["receiving_amount_minor"]
        wallets_page.expect_preview_result(expected)

    # Every exchange rate shown equals the server's current rate.
    def test_rates_match_server(self, wallets_page, api_user1):
        base = api_user1.preferred_currency()
        rates = api_user1.cross_rates(base)

        shown = wallets_page.shown_rates()

        assert set(shown) == set(rates)
        for currency, rate in rates.items():
            assert shown[currency] == pytest.approx(rate, abs=1e-6)


class TestWalletsNegative:
    pytestmark = pytest.mark.negative

    # A huge amount shows the same limit message as any amount above 1,000,000.00 (known bug: it shows "Amount is too large.").
    @pytest.mark.xfail(reason="Known bug: for a very large amount the allowed range disappears from the message and only 'Amount is too large.' is shown https://github.com/shilat214/dummypay-qa/issues/31", strict=True, raises=AssertionError)
    def test_huge_amount_shows_the_limit_message(self, wallets_page):
        wallets_page.set_preview_amount("100000000000000")

        expect(wallets_page.preview_errors).to_have_text(["Enter an amount between 0.01 and 1,000,000.00."])

    # Right after a new amount is typed, only its correct result is shown (known bug: the previous amount's result is shown).
    @pytest.mark.xfail(reason="Known bug: right after a new amount is typed, the previous amount's result is shown https://github.com/shilat214/dummypay-qa/issues/32", strict=True, raises=AssertionError)
    def test_only_the_correct_result_is_shown(self, wallets_page, api_user1):
        frm, to = wallets_page.preview_currencies()
        expect(wallets_page.preview_result).to_have_text(re.compile(r"\d"))
        new_amount = str(random.choice([random.randint(1, 99), random.randint(101, 1_000_000)]))
        expected = api_user1.preview(ui_amount_to_minor(new_amount), frm, to)["receiving_amount_minor"]

        wallets_page.set_preview_amount(new_amount)

        assert to_minor(wallets_page.preview_result.inner_text()) == expected

    # The "To" list does not offer the currency chosen in "From" (known bug: it does, so a currency can be converted to itself).
    @pytest.mark.xfail(reason='Known bug: the "To" list offers the "From" currency https://github.com/shilat214/dummypay-qa/issues/33', strict=True, raises=AssertionError)
    def test_to_list_excludes_the_from_currency(self, wallets_page):
        frm, _ = wallets_page.preview_currencies()

        wallets_page.open_to_list()

        expect(wallets_page.currency_option(frm)).to_have_count(0)

    # An invalid amount in the conversion preview shows an error and no result.
    @pytest.mark.parametrize(("amount", "error"), [
        ("abc", "Enter a valid positive number."),
        ("-5", "Enter a valid positive number."),
        ("1e3", "Enter a valid positive number."),
        ("0", "Amount must be greater than zero."),
        ("1.234", "Use at most 2 decimal places."),
        ("1000000.01", "Enter an amount between 0.01 and 1,000,000.00."),
    ], ids=["letters", "negative", "scientific", "zero", "three-decimals", "above-limit"])
    def test_invalid_amount(self, wallets_page, amount, error):
        wallets_page.set_preview_amount(amount)

        expect(wallets_page.preview_error(error)).to_be_visible()
        wallets_page.expect_no_preview_result()

    # When the user already has a wallet in every currency, "Add wallet" is disabled.
    def test_add_wallet_disabled_when_all_currencies_exist(self, wallets_page, api_user1):
        for currency in ALL_CURRENCIES - set(api_user1.wallets()):
            api_user1.add_wallet(currency)
        wallets_page.open()

        assert wallets_page.shown_currencies() == ALL_CURRENCIES
        expect(wallets_page.add_wallet_button).to_be_disabled()
