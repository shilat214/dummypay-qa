from playwright.sync_api import Locator

from pages.base_page import BasePage


class NotificationsPage(BasePage):
    # Route and page title for the notifications centre
    path = "/notifications"
    title = "Notifications"

    @property
    def items(self) -> Locator:
        # All notification rows/cards displayed in the list
        return self.page.get_by_test_id("notification-item")

    @property
    def mark_all_button(self) -> Locator:
        # "Mark all as read" button to mark every unread notification as read at once
        return self.page.get_by_role("button", name="Mark all as read")

    @property
    def all_tab(self) -> Locator:
        # "All" filter tab to view all notifications
        return self.page.get_by_role("radio", name="All")

    @property
    def unread_tab(self) -> Locator:
        # "Unread" filter tab to view only unread notifications
        return self.page.get_by_role("radio", name="Unread")

    @property
    def empty_state(self) -> Locator:
        # Message shown when the user has no notifications at all
        return self.page.get_by_text("No notifications yet")

    @property
    def caught_up(self) -> Locator:
        # Message shown when there are no unread notifications left
        return self.page.get_by_text("You're all caught up")

    @property
    def unread_badge(self) -> Locator:
        # Badge showing the count of unread notifications
        return self.page.get_by_test_id("unread-badge")

    @property
    def incoming_popup(self) -> Locator:
        # Real-time toast/popup alert shown when an incoming payment arrives
        return self.page.get_by_test_id("incoming-payment")