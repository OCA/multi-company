import {registry} from "@web/core/registry";
import {usePopover} from "@web/core/popover/popover_hook";
import {Component} from "@odoo/owl";
import {deserializeDate, formatDate} from "@web/core/l10n/dates";
import {formatFloat} from "@web/views/fields/formatters";
import {standardWidgetProps} from "@web/views/widgets/standard_widget_props";

export class QtySupplierPopover extends Component {
    static template = "purchase_order_line_display_supplier_stock.QtySupplierPopover";
    static props = {
        record: Object,
        close: Function,
    };

    get qty() {
        return formatFloat(this.props.record.data.qty_supplier_widget_data.qty);
    }

    get date() {
        return formatDate(
            deserializeDate(this.props.record.data.qty_supplier_widget_data.date)
        );
    }
}

export class QtySupplierWidget extends Component {
    static template = "purchase_order_line_display_supplier_stock.QtySupplier";
    static props = {...standardWidgetProps};
    setup() {
        this.popover = usePopover(QtySupplierPopover, {
            position: "top",
        });
    }
    showPopup(ev) {
        this.popover.open(ev.currentTarget, {
            record: this.props.record,
        });
    }
}

export const qtySupplierWidget = {
    component: QtySupplierWidget,
    fieldDependencies: [
        {name: "display_qty_supplier_widget", type: "boolean"},
        {name: "qty_supplier_issue", type: "boolean"},
        {name: "qty_supplier_widget_data", type: "binary"},
    ],
};
registry.category("view_widgets").add("qty_supplier_widget", qtySupplierWidget);
