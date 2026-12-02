
import re

import pytest
from playwright.sync_api import expect
from utilities.data import unknown_email
from utilities.transaction_api import send_funds
from pages.send_money_page import SendMoneyPage



class TestSendMoneyPositive:
    pytestmark = pytest.mark.positive

    # Verifies a registered recipient is found and their card displays the lowercase email.
    @pytest.mark.smoke
    def test_registered_recipient_is_found(self, send_page, user2_email):
        send_page.expect_loaded()
        send_page.find_recipient(user2_email.upper())
        expect(send_page.recipient_card).to_contain_text(user2_email.lower())

    # Verifies the transfer review step displays formatted send/receive amounts and an exchange rate line.
    def test_review_step_shows_amount_and_rate(self, send_page, user2_email):
        send_page.find_recipient(user2_email).continue_to_amount()
        send_page.enter_amount_and_review("1")
        expect(send_page.summary).to_be_visible()
        expect(send_page.summary_send).to_contain_text(re.compile(r"[\d,]+\.\d{2}"))
        expect(send_page.summary_receive).to_contain_text(re.compile(r"[\d,]+\.\d{2}"))
        expect(send_page.summary_rate).to_have_text(
            re.compile(r"No conversion \(same currency\)|1 [A-Z]{3} = [\d.]+ [A-Z]{3}")
        )

    # Verifies cancelling the confirmation dialog keeps the summary visible and leaves wallet balances unchanged.
    def test_cancelling_the_confirmation_does_not_send_money(self, send_page, user2_email, api_user1):
        before = api_user1.wallets()
        send_page.find_recipient(user2_email).continue_to_amount()
        send_page.enter_amount_and_review("1")
        send_page.cancel_confirmation()
        expect(send_page.success).to_have_count(0)
        expect(send_page.summary).to_be_visible()
        assert api_user1.wallets() == before

    # Verifies an API transfer records a new transaction and updates both sender and recipient balances.
    @pytest.mark.nightly
    def test_full_transfer_api(self, api_user1, api_user2, user2_email):
        sender_before = api_user1.wallets()
        recipient_before = api_user2.wallets()
        last_before = api_user1.latest_transaction()
        quote, result = send_funds(api_user1, user2_email.lower())
        txn = api_user1.latest_transaction()
        assert txn["id"] != (last_before or {}).get("id")
        assert txn["direction"] == "sent"
        assert txn["recipient_email"].lower() == user2_email.lower()
        assert txn["sending_amount_minor"] == 100

        send_ccy = txn["sending_currency"]
        recv_ccy = txn["receiving_currency"]
        
        assert send_ccy == quote["sending_currency"]
        assert recv_ccy == quote["receiving_currency"]

        assert txn["receiving_amount_minor"] == quote["receiving_amount_minor"]

        expected_amount = round(
            quote["sending_amount_minor"] * quote["exchange_rate"]
        )
        assert quote["receiving_amount_minor"] == expected_amount

        assert api_user1.wallets()[send_ccy] == (
            sender_before[send_ccy] - txn["sending_amount_minor"]
        )
        assert api_user2.wallets()[recv_ccy] == (
            recipient_before.get(recv_ccy, 0) + txn["receiving_amount_minor"]
        )


class TestSendMoneyNegative:
    pytestmark = pytest.mark.negative

    # Verifies an unregistered recipient email is rejected and no recipient card is shown.
    def test_unregistered_recipient_is_rejected(self, send_page):
        send_page.find_recipient(unknown_email())
        expect(send_page.text("No registered user found with this email address.")).to_be_visible()
        expect(send_page.recipient_card).to_have_count(0)

    # Verifies sending money to the current user's own email is rejected.
    def test_sending_to_yourself_is_rejected(self, send_page, user1_email):
        send_page.find_recipient(user1_email)
        expect(send_page.text("You cannot send money to yourself.")).to_be_visible()

    # Verifies a malformed recipient email address is rejected with a validation error.
    def test_malformed_recipient_email_is_rejected(self, send_page):
        send_page.find_recipient("not-an-email")
        expect(send_page.text("Enter a valid email address.")).to_be_visible()

    # Verifies a zero transfer amount is rejected with a validation error.
    def test_zero_amount_is_rejected(self, send_page, user2_email):
        send_page.find_recipient(user2_email).continue_to_amount()
        send_page.enter_amount_and_review("0")
        expect(send_page.text("Amount must be greater than zero.")).to_be_visible()

    # Verifies entering an amount above the highest available balance is rejected.
    def test_amount_above_balance_is_rejected(self, send_page, user2_email, api_user1):
      wallets = api_user1.wallets()
      highest_balance_minor = max(wallets.values(), default=0)
      above_balance_amount = (highest_balance_minor // 100) + 10
      send_page.find_recipient(user2_email).continue_to_amount()
      send_page.enter_amount_and_review(str(above_balance_amount))
      expect(send_page.text(re.compile(r"You only have .+ available\."))).to_be_visible()
