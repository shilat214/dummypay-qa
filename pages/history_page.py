
import re
from playwright.sync_api import Locator, expect
from pages.base_page import BasePage

CURRENCY_SYMBOLS = {"ILS": "₪", "USD": "$", "EUR": "€", "GBP": "£"}


class HistoryPage(BasePage):
    path = "/history"
    title = "Transaction History"

    # Finds all transaction rows in the history list.
    @property
    def rows(self) -> Locator:
        return self.page.get_by_role("main").get_by_role("listitem")

    # Finds the transaction details section.
    @property
    def detail(self) -> Locator:
        return self.page.get_by_test_id("transaction-detail")

    # Finds the start date filter.
    @property
    def from_date(self) -> Locator:
        return self.page.get_by_label("From date")

    # Finds the transaction type filter.
    @property
    def type_filter(self) -> Locator:
        return self.page.get_by_label("Type")

    # Finds the currency filter.
    @property
    def currency_filter(self) -> Locator:
        return self.page.get_by_label("Currency")

    # Finds the Clear button.
    @property
    def clear_button(self) -> Locator:
        return self.page.get_by_role("button", name="Clear")

    # Finds the message shown when no transactions match the filters.
    @property
    def no_match(self) -> Locator:
        return self.page.get_by_text("No matching transactions", exact=True)

    # Finds the total number of transactions.
    @property
    def transaction_count(self) -> Locator:
        return self.page.get_by_text(re.compile(r"^\d+ transactions?$"))

    # Finds the Next button for pagination.
    @property
    def next_button(self) -> Locator:
        return self.page.get_by_role("button", name="Next")

    # Selects a transaction type in the type filter
    def choose_type(self, label: str):
        self.type_filter.click()
        self.page.get_by_role("option", name=label, exact=True).click()
        expect(self.type_filter).to_contain_text(label)
        return self

    # Waits until only rows of this type are shown (or "No matching transactions").
    def expect_only_type(self, label: str):
        # Case-sensitive on purpose, so "sent you" in a Received row is not counted as "Sent".
        other_types = self.rows.filter(has_not_text=re.compile(re.escape(label)))
        expect(other_types).to_have_count(0)
        expect(self.rows.first.or_(self.no_match)).to_be_visible()

    # Waits until every shown row uses this currency (or "No matching transactions").
    def expect_only_currency(self, currency: str):
        symbol = CURRENCY_SYMBOLS[currency]
        expect(self.rows.filter(has_not_text=symbol)).to_have_count(0)
        expect(self.rows.first.or_(self.no_match)).to_be_visible()
        
    # Selects a currency from the currency filter.
    def choose_currency(self, currency: str):
        self.currency_filter.click()
        self.page.get_by_role("option", name=currency, exact=True).click()
        return self

    # Counts all transactions across all history pages.
    def count_all_transactions(self):
        total = int(self.transaction_count.inner_text().split()[0])
        counted = 0
        while True:
            expect(self.rows).to_have_count(min(20, total - counted))
            counted += self.rows.count()
            if self.next_button.is_disabled():
                break
            self.next_button.click()
        return counted

    # Opens the first transaction and returns its amount.
    def open_first_transaction(self):
        row = self.rows.first
        amount = row.locator("span").last.inner_text()
        row.click()
        return amount.lstrip("−-")
    # Finds the end date filter.
    @property
    def to_date(self) -> Locator:
        return self.page.get_by_label("To date")