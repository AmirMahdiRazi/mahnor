"""
تست مسیرهای مالی کیف پول:
- واریز (تأیید / رد)
- برداشت (ثبت، تأیید، رد و بازگشت موجودی)
- تبدیل نقد → طلا
- تبدیل طلا → نقد
"""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import transaction
from django.test import TestCase
from django.utils import timezone

from accounts.convert_service import (
    approve_convert,
    create_convert_request,
    reject_convert,
)
from accounts.gold_to_cash_service import (
    approve_gold_to_cash,
    create_gold_to_cash_request,
    reject_gold_to_cash,
)
from accounts.models import (
    SiteSettings,
    Wallet,
    WalletConvert,
    WalletDeposit,
    WalletGoldToCash,
    WalletWithdraw,
    generate_deposit_ref_code,
    generate_withdraw_ref_code,
)
from accounts.site_settings import get_site_settings

User = get_user_model()

# قیمت ثابت هر گرم طلای ۱۸ به ریال (برای تست)
GOLD_PRICE_RIAL = 50_000_000


class WalletBaseTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            mobile="09121111111",
            password="TestPass123",
            first_name="علی",
            last_name="تستی",
        )
        self.wallet, _ = Wallet.objects.get_or_create(user=self.user)
        # تنظیمات سایت با حداقل‌های پایین برای تست راحت
        settings_obj = get_site_settings()
        settings_obj.convert_fee_percent = Decimal("3.00")
        settings_obj.convert_min_rial = 1_000_000
        settings_obj.gold_to_cash_fee_percent = Decimal("5.00")
        settings_obj.gold_to_cash_min_rial = 1_000_000
        settings_obj.save()


class DepositApproveRejectTests(WalletBaseTestCase):
    """شبیه‌سازی منطق تأیید/رد واریز (همان الگوی staff/admin)."""

    def _make_pending_deposit(self, amount: int = 10_000_000) -> WalletDeposit:
        return WalletDeposit.objects.create(
            user=self.user,
            amount=amount,
            ref_code=generate_deposit_ref_code(),
            status=WalletDeposit.STATUS_PENDING,
            card_number="6037-9975-1234-5678",
            expires_at=timezone.now() + timezone.timedelta(minutes=5),
            submitted_at=timezone.now(),
        )

    def test_approve_deposit_credits_wallet(self):
        deposit = self._make_pending_deposit(10_000_000)
        self.assertEqual(int(self.wallet.balance), 0)

        with transaction.atomic():
            deposit = WalletDeposit.objects.select_for_update().get(pk=deposit.pk)
            wallet = Wallet.objects.select_for_update().get(pk=self.wallet.pk)
            wallet.balance = int(wallet.balance) + int(deposit.amount)
            wallet.save(update_fields=["balance", "updated_at"])
            deposit.status = WalletDeposit.STATUS_APPROVED
            deposit.reviewed_at = timezone.now()
            deposit.save(update_fields=["status", "reviewed_at"])

        self.wallet.refresh_from_db()
        deposit.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 10_000_000)
        self.assertEqual(deposit.status, WalletDeposit.STATUS_APPROVED)
        self.assertIsNotNone(deposit.reviewed_at)

    def test_reject_deposit_does_not_credit_wallet(self):
        deposit = self._make_pending_deposit(7_000_000)

        deposit.status = WalletDeposit.STATUS_REJECTED
        deposit.reviewed_at = timezone.now()
        deposit.admin_note = "رسید نامعتبر"
        deposit.save(update_fields=["status", "reviewed_at", "admin_note"])

        self.wallet.refresh_from_db()
        deposit.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 0)
        self.assertEqual(deposit.status, WalletDeposit.STATUS_REJECTED)
        self.assertEqual(deposit.admin_note, "رسید نامعتبر")

    def test_approve_non_pending_is_skipped(self):
        deposit = self._make_pending_deposit(5_000_000)
        deposit.status = WalletDeposit.STATUS_APPROVED
        deposit.save(update_fields=["status"])

        # تلاش دوباره برای شارژ نباید موجودی را دوبار زیاد کند
        if deposit.status == WalletDeposit.STATUS_PENDING:
            self.wallet.balance = int(self.wallet.balance) + int(deposit.amount)
            self.wallet.save(update_fields=["balance"])

        self.wallet.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 0)


