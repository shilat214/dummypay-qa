from playwright.sync_api import Locator

from pages.base_page import BasePage


class NotificationsPage(BasePage):
    # Route and page title for the notifications centre
    path = "/notifications"
    title = "Notifications"

    # All notification rows/cards displayed in the list
    @property
    def items(self) -> Locator:
        return self.page.get_by_test_id("notification-item")

    # "Mark all as read" button to mark every unread notification as read at once
    @property
    def mark_all_button(self) -> Locator:
        return self.page.get_by_role("button", name="Mark all as read")

    # "All" filter tab to view all notifications
    @property
    def all_tab(self) -> Locator:
        return self.page.get_by_role("radio", name="All")

    # "Unread" filter tab to view only unread notifications
    @property
    def unread_tab(self) -> Locator:
        return self.page.get_by_role("radio", name="Unread")

    # Message shown when there are no unread notifications left
    @property
    def caught_up(self) -> Locator:
        return self.page.get_by_text("You're all caught up")

    # Real-time text/popup alert shown when an incoming payment arrives
    @property
    def incoming_popup(self) -> Locator:
        return self.page.get_by_test_id("incoming-payment")
