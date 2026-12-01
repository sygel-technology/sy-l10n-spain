# Copyright 2026 Ángel Rivas <angel.rivas@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    prorate_id = fields.Many2one(
        comodel_name="res.company.vat.prorate",
        compute="_compute_prorate_id",
        store=True,
        copy=False,
    )
    with_special_vat_prorate = fields.Boolean(
        compute="_compute_prorate_id",
        store=True,
        copy=False,
    )

    @api.depends("company_id", "date_order")
    def _compute_prorate_id(self):
        self.prorate_id = False
        self.with_special_vat_prorate = False
        for rec in self:
            if rec.company_id.with_vat_prorate:
                prorate_date = (
                    rec.date_order.date() if rec.date_order else fields.Date.today()
                )
                rec.prorate_id = rec.company_id.get_prorate(prorate_date)
                rec.with_special_vat_prorate = rec.prorate_id.type == "special"
