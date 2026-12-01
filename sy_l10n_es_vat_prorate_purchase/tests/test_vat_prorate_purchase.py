# Copyright 2026 Ángel Rivas <angel.rivas@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date, timedelta

from odoo import Command, fields
from odoo.tests.common import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestVatProratePurchase(AccountTestInvoicingCommon):
    @classmethod
    @AccountTestInvoicingCommon.setup_chart_template("es_pymes")
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create(
                        {
                            "date": date(2000, 1, 1),
                            "type": "special",
                            "vat_prorate": 40,
                            "special_vat_prorate_default": True,
                        }
                    )
                ],
            }
        )
        cls.prorate = cls.company.get_prorate(fields.Date.today())
        cls.tax = cls.tax_purchase_a
        cls.tax.write(
            {
                "amount": 21,
                "with_vat_prorate": True,
            }
        )
        cls.product_a.purchase_method = "purchase"
        cls.product_b.purchase_method = "purchase"

    def _create_purchase_order(self):
        return self.env["purchase.order"].create(
            {
                "partner_id": self.partner_a.id,
                "company_id": self.company.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product_a.id,
                            "product_qty": 1,
                            "price_unit": 100,
                            "taxes_id": [Command.set(self.tax.ids)],
                        }
                    ),
                    Command.create(
                        {
                            "product_id": self.product_b.id,
                            "product_qty": 1,
                            "price_unit": 1000,
                            "taxes_id": [Command.set(self.tax.ids)],
                        }
                    ),
                ],
            }
        )

    def _create_invoice(self, purchase):
        if purchase.state in ("draft", "sent"):
            purchase.button_confirm()
        previous_invoices = purchase.invoice_ids
        purchase.action_create_invoice()
        invoice = purchase.invoice_ids - previous_invoices
        invoice.invoice_date = fields.Date.today()
        return invoice

    def test_purchase_without_vat_prorate(self):
        self.company.with_vat_prorate = False
        purchase = self._create_purchase_order()
        self.assertFalse(purchase.prorate_id)
        self.assertFalse(purchase.with_special_vat_prorate)
        self.assertFalse(purchase.order_line.filtered("with_vat_prorate"))

    def test_purchase_general_vat_prorate(self):
        self.prorate.type = "general"
        purchase = self._create_purchase_order()
        self.assertEqual(purchase.prorate_id, self.prorate)
        self.assertFalse(purchase.with_special_vat_prorate)
        self.assertTrue(all(purchase.order_line.mapped("with_vat_prorate")))

    def test_purchase_special_vat_prorate_default_true(self):
        purchase = self._create_purchase_order()
        self.assertEqual(purchase.prorate_id, self.prorate)
        self.assertTrue(purchase.with_special_vat_prorate)
        self.assertTrue(all(purchase.order_line.mapped("with_vat_prorate")))

    def test_purchase_special_vat_prorate_default_false(self):
        self.prorate.special_vat_prorate_default = False
        purchase = self._create_purchase_order()
        self.assertEqual(purchase.prorate_id, self.prorate)
        self.assertTrue(purchase.with_special_vat_prorate)
        self.assertFalse(purchase.order_line.filtered("with_vat_prorate"))

    def test_purchase_invoice_with_vat_prorate(self):
        purchase = self._create_purchase_order()
        invoice = self._create_invoice(purchase)
        self.assertTrue(invoice.with_special_vat_prorate)
        self.assertEqual(len(invoice.invoice_line_ids), 2)
        self.assertTrue(all(invoice.invoice_line_ids.mapped("with_vat_prorate")))

    def test_purchase_invoice_without_vat_prorate(self):
        purchase = self._create_purchase_order()
        purchase.order_line.with_vat_prorate = False
        invoice = self._create_invoice(purchase)
        self.assertTrue(invoice.with_special_vat_prorate)
        self.assertEqual(len(invoice.invoice_line_ids), 2)
        self.assertFalse(invoice.invoice_line_ids.filtered("with_vat_prorate"))

    def test_purchase_invoice_mixed_vat_prorate(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        self.assertTrue(invoice.with_special_vat_prorate)
        self.assertEqual(len(invoice.invoice_line_ids), 2)
        for line in invoice.invoice_line_ids:
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )

    def test_purchase_invoice_mixed_vat_prorate_amounts(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        tax_lines = invoice.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(sum(tax_lines.mapped("balance")), 105.0)
        self.assertAlmostEqual(sum(prorate_lines.mapped("balance")), 126.0)
        self.assertAlmostEqual(invoice.amount_untaxed, 1100.0)
        self.assertAlmostEqual(invoice.amount_tax, 231.0)
        self.assertAlmostEqual(invoice.amount_total, 1331.0)
        self.assertAlmostEqual(sum(invoice.line_ids.mapped("balance")), 0.0)
        invoice.action_post()
        self.assertEqual(invoice.state, "posted")

    def test_purchase_invoice_date_change(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        invoice.invoice_date = fields.Date.today() - timedelta(days=1)
        self.assertTrue(invoice.with_special_vat_prorate)
        self.assertEqual(len(invoice.invoice_line_ids), 2)
        for line in invoice.invoice_line_ids:
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )

    def test_purchase_invoice_partial_vat_prorate(self):
        purchase = self._create_purchase_order()
        purchase.order_line.product_qty = 2
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        invoice.invoice_line_ids.quantity = 1
        self.assertEqual(len(invoice.invoice_line_ids), 2)
        for line in invoice.invoice_line_ids:
            self.assertEqual(line.quantity, 1)
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )
        self.assertAlmostEqual(invoice.amount_untaxed, 1100.0)
        self.assertAlmostEqual(invoice.amount_tax, 231.0)
        self.assertAlmostEqual(invoice.amount_total, 1331.0)
        invoice.action_post()
        self.assertEqual(invoice.state, "posted")
        for line in purchase.order_line:
            self.assertEqual(line.qty_invoiced, 1)
            self.assertEqual(line.qty_to_invoice, 1)

    def test_purchase_invoice_second_partial_vat_prorate(self):
        purchase = self._create_purchase_order()
        purchase.order_line.product_qty = 2
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        first_invoice = self._create_invoice(purchase)
        first_invoice.invoice_line_ids.quantity = 1
        first_invoice.action_post()
        second_invoice = self._create_invoice(purchase)
        self.assertNotEqual(first_invoice, second_invoice)
        self.assertEqual(len(purchase.invoice_ids), 2)
        self.assertEqual(len(second_invoice.invoice_line_ids), 2)
        for line in second_invoice.invoice_line_ids:
            self.assertEqual(line.quantity, 1)
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )
        tax_lines = second_invoice.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = second_invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, 105.0)
        self.assertAlmostEqual(prorate_lines.balance, 126.0)
        self.assertAlmostEqual(second_invoice.amount_total, 1331.0)
        second_invoice.action_post()
        self.assertEqual(first_invoice.state, "posted")
        self.assertEqual(second_invoice.state, "posted")
        self.assertAlmostEqual(first_invoice.amount_total, 1331.0)
        for line in purchase.order_line:
            self.assertEqual(line.qty_invoiced, 2)
            self.assertEqual(line.qty_to_invoice, 0)

    def test_purchase_invoice_increase_quantity(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        first_invoice = self._create_invoice(purchase)
        first_invoice.action_post()
        for line in purchase.order_line:
            self.assertEqual(line.qty_to_invoice, 0)
        purchase.order_line.product_qty = 2
        for line in purchase.order_line:
            self.assertEqual(line.qty_to_invoice, 1)
        second_invoice = self._create_invoice(purchase)
        self.assertEqual(len(purchase.invoice_ids), 2)
        self.assertEqual(len(second_invoice.invoice_line_ids), 2)
        for line in second_invoice.invoice_line_ids:
            self.assertEqual(line.quantity, 1)
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )
        self.assertAlmostEqual(second_invoice.amount_total, 1331.0)
        second_invoice.action_post()
        self.assertEqual(first_invoice.state, "posted")
        self.assertEqual(second_invoice.state, "posted")
        self.assertAlmostEqual(first_invoice.amount_total, 1331.0)
        for line in purchase.order_line:
            self.assertEqual(line.qty_invoiced, 2)
            self.assertEqual(line.qty_to_invoice, 0)

    def test_purchase_invoice_refund(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        invoice.action_post()
        refund = invoice._reverse_moves(
            default_values_list=[{"invoice_date": fields.Date.today()}]
        )
        self.assertEqual(refund.move_type, "in_refund")
        self.assertEqual(refund.reversed_entry_id, invoice)
        self.assertEqual(len(refund.invoice_line_ids), 2)
        self.assertTrue(refund.with_special_vat_prorate)
        for line in refund.invoice_line_ids:
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )
        tax_lines = refund.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = refund.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, -105.0)
        self.assertAlmostEqual(prorate_lines.balance, -126.0)
        self.assertAlmostEqual(refund.amount_untaxed, 1100.0)
        self.assertAlmostEqual(refund.amount_tax, 231.0)
        self.assertAlmostEqual(refund.amount_total, 1331.0)
        self.assertAlmostEqual(sum(refund.line_ids.mapped("balance")), 0.0)
        refund.action_post()
        self.assertEqual(refund.state, "posted")

    def test_purchase_invoice_partial_refund(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        invoice.action_post()
        refund = invoice._reverse_moves(
            default_values_list=[{"invoice_date": fields.Date.today()}]
        )
        lines_to_remove = refund.invoice_line_ids.filtered(
            lambda line: not line.with_vat_prorate
        )
        refund.write(
            {
                "invoice_line_ids": [
                    Command.delete(line.id) for line in lines_to_remove
                ],
            }
        )
        self.assertEqual(len(refund.invoice_line_ids), 1)
        self.assertTrue(refund.invoice_line_ids.with_vat_prorate)
        tax_lines = refund.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = refund.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, -84.0)
        self.assertAlmostEqual(prorate_lines.balance, -126.0)
        self.assertAlmostEqual(refund.amount_untaxed, 1000.0)
        self.assertAlmostEqual(refund.amount_tax, 210.0)
        self.assertAlmostEqual(refund.amount_total, 1210.0)
        self.assertAlmostEqual(sum(refund.line_ids.mapped("balance")), 0.0)
        refund.action_post()
        self.assertEqual(refund.state, "posted")

    def test_purchase_invoice_partial_refund_without_prorate(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        invoice.action_post()
        refund = invoice._reverse_moves(
            default_values_list=[{"invoice_date": fields.Date.today()}]
        )
        lines_to_remove = refund.invoice_line_ids.filtered("with_vat_prorate")
        refund.write(
            {
                "invoice_line_ids": [
                    Command.delete(line.id) for line in lines_to_remove
                ],
            }
        )
        self.assertEqual(len(refund.invoice_line_ids), 1)
        self.assertFalse(refund.invoice_line_ids.with_vat_prorate)
        tax_lines = refund.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = refund.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertFalse(prorate_lines)
        self.assertAlmostEqual(tax_lines.balance, -21.0)
        self.assertAlmostEqual(refund.amount_untaxed, 100.0)
        self.assertAlmostEqual(refund.amount_tax, 21.0)
        self.assertAlmostEqual(refund.amount_total, 121.0)
        self.assertAlmostEqual(sum(refund.line_ids.mapped("balance")), 0.0)
        refund.action_post()
        self.assertEqual(refund.state, "posted")

    def test_purchase_change_vat_prorate_posted_invoice(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        invoice.action_post()
        purchase.order_line[0].with_vat_prorate = True
        purchase.order_line[1].with_vat_prorate = False
        self.assertEqual(invoice.state, "posted")
        line_a = invoice.invoice_line_ids.filtered(
            lambda line: line.product_id == self.product_a
        )
        line_b = invoice.invoice_line_ids.filtered(
            lambda line: line.product_id == self.product_b
        )
        self.assertFalse(line_a.with_vat_prorate)
        self.assertTrue(line_b.with_vat_prorate)
        tax_lines = invoice.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, 105.0)
        self.assertAlmostEqual(prorate_lines.balance, 126.0)
        self.assertAlmostEqual(invoice.amount_total, 1331.0)

    def test_purchase_change_vat_prorate_new_invoice(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        first_invoice = self._create_invoice(purchase)
        first_invoice.action_post()
        purchase.order_line[0].with_vat_prorate = True
        purchase.order_line[1].with_vat_prorate = False
        purchase.order_line.product_qty = 2
        second_invoice = self._create_invoice(purchase)
        self.assertEqual(len(purchase.invoice_ids), 2)
        self.assertEqual(len(second_invoice.invoice_line_ids), 2)
        for line in second_invoice.invoice_line_ids:
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(line.quantity, 1)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )
        tax_lines = second_invoice.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = second_invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, 218.4)
        self.assertAlmostEqual(prorate_lines.balance, 12.6)
        self.assertAlmostEqual(second_invoice.amount_total, 1331.0)
        second_invoice.action_post()
        self.assertEqual(first_invoice.state, "posted")
        self.assertEqual(second_invoice.state, "posted")
        first_prorate_lines = first_invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(first_prorate_lines), 1)
        self.assertAlmostEqual(first_prorate_lines.balance, 126.0)

    def test_purchase_change_vat_prorate_draft_invoice(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        purchase.order_line[0].with_vat_prorate = True
        purchase.order_line[1].with_vat_prorate = False
        self.assertEqual(invoice.state, "draft")
        line_a = invoice.invoice_line_ids.filtered(
            lambda line: line.product_id == self.product_a
        )
        line_b = invoice.invoice_line_ids.filtered(
            lambda line: line.product_id == self.product_b
        )
        self.assertFalse(line_a.with_vat_prorate)
        self.assertTrue(line_b.with_vat_prorate)
        tax_lines = invoice.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, 105.0)
        self.assertAlmostEqual(prorate_lines.balance, 126.0)
        self.assertAlmostEqual(invoice.amount_total, 1331.0)

    def test_purchase_change_vat_prorate_draft_invoice_recompute(self):
        purchase = self._create_purchase_order()
        purchase.order_line[0].with_vat_prorate = False
        purchase.order_line[1].with_vat_prorate = True
        invoice = self._create_invoice(purchase)
        purchase.order_line[0].with_vat_prorate = True
        purchase.order_line[1].with_vat_prorate = False
        invoice.invoice_date = fields.Date.today() - timedelta(days=1)
        self.assertEqual(invoice.state, "draft")
        self.assertTrue(invoice.with_special_vat_prorate)
        for line in invoice.invoice_line_ids:
            self.assertTrue(line.purchase_line_id)
            self.assertEqual(
                line.with_vat_prorate,
                line.purchase_line_id.with_vat_prorate,
            )
        tax_lines = invoice.line_ids.filtered(
            lambda line: line.tax_line_id == self.tax and not line.vat_prorate
        )
        prorate_lines = invoice.line_ids.filtered("vat_prorate")
        self.assertEqual(len(tax_lines), 1)
        self.assertEqual(len(prorate_lines), 1)
        self.assertAlmostEqual(tax_lines.balance, 218.4)
        self.assertAlmostEqual(prorate_lines.balance, 12.6)
        self.assertAlmostEqual(invoice.amount_total, 1331.0)
        self.assertAlmostEqual(sum(invoice.line_ids.mapped("balance")), 0.0)

    def test_purchase_vat_prorate_date(self):
        new_prorate = self.env["res.company.vat.prorate"].create(
            {
                "company_id": self.company.id,
                "date": date(2020, 1, 1),
                "type": "special",
                "vat_prorate": 60,
                "special_vat_prorate_default": False,
            }
        )
        purchase = self._create_purchase_order()
        purchase.date_order = "2019-12-31 12:00:00"
        self.assertEqual(purchase.prorate_id, self.prorate)
        self.assertTrue(purchase.with_special_vat_prorate)
        self.assertTrue(all(purchase.order_line.mapped("with_vat_prorate")))
        purchase.date_order = "2020-01-01 12:00:00"
        self.assertEqual(purchase.prorate_id, new_prorate)
        self.assertTrue(purchase.with_special_vat_prorate)
        self.assertFalse(purchase.order_line.filtered("with_vat_prorate"))

    def test_purchase_vat_prorate_multi_company(self):
        company_b = (
            self.env["res.company"]
            .sudo()
            .create(
                {
                    "name": "Test Company B",
                    "with_vat_prorate": True,
                    "vat_prorate_ids": [
                        Command.create(
                            {
                                "date": date(2000, 1, 1),
                                "type": "special",
                                "vat_prorate": 60,
                                "special_vat_prorate_default": False,
                            }
                        )
                    ],
                }
            )
        )
        prorate_b = company_b.get_prorate(fields.Date.today())
        purchase_a = self._create_purchase_order()
        purchase_b = (
            self.env["purchase.order"]
            .sudo()
            .with_company(company_b)
            .create(
                {
                    "partner_id": self.partner_a.id,
                    "company_id": company_b.id,
                }
            )
        )
        self.assertEqual(purchase_a.prorate_id, self.prorate)
        self.assertEqual(purchase_b.prorate_id, prorate_b)
        self.assertNotEqual(purchase_a.prorate_id, purchase_b.prorate_id)
        self.assertTrue(purchase_a.with_special_vat_prorate)
        self.assertTrue(purchase_b.with_special_vat_prorate)
        self.assertEqual(purchase_a.prorate_id.vat_prorate, 40)
        self.assertEqual(purchase_b.prorate_id.vat_prorate, 60)
        purchase_b.company_id.with_vat_prorate = False
        purchase_b.date_order = "2020-01-01 12:00:00"
        self.assertFalse(purchase_b.prorate_id)
        self.assertFalse(purchase_b.with_special_vat_prorate)
        self.assertEqual(purchase_a.prorate_id, self.prorate)
        self.assertTrue(purchase_a.with_special_vat_prorate)