class WithdrawTests(WalletBaseTestCase):
    def setUp(self):
        super().setUp()
        self.wallet.balance = 20_000_000
        self.wallet.save(update_fields=["balance", "updated_at"])

    def test_create_withdraw_holds_balance(self):
        amount = 5_000_000
        with transaction.atomic():
            wallet = Wallet.objects.select_for_update().get(pk=self.wallet.pk)
            self.assertGreaterEqual(int(wallet.balance), amount)
            wallet.balance = int(wallet.balance) - amount
            wallet.save(update_fields=["balance", "updated_at"])
            withdraw = WalletWithdraw.objects.create(
                user=self.user,
                amount=amount,
                ref_code=generate_withdraw_ref_code(),
                status=WalletWithdraw.STATUS_PENDING,
                card_number="6037-9975-1111-2222",
                balance_held=True,
            )

        self.wallet.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 15_000_000)
        self.assertEqual(withdraw.status, WalletWithdraw.STATUS_PENDING)
        self.assertTrue(withdraw.balance_held)

    def test_approve_withdraw_keeps_balance_deducted(self):
        amount = 4_000_000
        with transaction.atomic():
            wallet = Wallet.objects.select_for_update().get(pk=self.wallet.pk)
            wallet.balance = int(wallet.balance) - amount
            wallet.save(update_fields=["balance", "updated_at"])
            withdraw = WalletWithdraw.objects.create(
                user=self.user,
                amount=amount,
                ref_code=generate_withdraw_ref_code(),
                status=WalletWithdraw.STATUS_PENDING,
                card_number="6037-9975-1111-2222",
                balance_held=True,
            )

        # تأیید: فقط وضعیت عوض می‌شود؛ پول برنمی‌گردد
        withdraw.status = WalletWithdraw.STATUS_APPROVED
        withdraw.reviewed_at = timezone.now()
        withdraw.balance_held = False
        withdraw.save(update_fields=["status", "reviewed_at", "balance_held"])

        self.wallet.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 16_000_000)
        withdraw.refresh_from_db()
        self.assertEqual(withdraw.status, WalletWithdraw.STATUS_APPROVED)

    def test_reject_withdraw_refunds_balance(self):
        amount = 6_000_000
        with transaction.atomic():
            wallet = Wallet.objects.select_for_update().get(pk=self.wallet.pk)
            wallet.balance = int(wallet.balance) - amount
            wallet.save(update_fields=["balance", "updated_at"])
            withdraw = WalletWithdraw.objects.create(
                user=self.user,
                amount=amount,
                ref_code=generate_withdraw_ref_code(),
                status=WalletWithdraw.STATUS_PENDING,
                card_number="6037-9975-1111-2222",
                balance_held=True,
            )

        with transaction.atomic():
            withdraw = WalletWithdraw.objects.select_for_update().get(pk=withdraw.pk)
            if withdraw.balance_held:
                wallet = Wallet.objects.select_for_update().get(pk=self.wallet.pk)
                wallet.balance = int(wallet.balance) + int(withdraw.amount)
                wallet.save(update_fields=["balance", "updated_at"])
            withdraw.status = WalletWithdraw.STATUS_REJECTED
            withdraw.reviewed_at = timezone.now()
            withdraw.balance_held = False
            withdraw.save(update_fields=["status", "reviewed_at", "balance_held"])

        self.wallet.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 20_000_000)
        withdraw.refresh_from_db()
        self.assertEqual(withdraw.status, WalletWithdraw.STATUS_REJECTED)
        self.assertFalse(withdraw.balance_held)


