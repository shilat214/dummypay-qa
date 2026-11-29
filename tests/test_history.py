
import re
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.regression

class TestHistoryPositive:
    pytestmark = pytest.mark.positive

    # בדיקה שדף היסטוריית העסקאות נטען בהצלחה
    @pytest.mark.smoke
    def test_history_page_loads(self, history_page):
        history_page.expect_loaded()

    # בדיקה שמספר העסקאות הכולל תואם למספר העסקאות בכל העמודים
    
    def test_transaction_count_is_correct(self, history_page):
        text = history_page.transaction_count.inner_text()
        expected_count = int(text.split()[0])
        actual_count = history_page.count_all_transactions()
        assert actual_count == expected_count

    # בדיקה שפתיחת עסקה מציגה את סוג העסקה והסכום שלה
    def test_transaction_details(self, history_page):
        history_page.choose_type("Sent")
        expect(history_page.rows.first).to_be_visible()
        amount = history_page.open_first_transaction()
        expect(history_page.detail).to_contain_text("Sent")
        expect(history_page.detail).to_contain_text(amount)

    # בדיקה שסינון לפי סוג מציג רק עסקאות מהסוג שנבחר
    @pytest.mark.parametrize("type_name", ["Sent", "Received"])
    def test_filter_by_type(self, history_page, type_name):
        history_page.choose_type(type_name)
        expect(history_page.rows.filter(has_not_text=type_name)).to_have_count(0)

    # בדיקה שבחירת מטבע מעדכנת את מסנן המטבע
    @pytest.mark.parametrize("currency", ["ILS", "USD", "EUR", "GBP"])
    def test_filter_by_currency(self, history_page, currency):
        history_page.choose_currency(currency)
        expect(history_page.currency_filter).to_contain_text(currency)

    # בדיקת באג ידוע: כפתור Clear לא מאפס את מסנן המטבע
    @pytest.mark.xfail(
        reason="BUG-HIS-01: Clear does not reset currency filter",
        strict=True
    )
    def test_clear_resets_currency_filter(self, history_page):
        history_page.choose_currency("USD")
        history_page.clear_button.click()
        expect(history_page.currency_filter).to_contain_text("All currencies")


class TestHistoryNegative:
    pytestmark = pytest.mark.negative

    # בדיקה שסינון לתאריך עתידי לא מציג עסקאות
    def test_future_date_has_no_transactions(self, history_page):
        history_page.from_date.fill("2099-01-01")
        expect(history_page.no_match).to_be_visible()

    # בדיקה שמשתמש לא מחובר מועבר לדף ההתחברות
    def test_history_requires_login(self, page):
        page.goto("/history")
        expect(page).to_have_url(re.compile(r"/login$"))

    # בדיקה שכפתור Clear מושבת כשלא נבחרו מסננים
    def test_clear_disabled_without_filters(self, history_page):
        expect(history_page.clear_button).to_be_disabled()
