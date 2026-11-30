This module adds company_id to the models ir.mail_server and
mail.message. Also inherits mail.message create function to set the
company mail_server. When the company has no mail server of its own, a
server without company is used, matching the sender address when possible.

Personal (user-owned) outgoing mail servers are never selected as the
company server, as Odoo only allows their owner to send through them.