class ConvertCashToGoldTests(WalletBaseTestCase):
    def setUp(self):
        super().setUp()
        self.wallet.balance = 100_000_000
        self.wallet.save(update_fields=["balance", "updated_at"])

    @patch("accounts.convert_service.get_live_gold_18_per_gram", return_value=GOLD_PRICE_RIAL)
    def test_create_convert_holds_cash(self, _mock):
        amount = 50_000_000
        convert = create_convert_request(user=self.user, amount_rial=amount)

        self.wallet.refresh_from_db()
        self.assertEqual(int(self.wallet.balance), 50_000_000)
        self.assertEqual(convert.status, WalletConvert.STATUS_PENDING)
        self.assertTrue(convert.balance_held)
        self.assertEqual(int(convert.amount_rial), amount)
        # کارمزد ۳٪ → خالص ۴۸_۵۰۰_۰۰۰ → گرم = 48500000/50000000 = 0.970
        self.assertEqual(convert.gold_grams, Decimal("0.970"))

    @patch("accounts.convert_service.get_live_gold_18_per_gram", return_value=GOLD_PRICE_RIAL)
    def test_approve_convert_adds_melted_gold(self, _mock):
        convert = create_convert_request(user=self.user, amount_rial=50_000_000)
        grams = convert.gold_grams

        approve_convert(convert)

        self.wallet.refresh_from_db()
        convert.refresh_from_db()
        self.assertEqual(convert.status, WalletConvert.STATUS_APPROVED)
        self.assertFalse(convert.balance_held)
        self.assertEqual(Decimal(self.wallet.melted_gold), grams)
        # نقد برنمی‌گردد
        self.assertEqual(int(self.wallet.balance), 50_000_000)

    @patch("accounts.convert_service.get_live_gold_18_per_gram", return_value=GOLD_PRICE_RIAL)
    def test_reject_convert_refunds_cash(self, _mock):
        convert = create_convert_request(user=self.user, amount_rial=50_000_000)

        reject_convert(convert, admin_note="نرخ منقضی")

        self.wallet.refresh_from_db()
        convert.refresh_from_db()
        self.assertEqual(convert.status, WalletConvert.STATUS_REJECTED)
        self.assertFalse(convert.balance_held)
        self.assertEqual(int(self.wallet.balance), 100_000_000)
        self.assertEqual(Decimal(self.wallet.melted_gold), Decimal("0"))

    @patch("accounts.convert_service.get_live_gold_18_per_gram", return_value=GOLD_PRICE_RIAL)
    def test_convert_insufficient_balance(self, _mock):
        self.wallet.balance = 500_000
        self.wallet.save(update_fields=["balance"])
        with self.assertRaises(ValueError):
            create_convert_request(user=self.user, amount_rial=50_000_000)

    @patch("accounts.convert_service.get_live_gold_18_per_gram", return_value=None)
    def test_convert_without_gold_price(self, _mock):
        with self.assertRaises(ValueError):
            create_convert_request(user=self.user, amount_rial=50_000_000)


class ConvertGoldToCashTests(WalletBaseTestCase):
    def setUp(self):
        super().setUp()
        self.wallet.melted_gold = Decimal("2.000")
        self.wallet.balance = 0
        self.wallet.save(update_fields=["melted_gold", "balance", "updated_at"])

    @patch(
        "accounts.gold_to_cash_service.get_live_gold_18_per_gram",
        return_value=GOLD_PRICE_RIAL,
    )
    def test_create_gold_to_cash_holds_gold(self, _mock):
        row = create_gold_to_cash_request(
            user=self.user,
            gold_grams=Decimal("1.000"),
        )

        self.wallet.refresh_from_db()
        self.assertEqual(Decimal(self.wallet.melted_gold), Decimal("1.000"))
        self.assertEqual(row.status, WalletGoldToCash.STATUS_PENDING)
        self.assertTrue(row.gold_held)
        # ۱ گرم × ۵۰M = ۵۰M ناخالص؛ کارمزد ۵٪ = ۲.۵M؛ خالص ۴۷.۵M
        self.assertEqual(int(row.gross_rial), 50_000_000)
        self.assertEqual(int(row.fee_rial), 2_500_000)
        self.assertEqual(int(row.net_rial), 47_500_000)

    @patch(
        "accounts.gold_to_cash_service.get_live_gold_18_per_gram",
        return_value=GOLD_PRICE_RIAL,
    )
    def test_approve_gold_to_cash_credits_balance(self, _mock):
        row = create_gold_to_cash_request(
            user=self.user,
            gold_grams=Decimal("1.000"),
        )
        net = int(row.net_rial)

        approve_gold_to_cash(row)

        self.wallet.refresh_from_db()
        row.refresh_from_db()
        self.assertEqual(row.status, WalletGoldToCash.STATUS_APPROVED)
        self.assertFalse(row.gold_held)
        self.assertEqual(int(self.wallet.balance), net)
        self.assertEqual(Decimal(self.wallet.melted_gold), Decimal("1.000"))

    @patch(
        "accounts.gold_to_cash_service.get_live_gold_18_per_gram",
        return_value=GOLD_PRICE_RIAL,
    )
    def test_reject_gold_to_cash_refunds_gold(self, _mock):
        row = create_gold_to_cash_request(
            user=self.user,
            gold_grams=Decimal("1.000"),
        )

        reject_gold_to_cash(row, admin_note="لغو کاربر")

        self.wallet.refresh_from_db()
        row.refresh_from_db()
        self.assertEqual(row.status, WalletGoldToCash.STATUS_REJECTED)
        self.assertFalse(row.gold_held)
        self.assertEqual(Decimal(self.wallet.melted_gold), Decimal("2.000"))
        self.assertEqual(int(self.wallet.balance), 0)

    @patch(
        "accounts.gold_to_cash_service.get_live_gold_18_per_gram",
        return_value=GOLD_PRICE_RIAL,
    )
    def test_gold_to_cash_insufficient_grams(self, _mock):
        with self.assertRaises(ValueError):
            create_gold_to_cash_request(
                user=self.user,
                gold_grams=Decimal("5.000"),
            )
