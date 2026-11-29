
import re
import pytest
from playwright.sync_api import expect
from pages.base_page import NAV_ITEMS
from pages.login_page import LoginPage
from utilities.config import BASE_URL
from utilities.money import format_minor

pytestmark = pytest.mark.regression


class TestDashboardPositive:
    pytestmark = pytest.mark.positive

    # בדיקה שהדשבורד נטען ומציג הודעת פתיחה, עסקאות והתראות אחרונות
    @pytest.mark.smoke
    def test_dashboard_loads_with_welcome_message(self, dashboard_page):
        dashboard_page.expect_loaded()
        expect(dashboard_page.welcome).to_be_visible()
        expect(dashboard_page.recent_transactions).to_be_visible()
        expect(dashboard_page.recent_notifications).to_be_visible()

    # בדיקה שהיתרה הכוללת בדשבורד תואמת לנתוני השרת
    def test_total_balance_matches_server(self, dashboard_page, api_user1):
        total = format_minor(api_user1.wallet_summary()["total_minor"])
        expect(dashboard_page.total_balance).to_contain_text(
            re.compile(rf"[₪$€£]\s?{re.escape(total)}")
        )

    # בדיקה שמספר כרטיסי הארנקים בדשבורד תואם למספר הארנקים בשרת
    def test_wallet_cards_match_server(self, dashboard_page, api_user1):
        expect(dashboard_page.wallet_cards).to_have_count(len(api_user1.wallets()))

    # בדיקה שכרטיס שערי המטבע מציג את זמן העדכון האחרון
    def test_rates_card_shows_last_update_time(self, dashboard_page):
        expect(dashboard_page.rates_card).to_contain_text("Last updated")
        expect(dashboard_page.rates_card).to_contain_text(re.compile(r"\d{1,2}:\d{2}"))

    # בדיקה שכל שמונת הקישורים בתפריט הניווט מוצגים
    def test_sidebar_contains_all_eight_sections(self, dashboard_page):
        for label in NAV_ITEMS:
            expect(dashboard_page.nav_link(label).first).to_be_visible()


class TestDashboardNegative:
    pytestmark = pytest.mark.negative

    # בדיקה שמשתמש לא מחובר מועבר לדף ההתחברות
    def test_anonymous_visitor_is_redirected_to_login(self, page):
        page.goto("/")
        expect(page).to_have_url(re.compile(r"/login$"))
        LoginPage(page).expect_loaded()

    # בדיקה שמשתמש מחובר שמנסה לפתוח כתובת לא קיימת מועבר לדשבורד
    def test_unknown_route_redirects_signed_in_user_to_dashboard(self, user1_page):
        user1_page.goto("/this-page-does-not-exist")
        expect(user1_page).to_have_url(BASE_URL + "/")

    # בדיקה שמשתמש מחובר שמנסה להיכנס שוב לדף ההתחברות מוחזר לדשבורד
    def test_signed_in_user_cannot_open_login_page(self, user1_page):
        user1_page.goto("/login")
        expect(user1_page).to_have_url(BASE_URL + "/")
