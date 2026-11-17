from decimal import Decimal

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
            wage=500000,
            karat=18,
            is_active=True,
        )

    def test_create_order_from_cart(self):
        cart = get_or_create_cart(self.user)
        add_product_to_cart(cart, self.product)

        order = create_order_from_cart(cart, note="تست")

        self.assertEqual(order.user, self.user)
        self.assertEqual(order.status, Order.STATUS_PENDING)
        self.assertEqual(order.user_order_number, 1)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(cart.items.count(), 0)

        self.product.refresh_from_db()
        self.assertFalse(self.product.is_active)

    def test_empty_cart_raises(self):
        cart = get_or_create_cart(self.user)
        with self.assertRaises(EmptyCartError):
            create_order_from_cart(cart)

    def test_user_order_numbers_are_sequential(self):
        cart = get_or_create_cart(self.user)
        add_product_to_cart(cart, self.product)
        order1 = create_order_from_cart(cart)

        product2 = Product.objects.create(
            category=self.category,
            name="گوشواره تست",
            weight=Decimal("1.100"),
            code="T-002",
            wage=300000,
            karat=18,
            is_active=True,
        )
        cart = get_or_create_cart(self.user)
        add_product_to_cart(cart, product2)
        order2 = create_order_from_cart(cart)

        self.assertEqual(order1.user_order_number, 1)
        self.assertEqual(order2.user_order_number, 2)

    def test_confirm_and_deliver_with_pickup_code(self):
        cart = get_or_create_cart(self.user)
        add_product_to_cart(cart, self.product)
        order = create_order_from_cart(cart)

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
        cart = get_or_create_cart(self.user)
        add_product_to_cart(cart, self.product)
        order = create_order_from_cart(cart)
        confirm_order(order)

        with self.assertRaises(OrderError):
            deliver_order(order, self.staff, "000000")

    def test_cancel_restocks_product(self):
        cart = get_or_create_cart(self.user)
        add_product_to_cart(cart, self.product)
        order = create_order_from_cart(cart)

        cancel_order_and_restock(order)
        order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertTrue(self.product.is_active)
