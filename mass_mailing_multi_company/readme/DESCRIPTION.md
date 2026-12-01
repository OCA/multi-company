This module adds the company_id field to the models mailing.mailing,
mailing.list, mailing.contact and mailing.subscription. It also ensures
that the lists available for selection in the mailing.mailing and
mailing.contact forms are restricted by the company_id value. When a
company is set on a mailing, only the recipients of that company or
without company are counted and sent to (for recipient models that have
a company field). The company filter is part of the recipients domain,
so A/B testing samples are taken among the filtered recipients.
