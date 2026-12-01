# Copyright 2026 Ángel Rivas <angel.rivas@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    with_vat_prorate = fields.Boolean(
        compute="_compute_with_vat_prorate",
        store=True,
        readonly=False,
        copy=False,
    )

    @api.depends("order_id.prorate_id", "company_id")
    def _compute_with_vat_prorate(self):
        for rec in self:
            rec.with_vat_prorate = rec.company_id.with_vat_prorate and (
                rec.order_id.prorate_id.type == "general"
                or rec.order_id.prorate_id.special_vat_prorate_default
            )

    def _prepare_account_move_line(self, move=False):
        res = super()._prepare_account_move_line(move)
        if self.order_id.with_special_vat_prorate:
            res["with_vat_prorate"] = self.with_vat_prorate
        return res
