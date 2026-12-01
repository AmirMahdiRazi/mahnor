from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from products.models import Category, Product

from .models import Order
from .services import (
    EmptyCartError,
    OrderError,
    add_product_to_cart,
    cancel_order_and_restock,
    confirm_order,
    create_order_from_cart,
    deliver_order,
    get_or_create_cart,
)

User = get_user_model()

# قیمت هر گرم طلای ۱۸ به ریال — mock برای مستقل بودن از Redis
GOLD_PRICE_RIAL = 50_000_000


class OrderServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(mobile="09120000001", password="TestPass123")
        self.staff = User.objects.create_user(
            mobile="09120000002",
            password="TestPass123",
            is_staff=True,
        )
        self.category = Category.objects.create(name="انگشتر", slug="ring")
        self.product = Product.objects.create(
            category=self.category,
            name="انگشتر تست",
            weight=Decimal("2.500"),
            code="T-001",
            wage=5_000_000,  # ریال
            karat=18,
            is_active=True,
        )

    def _add_and_order(self, product=None, note=""):
        product = product or self.product
        cart = get_or_create_cart(self.user)
        with patch(
            "products.models.get_live_gold_18_per_gram",
            return_value=GOLD_PRICE_RIAL,
        ), patch(
            "gold.pricing.get_live_gold_18_per_gram",
            return_value=GOLD_PRICE_RIAL,
        ):
            # Product._gold_price_per_gram imports from gold.pricing
            with patch.object(
                Product,
                "_gold_price_per_gram",
                return_value=GOLD_PRICE_RIAL,
            ):
                add_product_to_cart(cart, product)
                order = create_order_from_cart(cart, note=note)
        return order

    def test_create_order_from_cart(self):
        order = self._add_and_order(note="تست")

        self.assertEqual(order.user, self.user)
        self.assertEqual(order.status, Order.STATUS_PENDING)
        self.assertEqual(order.user_order_number, 1)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(get_or_create_cart(self.user).items.count(), 0)

        self.product.refresh_from_db()
        self.assertFalse(self.product.is_active)

        # قیمت قفل‌شده: ۲.۵ گرم × ۵۰M + ۵M اجرت = ۱۳۰M ریال
        expected = int(Decimal("2.500") * GOLD_PRICE_RIAL) + 5_000_000
        self.assertEqual(order.total_amount, expected)

    def test_empty_cart_raises(self):
        cart = get_or_create_cart(self.user)
        with self.assertRaises(EmptyCartError):
            create_order_from_cart(cart)

    def test_user_order_numbers_are_sequential(self):
        order1 = self._add_and_order()

        product2 = Product.objects.create(
            category=self.category,
            name="گوشواره تست",
            weight=Decimal("1.100"),
            code="T-002",
            wage=3_000_000,
            karat=18,
            is_active=True,
        )
        order2 = self._add_and_order(product=product2)

        self.assertEqual(order1.user_order_number, 1)
        self.assertEqual(order2.user_order_number, 2)

    def test_confirm_and_deliver_with_pickup_code(self):
        order = self._add_and_order()

        code = confirm_order(order)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)
        self.assertEqual(order.pickup_code, code)
        self.assertEqual(len(code), 6)

        deliver_order(order, self.staff, code)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_DELIVERED)
        self.assertEqual(order.delivered_by_id, self.staff.id)

    def test_wrong_pickup_code(self):
        order = self._add_and_order()
        confirm_order(order)

        with self.assertRaises(OrderError):
            deliver_order(order, self.staff, "000000")

    def test_cancel_pending_restocks_product(self):
        order = self._add_and_order()

        cancel_order_and_restock(order)
        order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertTrue(self.product.is_active)

    def test_cancel_confirmed_also_restocks(self):
        """سرویس اجازه لغو confirmed را می‌دهد (برخلاف can_cancel)."""
        order = self._add_and_order()
        confirm_order(order)

        cancel_order_and_restock(order, by_staff=True, note="لغو پرسنل")
        order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertTrue(self.product.is_active)

    def test_cannot_cancel_delivered(self):
        order = self._add_and_order()
        code = confirm_order(order)
        deliver_order(order, self.staff, code)

        with self.assertRaises(Exception):
            cancel_order_and_restock(order)

    def test_add_to_cart_without_gold_price_fails(self):
        cart = get_or_create_cart(self.user)
        with patch.object(Product, "_gold_price_per_gram", return_value=None):
            with self.assertRaises(OrderError):
                add_product_to_cart(cart, self.product)

    def test_can_cancel_property_only_pending(self):
        order = self._add_and_order()
        self.assertTrue(order.can_cancel)

        confirm_order(order)
        order.refresh_from_db()
        self.assertFalse(order.can_cancel)
