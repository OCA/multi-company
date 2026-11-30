/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {Dialog} from "@web/core/dialog/dialog";
import {registry} from "@web/core/registry";
import {session} from "@web/session";
import {useService} from "@web/core/utils/hooks";

export class SingleActiveCompanyDialog extends Component {
    setup() {
        this.env.dialogData.close = () => undefined;
        this.orm = useService("orm");
        this.companyService = useService("company");
        this.companies = this.companyService.allowedCompanyIds
            .map((companyId) => this.companyService.availableCompanies[companyId])
            .sort((companyA, companyB) => companyA.sequence - companyB.sequence);
        this.state = useState({
            selectedCompanyId: this.companyService.currentCompany.id,
            confirming: false,
        });
    }

    selectCompany(companyId) {
        this.state.selectedCompanyId = companyId;
    }

    async confirm() {
        if (!this.state.selectedCompanyId || this.state.confirming) {
            return;
        }
        this.state.confirming = true;
        try {
            await this.orm.call("res.users", "apply_single_active_company", [
                this.state.selectedCompanyId,
            ]);
            this.companyService.setCompanies("loginto", this.state.selectedCompanyId);
        } catch (error) {
            this.state.confirming = false;
            throw error;
        }
    }
}

SingleActiveCompanyDialog.template =
    "res_users_single_active_company.SingleActiveCompanyDialog";
SingleActiveCompanyDialog.components = {Dialog};
SingleActiveCompanyDialog.props = {
    close: Function,
};

export const singleActiveCompanyService = {
    dependencies: ["company", "dialog"],
    start(_env, {company, dialog}) {
        if (session.allow_single_company && company.allowedCompanyIds.length > 1) {
            dialog.add(SingleActiveCompanyDialog, {});
        }
    },
};

registry.category("services").add("single_active_company", singleActiveCompanyService);
