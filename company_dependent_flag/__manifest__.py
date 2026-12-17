{
    "name": "Company Dependent Flag",
    "author": "Akretion,Odoo Community Association (OCA)",
    "summary": "Apply css style to company dependent fields",
    "version": "16.0.2.0.0",
    "license": "AGPL-3",
    "maintainer": ["bealdav"],
    "website": "https://github.com/OCA/multi-company",
    "category": "web",
    "depends": ["web"],
    "data": [],
    "installable": True,
    "assets": {
        "web.assets_backend": [
            "company_dependent_flag/static/src/form_label.esm.js",
            "company_dependent_flag/static/src/form_label.xml",
            "company_dependent_flag/static/src/scss/company_dependent_flag.scss",
        ],
    },
}
