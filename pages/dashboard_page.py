
import re

from playwright.sync_api import Locator

from pages.base_page import BasePage


class DashboardPage(BasePage):
    path = "/"
    title = "Dashboard"

    # Finds the welcome message on the dashboard.
    @property
    def welcome(self) -> Locator:
        return self.page.get_by_text(re.compile(r"Welcome back"))

    # Finds the total balance displayed on the dashboard.
    @property
    def total_balance(self) -> Locator:
        return self.page.get_by_test_id("total-balance")

    # Finds all wallet cards displayed on the dashboard.
    @property
    def wallet_cards(self) -> Locator:
        return self.page.locator('[data-testid^="wallet-"]')

    # Finds the exchange rates card.
    @property
    def rates_card(self) -> Locator:
        return self.page.get_by_test_id("rates-card")

    # Finds the recent transactions section.
    @property
    def recent_transactions(self) -> Locator:
        return self.page.get_by_test_id("recent-transactions")

    # Finds the recent notifications section.
    @property
    def recent_notifications(self) -> Locator:
        return self.page.get_by_test_id("recent-notifications")
