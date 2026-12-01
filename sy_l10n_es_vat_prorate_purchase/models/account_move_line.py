# Copyright 2026 Ángel Rivas <angel.rivas@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    @api.depends("purchase_line_id")
    def _compute_with_vat_prorate(self):
        res = super()._compute_with_vat_prorate()
        for rec in self:
            if (
                rec.move_id.state == "draft"
                and rec.purchase_line_id
                and rec.move_id.with_special_vat_prorate
                and rec.purchase_line_id.order_id.with_special_vat_prorate
            ):
                rec.with_vat_prorate = rec.purchase_line_id.with_vat_prorate
        return res
