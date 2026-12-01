# Copyright 2026 Ángel Rivas <angel.rivas@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Spanish VAT Prorate - Purchase",
    "summary": "Manage special VAT prorate from purchase order lines",
    "version": "18.0.1.0.0",
    "category": "Purchase",
    "website": "https://github.com/sygel-technology/sy-l10n-spain",
    "author": "Sygel",
    "depends": [
        "l10n_es_vat_prorate",
        "purchase",
    ],
    "data": [
        "views/purchase_order_views.xml",
    ],
    "license": "AGPL-3",
    "installable": True,
}
