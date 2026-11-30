# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, models
from odoo.fields import Domain


class MailMessage(models.Model):
    _inherit = "mail.message"

    @api.model_create_multi
    def create(self, vals_list):
        mail_server_model = self.env["ir.mail_server"].sudo()
        allowed_domain = mail_server_model._find_mail_server_allowed_domain()
        server_per_company = {}
        shared_servers = None
        for vals in vals_list:
            if vals.get("model") and vals.get("res_id"):
                current_object = self.env[vals["model"]].browse(vals["res_id"])
                if hasattr(current_object, "company_id") and current_object.company_id:
                    vals["record_company_id"] = current_object.company_id.id
            if not vals.get("record_company_id"):
                vals["record_company_id"] = self.env.company.id
            if not vals.get("mail_server_id"):
                company_id = vals["record_company_id"]
                if company_id not in server_per_company:
                    server_per_company[company_id] = mail_server_model.search(
                        Domain("company_id", "=", company_id) & allowed_domain,
                        order="sequence",
                        limit=1,
                    ).id
                mail_server_id = server_per_company[company_id]
                if not mail_server_id:
                    # No company server: choose among the servers without
                    # company, never among the other companies' servers
                    if shared_servers is None:
                        shared_servers = mail_server_model.search(
                            Domain("company_id", "=", False) & allowed_domain,
                            order="sequence",
                        )
                    if shared_servers:
                        mail_server = mail_server_model._find_mail_server(
                            vals.get("email_from"), mail_servers=shared_servers
                        )[0]
                        mail_server_id = mail_server.id if mail_server else False
                vals["mail_server_id"] = mail_server_id
        return super().create(vals_list)
