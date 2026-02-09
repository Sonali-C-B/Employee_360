/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart, onMounted } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class EmployeeClientAction extends Component {

    init() {
        this._super(...arguments);
        this.changeTab = this.changeTab.bind(this);
    }

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.actionService = useService("action");

        this.state = useState({
            employees: [],
            selectedEmployee: null,
            activeTab: "summary",
            userId: null,
            details: null,
            summary: [],
            orders: [],
            visits: null,
            lines: [],
            beats: [],
            beatCustomers: {},

            // Customer selection screen state
            showCustomerSelection: false,
            allCustomers: [],
            filteredCustomers: [],
            selectedCustomers: [],
            customerSearchText: "",
            selectedBeatId: null,
            availableBeats: [],
            existingBeatLineIds: [],
            pjp_next_start_date: null,

            // Filters
            searchByArea: "",
            searchByCity: "",
            searchByCategory: "",

            // Attendance
            attendanceRecords: [],
            attendanceFromDate: "",
            attendanceToDate: "",

            // Expenses
            expenseRecords: [],
            expenseFromDate: "",
            expenseToDate: "",
            expenseStatus: "all",
            filters: {customer: "", from_date: "", to_date: "", status: ""},


            showCalendarSelection: false,
            calendar: "",

            invoices: [],
            invoiceFilter : {customer: "", from_date: "", to_date: "", status: ""},
        });

        onWillStart(async () => {
            this.state.employees = await this.orm.searchRead(
                "hr.employee",
                [],
                ["name", "work_email", "work_phone"]
            );
        });

        onMounted(() => {
            if (this.state.activeTab === "pjp") {
                this.renderCharts();
            }
        });
    }

    async loadCalendarTwo() {
        this.state.calendar = this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "beat.module",
            views: [[false, "calendar"]],
            target: "inline"
        }, {
            onClose: () => {},
            replaceElement: this.el.querySelector("#month_calendar")
        });
    }


    async loadCalendar() {
        const el = document.getElementById("month_calendar");
        if (!el) return;
        const iframe = document.getElementById("month_calendar");
        iframe.src = `/beatcalendar?employee_id=${empId}`;
    }

    async selectEmployee(ev) {
        const id = parseInt(ev.target.value);
        this.state.selectedEmployee = id || null;
        this.state.filters = {customer: "", from_date: "", to_date: "", status: ""};
        if (!id) {
            this.state.details = null;
            this.state.summary = [];
            this.state.visits = [];
            this.state.userId = [];
            this.state.beats = [];
            this.state.beatCustomers = {};
            return;
        }
        const user_id = await this.orm.searchRead(
            "hr.employee",
            [["id", "=", this.state.selectedEmployee]],
            ["name", "work_email", "work_phone", "user_id"]
        );
        this.state.userId = user_id[0] || null;
        const user = user_id[0]?.user_id?.[0] || null;
        this.state.userId = null;
        this.state.userId = user;
        this.state.details = user_id[0] || null;
        await this.loadActiveTab();
    }

    async changeTab(tab) {
        this.state.activeTab = tab;
        this.state.showCustomerSelection = false; // Reset customer selection when changing tabs
        await this.loadActiveTab();
    }

    async loadActiveTab() {

        if (!this.state.selectedEmployee) return;

        if (this.state.activeTab === "details") {
            await this.loadDetails();
        } else if (this.state.activeTab === "summary") {
            await this.loadSummary();
        } else if (this.state.activeTab === "visits") {
            await this.loadVisits();
        } else if (this.state.activeTab === "pjp") {
            await this.loadPJP();
        } else if (this.state.activeTab === "incentives") {
            await this.loadIncentives();
        } else if (this.state.activeTab === "orders") {
            await this.loadOrders();
        } else if (this.state.activeTab === "attendance") {
            await this.loadAttendance();
        } else if (this.state.activeTab === "expenses") {
            await this.loadExpenses();
        }  else if (this.state.activeTab === "invoices") {
            await this.loadInvoices();
        }

    }

    async loadInvoices(){
        const invoiceData = await this.orm.searchRead(
            "account.move",
            [["invoice_user_id", "=", this.state.userId], ["invoice_user_id", "!=", false], ["move_type", "=", "out_invoice"]],
            ["name", "partner_id", "invoice_date", "state", "amount_total", "invoice_line_ids"]
        );
        const invoices = invoiceData.map(invoice => ({
            ...invoice,
            item_count: invoice.invoice_line_ids.length
        }));
        this.state.invoices = invoices || null;
    }

    async loadDetails() {
        const result = await this.orm.searchRead(
            "hr.employee",
            [["id", "=", this.state.selectedEmployee]],
            ["name", "work_email", "work_phone"]
        );
        this.state.detsils = result[0] || null;
    }

    async loadOrders() {
        const orderData = await this.orm.searchRead(
            "sale.order",
            [["user_id", "=", this.state.userId]],
            ["name", "partner_id", "date_order", "state", "amount_total", "order_line"]
        );
        const partnerIds = orderData.map(o => o.partner_id?.[0]).filter(Boolean);
        const partners = await this.orm.searchRead(
            "res.partner",
            [["id", "in", partnerIds]],
            ["email"]
        );
        const partnerEmailMap = Object.fromEntries(
            partners.map(p => [p.id, p.email])
        );
        const orders = orderData.map(order => ({
            ...order,
            partner_email: partnerEmailMap[order.partner_id?.[0]] || null,
            item_count: order.order_line.length
        }));
        this.state.orders = orders || null;
    }

    async applyOrderFilters() {
        const filters = this.state.filters;
        const results =  await this.orm.call("hr.employee", "get_sale_order_filtered_data", [this.state.selectedEmployee, this.state.filters]);
        this.state.orders = results || null;
    }


    async applyInvoiceFilters() {
        const filters = this.state.invoiceFilter;
        const results =  await this.orm.call("hr.employee", "get_account_filtered_data", [this.state.selectedEmployee, this.state.invoiceFilter]);
        this.state.invoices = results || null;
    }


    async loadSummary() {
        this.state.summary = {
            months: ["Jan", "Feb", "Mar", "Apr", "May"],
            values: [10, 25, 15, 40, 30],
            pie: [40, 30, 20, 10], // distribution
        };
        setTimeout(() => this.renderCharts(), 100);
    }

    async loadVisits() {
        this.state.visits = [];
    }

    async loadPJP() {
        try {
            const beats = await this.orm.searchRead(
                "beat.module",
                [["employee_id", "=", this.state.selectedEmployee]],
                ["name", "beat_number", "id", "customer_count"]
            );

            this.state.beats = beats.sort((a, b) => {
                const numA = a.beat_number || "";
                const numB = b.beat_number || "";
                return numA.localeCompare(numB);
            });

            const beatIds = beats.map(b => b.id);

            if (beatIds.length > 0) {
                const allBeatLines = await this.orm.searchRead(
                    "beat.line",
                    [["beat_id", "in", beatIds]],
                    ["id", "partner_id", "partner_phone", "partner_mobile", "partner_email", "sequence", "notes", "beat_id"]
                );

                const beatCustomers = {};
                for (const beat of this.state.beats) {
                    beatCustomers[beat.id] = allBeatLines
                        .filter(line => line.beat_id[0] === beat.id)
                        .sort((a, b) => (a.sequence || 0) - (b.sequence || 0));
                }
                this.state.beatCustomers = beatCustomers;
            } else {
                this.state.beatCustomers = {};
            }
        } catch (error) {
            console.error("Error loading PJP:", error);
            this.notification.add("Failed to load PJP data", {
                type: "danger",
            });
        }
    }

    async loadIncentives() {
        setTimeout(() => this.renderIncentiveMap(), 200);
    }

    async loadAttendance() {
        if (!this.state.selectedEmployee) return;

        try {
            // Set default date range (current month)
            const today = new Date();
            const firstDay = new Date(today.getFullYear(), today.getMonth(), 1);
            const lastDay = new Date(today.getFullYear(), today.getMonth() + 1, 0);

            this.state.attendanceFromDate = firstDay.toISOString().split('T')[0];
            this.state.attendanceToDate = lastDay.toISOString().split('T')[0];

            // Load attendance data
            await this.loadAttendanceData();
        } catch (error) {
            console.error("Error loading attendance:", error);
        }
    }

    async loadAttendanceData() {
        if (!this.state.selectedEmployee) return;

        try {
            const fromDate = this.state.attendanceFromDate || '';
            const toDate = this.state.attendanceToDate || '';

            const domain = [
                ["employee_id", "=", this.state.selectedEmployee]
            ];

            if (fromDate) {
                domain.push(["check_in", ">=", fromDate + " 00:00:00"]);
            }
            if (toDate) {
                domain.push(["check_in", "<=", toDate + " 23:59:59"]);
            }

            const attendanceRecords = await this.orm.searchRead(
                "hr.attendance",
                domain,
                ["check_in", "check_out", "worked_hours"],
                { order: "check_in desc" }
            );

            // Process attendance records
            this.state.attendanceRecords = attendanceRecords.map(record => {
                const checkIn = record.check_in ? new Date(record.check_in) : null;
                const checkOut = record.check_out ? new Date(record.check_out) : null;

                let status = "Present";
                let startTime = "";
                let endTime = "";
                let totalWorkingHrs = "";
                let workingDistance = "";

                if (checkIn) {
                    const dateStr = checkIn.toISOString().split('T')[0];
                    startTime = checkIn.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: true });

                    // Determine status based on day
                    const dayOfWeek = checkIn.getDay();
                    if (dayOfWeek === 0) {
                        status = "Holiday";
                    } else if (!checkOut && record.worked_hours === 0) {
                        status = "Leave";
                    } else {
                        status = "Present";
                    }

                    if (checkOut) {
                        endTime = checkOut.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: true });
                    }

                    if (record.worked_hours) {
                        const hours = Math.floor(record.worked_hours);
                        const minutes = Math.round((record.worked_hours - hours) * 60);
                        totalWorkingHrs = `${hours} hrs ${minutes} min`;
                    }

                    // Mock working distance
                    if (status === "Present" && record.worked_hours > 0) {
                        workingDistance = `${(record.worked_hours * 5).toFixed(0)} km`;
                    }

                    return {
                        id: record.id,
                        date: dateStr,
                        status: status,
                        startTime: startTime,
                        endTime: endTime,
                        totalWorkingHrs: totalWorkingHrs,
                        workingDistance: workingDistance
                    };
                }

                return null;
            }).filter(r => r !== null);

        } catch (error) {
            console.error("Error loading attendance data:", error);
            this.state.attendanceRecords = [];
        }
    }

    async loadExpenses() {
        if (!this.state.selectedEmployee) return;

        try {
            // Set default date range (current month)
            const today = new Date();
            const firstDay = new Date(today.getFullYear(), today.getMonth(), 1);
            const lastDay = new Date(today.getFullYear(), today.getMonth() + 1, 0);

            this.state.expenseFromDate = firstDay.toISOString().split('T')[0];
            this.state.expenseToDate = lastDay.toISOString().split('T')[0];
            this.state.expenseStatus = "all";

            // Load expense data
            await this.loadExpenseData();
        } catch (error) {
            console.error("Error loading expenses:", error);
        }
    }

    async loadExpenseData() {
        if (!this.state.selectedEmployee) return;

        try {
            const fromDate = this.state.expenseFromDate || '';
            const toDate = this.state.expenseToDate || '';
            const status = this.state.expenseStatus || 'all';

            const domain = [
                ["employee_id", "=", this.state.selectedEmployee]
            ];

            if (fromDate) {
                domain.push(["date", ">=", fromDate]);
            }
            if (toDate) {
                domain.push(["date", "<=", toDate]);
            }
            if (status && status !== "all") {
                domain.push(["state", "=", status]);
            }

            const expenseRecords = await this.orm.searchRead(
                "hr.expense",
                domain,
                ["name", "date", "state", "total_amount", "product_id"],
                { order: "date desc" }
            );

            // Group expenses by month
            const expensesByMonth = {};

            expenseRecords.forEach(record => {
                const date = new Date(record.date);
                const monthKey = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-01`;

                if (!expensesByMonth[monthKey]) {
                    expensesByMonth[monthKey] = {
                        month: monthKey,
                        status: this.getExpenseStatusLabel(record.state),
                        ta: 0,
                        da: 0,
                        other: 0,
                        totalAmt: 0
                    };
                }

                const amount = record.total_amount || 0;
                const productName = record.product_id ? record.product_id[1].toLowerCase() : '';

                // Categorize expenses
                if (productName.includes('travel') || productName.includes('ta')) {
                    expensesByMonth[monthKey].ta += amount;
                } else if (productName.includes('da') || productName.includes('allowance')) {
                    expensesByMonth[monthKey].da += amount;
                } else {
                    expensesByMonth[monthKey].other += amount;
                }

                expensesByMonth[monthKey].totalAmt += amount;
            });

            this.state.expenseRecords = Object.values(expensesByMonth).sort((a, b) =>
                new Date(b.month) - new Date(a.month)
            );

        } catch (error) {
            console.error("Error loading expense data:", error);
            this.state.expenseRecords = [];
        }
    }

    getExpenseStatusLabel(state) {
        const statusMap = {
            'draft': 'Not Submitted',
            'reported': 'Submitted',
            'approved': 'Approved',
            'done': 'Paid',
            'refused': 'Refused'
        };
        return statusMap[state] || 'Submitted';
    }

    async onAttendanceDateChange() {
        await this.loadAttendanceData();
    }

    async onExpenseDateChange() {
        await this.loadExpenseData();
    }

    async onExpenseStatusChange(ev) {
        this.state.expenseStatus = ev.target.value;
        await this.loadExpenseData();
    }

    async addBeat() {
        if (!this.state.selectedEmployee) {
            this.notification.add("Please select an employee first", {
                type: "warning",
            });
            return;
        }

        try {
            const employee = await this.orm.searchRead(
                "hr.employee",
                [["id", "=", this.state.selectedEmployee]],
                ["name"]
            );

            const beatCount = this.state.beats.length + 1;
            const beatName = `${employee[0].name} - Beat ${beatCount}`;

            await this.orm.create("beat.module", [{
                name: beatName,
                employee_id: this.state.selectedEmployee,
            }]);

            this.notification.add("Beat created successfully!", {
                type: "success",
            });

            await this.loadPJP();
        } catch (error) {
            console.error("Error creating beat:", error);
            this.notification.add("Failed to create beat", {
                type: "danger",
            });
        }
    }

    async addCustomers() {
        if (!this.state.selectedEmployee) {
            this.notification.add("Please select an employee first", {
                type: "warning",
            });
            return;
        }

        try {
            // Load available beats for this employee
            const beats = await this.orm.searchRead(
                "beat.module",
                [["employee_id", "=", this.state.selectedEmployee]],
                ["id", "name", "beat_number"]
            );

            if (beats.length === 0) {
                this.notification.add("No beats found. Please create a beat first.", {
                    type: "warning",
                });
                return;
            }

            this.state.availableBeats = beats;
            this.state.selectedBeatId = beats[0].id; // Default to first beat

            // Load all customers
            const customers = await this.orm.searchRead(
                "res.partner",
                [["customer_rank", ">", 0]],
                ["id", "name", "phone", "mobile", "email", "city", "state_id", "create_date"]
            );

            this.state.allCustomers = customers;
            this.state.filteredCustomers = customers;
            this.state.selectedCustomers = [];

            // Load existing beat lines for the selected beat
            await this.loadExistingBeatLines();

            // Show customer selection screen (replaces PJP content)
            this.state.showCustomerSelection = true;

        } catch (error) {
            console.error("Error loading customers:", error);
            this.notification.add("Failed to load customers", {
                type: "danger",
            });
        }
    }

    async movetoCalendar() {
        try {
            const beats = await this.orm.searchRead(
                "beat.module",
                [["employee_id", "=", this.state.selectedEmployee]],
                ["id", "name", "beat_number"]
            );

            this.state.showCalendarSelection = true;
            await this.loadCalendar();

        } catch (error) {
            console.error("Error loading customers:", error);
            this.notification.add("Failed to load customers", {
                type: "danger",
            });
        }
    }

    async actionBeatStartDate(startDate){
        console.log(startDate);
        console.log(this.state.selectedEmployee);

        if (!this.state.selectedEmployee) {
            this.notification.add("Please select an employee first", {
                type: "warning",
            });
            return;
        }
        if(!startDate){
            return;
        }


        console.log(startDate);

        let currentDate = new Date(startDate);

        console.log(currentDate);
        const beats = await this.orm.searchRead(
            "beat.module",
            [["employee_id", "=", this.state.selectedEmployee]],
            ["id", "name", "beat_number"]
        );

        console.log(beats);
        for (const beat of beats) {
        while (currentDate.getDay() === 0 || currentDate.getDay() === 6) {
            currentDate.setDate(currentDate.getDate() + 1);
        }
        await this.orm.write("beat.module", [beat.id], {
            beat_date: currentDate.toISOString().slice(0, 10),
        });
        currentDate.setDate(currentDate.getDate() + 1);
        }

        const iframe = document.getElementById("external_calendar");
        if (iframe) {
            iframe.src = iframe.src;
        }
        this.notification.add("Beat dates updated successfully!", {
        type: "success",
        });
    }

    async actionRepeatDays(ev) {
    const startDateStr = this.state.pjp_next_start_date;
    const employeeId = this.state.selectedEmployee;

    if (!employeeId) {
        this.notification.add("Please select an employee first", { type: "warning" });
        return;
    }

    if (!startDateStr) {
        this.notification.add("Please select a start date first", { type: "warning" });
        return;
    }

    const startDate = new Date(startDateStr);
    const existingBeats = await this.orm.searchRead(
        "beat.module",
        [["employee_id", "=", employeeId]],
        ["id", "name", "beat_date", "beat_line_ids"]
    );

    const existingDates = existingBeats
        .map(b => b.beat_date)
        .filter(Boolean)
        .map(d => new Date(d));

    for (const d of existingDates) {
        if (
            startDate.toISOString().slice(0, 10) === d.toISOString().slice(0, 10) ||
            startDate < d
        ) {
            this.notification.add(
                "Start date cannot be before or overlapping existing beat dates.",
                { type: "warning" }
            );
            return;
        }
    }

    const beatsToDuplicate = existingBeats.sort((a, b) => a.id - b.id);

    let currentDate = new Date(startDate);

    for (const beat of beatsToDuplicate) {
        while (currentDate.getDay() === 0 || currentDate.getDay() === 6) {
            currentDate.setDate(currentDate.getDate() + 1);
        }

        let lines = [];
        if (beat.beat_line_ids && beat.beat_line_ids.length) {
            lines = await this.orm.read("beat.line", beat.beat_line_ids, ["partner_id"]);
        }

        await this.orm.create("beat.module", [{
            employee_id: employeeId,
            name: beat.name,
            beat_number: "New",
            beat_date: currentDate.toISOString().slice(0, 10),
            beat_line_ids: lines.map(line => [0, 0, {
                partner_id: line.partner_id[0],
            }])
        }]);

        currentDate.setDate(currentDate.getDate() + 1);
    }

    this.notification.add("Beats duplicated successfully!", { type: "success" });

    const iframe = document.getElementById("external_calendar");
    if (iframe) {
        iframe.src = iframe.src;
    }
}



    async loadExistingBeatLines() {
        if (!this.state.selectedBeatId) return;

        try {
            const beatLines = await this.orm.searchRead(
                "beat.line",
                [["beat_id", "=", this.state.selectedBeatId]],
                ["id", "partner_id"]
            );

            this.state.existingBeatLineIds = beatLines.map(line => line.partner_id[0]);
        } catch (error) {
            console.error("Error loading existing beat lines:", error);
        }
    }

    async onBeatChange(ev) {
        this.state.selectedBeatId = parseInt(ev.target.value);
        await this.loadExistingBeatLines();
    }

    toggleCustomerSelection(customerId) {
        const index = this.state.selectedCustomers.indexOf(customerId);
        if (index > -1) {
            this.state.selectedCustomers.splice(index, 1);
        } else {
            this.state.selectedCustomers.push(customerId);
        }
    }

    isCustomerSelected(customerId) {
        return this.state.selectedCustomers.includes(customerId);
    }

    isCustomerAlreadyInBeat(customerId) {
        return this.state.existingBeatLineIds.includes(customerId);
    }

    filterCustomers() {
        let filtered = [...this.state.allCustomers];

        // Search by name
        if (this.state.customerSearchText) {
            const searchLower = this.state.customerSearchText.toLowerCase();
            filtered = filtered.filter(c =>
                c.name.toLowerCase().includes(searchLower)
            );
        }

        // Filter by area (state)
        if (this.state.searchByArea && this.state.searchByArea !== "All") {
            filtered = filtered.filter(c =>
                c.state_id && c.state_id[1] === this.state.searchByArea
            );
        }

        // Filter by city
        if (this.state.searchByCity && this.state.searchByCity !== "All") {
            filtered = filtered.filter(c =>
                c.city && c.city === this.state.searchByCity
            );
        }

        this.state.filteredCustomers = filtered;
    }

    onSearchChange(ev) {
        this.state.customerSearchText = ev.target.value;
        this.filterCustomers();
    }

    onAreaChange(ev) {
        this.state.searchByArea = ev.target.value;
        this.filterCustomers();
    }

    onCityChange(ev) {
        this.state.searchByCity = ev.target.value;
        this.filterCustomers();
    }

    onCategoryChange(ev) {
        this.state.searchByCategory = ev.target.value;
        this.filterCustomers();
    }

    async addSingleCustomerToBeat(customerId) {
        if (!this.state.selectedBeatId) {
            this.notification.add("Please select a beat first", {
                type: "warning",
            });
            return;
        }

        // Check if customer is already in this beat
        if (this.isCustomerAlreadyInBeat(customerId)) {
            this.notification.add("This customer is already added to this beat", {
                type: "warning",
            });
            return;
        }

        try {
            // Get current max sequence for the beat
            const existingLines = await this.orm.searchRead(
                "beat.line",
                [["beat_id", "=", this.state.selectedBeatId]],
                ["sequence"],
                { order: "sequence desc", limit: 1 }
            );

            let nextSequence = 10;
            if (existingLines.length > 0) {
                nextSequence = existingLines[0].sequence + 10;
            }

            // Create beat line for this customer
            await this.orm.create("beat.line", [{
                beat_id: this.state.selectedBeatId,
                partner_id: customerId,
                sequence: nextSequence,
            }]);

            this.notification.add("Customer added successfully!", {
                type: "success",
            });

            // Reload existing beat lines to update UI
            await this.loadExistingBeatLines();

        } catch (error) {
            console.error("Error adding customer:", error);
            this.notification.add("Failed to add customer", {
                type: "danger",
            });
        }
    }

    async removeSingleCustomerFromBeat(customerId) {
        if (!this.state.selectedBeatId) {
            this.notification.add("Please select a beat first", {
                type: "warning",
            });
            return;
        }

        try {
            // Find the beat line for this customer in this beat
            const beatLines = await this.orm.searchRead(
                "beat.line",
                [
                    ["beat_id", "=", this.state.selectedBeatId],
                    ["partner_id", "=", customerId]
                ],
                ["id"]
            );

            if (beatLines.length === 0) {
                this.notification.add("Customer not found in this beat", {
                    type: "warning",
                });
                return;
            }

            // Delete the beat line
            await this.orm.unlink("beat.line", [beatLines[0].id]);

            this.notification.add("Customer removed successfully!", {
                type: "success",
            });

            // Reload existing beat lines to update UI
            await this.loadExistingBeatLines();

        } catch (error) {
            console.error("Error removing customer:", error);
            this.notification.add("Failed to remove customer", {
                type: "danger",
            });
        }
    }

    async saveCustomerSelection() {
        if (!this.state.selectedBeatId) {
            this.notification.add("Please select a beat", {
                type: "warning",
            });
            return;
        }

        if (this.state.selectedCustomers.length === 0) {
            this.notification.add("Please select at least one customer", {
                type: "warning",
            });
            return;
        }

        try {
            // Get current max sequence for the beat
            const existingLines = await this.orm.searchRead(
                "beat.line",
                [["beat_id", "=", this.state.selectedBeatId]],
                ["sequence"],
                { order: "sequence desc", limit: 1 }
            );

            let nextSequence = 10;
            if (existingLines.length > 0) {
                nextSequence = existingLines[0].sequence + 10;
            }

            // Create beat lines for selected customers
            const beatLineData = this.state.selectedCustomers.map((customerId, index) => ({
                beat_id: this.state.selectedBeatId,
                partner_id: customerId,
                sequence: nextSequence + (index * 10),
            }));

            await this.orm.create("beat.line", beatLineData);

            this.notification.add(`${this.state.selectedCustomers.length} customer(s) added successfully!`, {
                type: "success",
            });

            this.goBackToPJP();
            await this.loadPJP();
            this.trigger_up('reload');

        } catch (error) {
            console.error("Error saving customers:", error);
            this.notification.add("Failed to save customers", {
                type: "danger",
            });
        }
    }

    async goBackToPJP() {
        await this.loadPJP();
        this.state.showCustomerSelection = false;
        this.state.showCalendarSelection = false;
        this.state.showCaSelection = false;
        this.state.selectedCustomers = [];
        this.state.customerSearchText = "";
        this.state.searchByArea = "";
        this.state.searchByCity = "";
        this.state.searchByCategory = "";
    }

    async viewCalendar() {
        if (!this.state.selectedEmployee) {
            this.notification.add("Please select an employee first", {
                type: "warning",
            });
            return;
        }

        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "beat.module",
            views: [[false, "calendar"]],
            domain: [["employee_id", "=", this.state.selectedEmployee]],
        });
    }

    async actionUpload() {
        this.notification.add("Upload functionality to be implemented", {
            type: "info",
        });
    }

    async openBeatForm(beatId) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "beat.module",
            res_id: beatId,
            views: [[false, "form"]],
            target: "new",
        });

        setTimeout(() => this.loadPJP(), 1000);
    }

    async openCustomerForm(partnerId) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "res.partner",
            res_id: partnerId,
            views: [[false, "form"]],
            target: "new",
        });
    }

    async openBeatLineForm(beatLineId) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "beat.line",
            res_id: beatLineId,
            views: [[false, "form"]],
            target: "new",
        });

        setTimeout(() => this.loadPJP(), 1000);
    }

    async deleteBeat(beatId, beatNumber) {
        if (confirm(`Are you sure you want to delete beat ${beatNumber}?`)) {
            try {
                await this.orm.unlink("beat.module", [beatId]);
                this.notification.add("Beat deleted successfully", {
                    type: "success",
                });
                await this.loadPJP();
            } catch (error) {
                console.error("Error deleting beat:", error);
                this.notification.add("Failed to delete beat", {
                    type: "danger",
                });
            }
        }
    }

    renderCharts() {
        if (!this.state.summary) return;

        // LINE CHART
        const line = document.getElementById("lineChart");
        if (line) {
            new Chart(line, {
                type: "line",
                data: {
                    labels: this.state.summary.months,
                    datasets: [{
                        label: "Performance",
                        data: this.state.summary.values,
                        borderColor: "blue",
                        fill: false,
                        tension: 0.2,
                    }]
                },
                options: { responsive: true }
            });
        }

        // PIE CHART
        const pie = document.getElementById("pieChart");
        if (pie) {
            new Chart(pie, {
                type: "pie",
                data: {
                    labels: ["Sales", "Meetings", "Admin", "Idle"],
                    datasets: [{
                        data: this.state.summary.pie,
                        backgroundColor: ["red", "blue", "green", "orange"]
                    }]
                },
            });
        }

        // BAR CHART
        const bar = document.getElementById("barChart");
        if (bar) {
            new Chart(bar, {
                type: "bar",
                data: {
                    labels: this.state.summary.months,
                    datasets: [{
                        label: "Target",
                        data: [20, 20, 20, 20, 20],
                        backgroundColor: "gray",
                    },
                    {
                        label: "Actual",
                        data: this.state.summary.values,
                        backgroundColor: "blue",
                    }]
                },
                options: { responsive: true }
            });
        }
    }


    renderIncentiveMap() {
        const mapContainer = document.getElementById("incentiveMap");
        if (!mapContainer) return;

        // CLEAR old map instance
        if (this._map) {
            this._map.remove();
            this._map = null;
        }

        // INITIALIZE MAP
        this._map = L.map("incentiveMap").setView([20.5937, 78.9629], 5); // India center

        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
        }).addTo(this._map);

        // Example incentive locations
        const incentives = [
            { name: "Outlet 1", lat: 12.9716, lng: 77.5946 },
            { name: "Outlet 2", lat: 19.0760, lng: 72.8777 },
            { name: "Outlet 3", lat: 28.6139, lng: 77.2090 },
        ];

                for (const i of incentives) {
                    L.marker([i.lat, i.lng])
                        .addTo(this._map)
                        .bindPopup(`<b>${i.name}</b><br>Incentive Achieved`);
                }
            }



    getUniqueAreas() {
        const areas = new Set();
        this.state.allCustomers.forEach(c => {
            if (c.state_id) {
                areas.add(c.state_id[1]);
            }
        });
        return Array.from(areas).sort();
    }

    getUniqueCities() {
        const cities = new Set();
        this.state.allCustomers.forEach(c => {
            if (c.city) {
                cities.add(c.city);
            }
        });
        return Array.from(cities).sort();
    }
}

EmployeeClientAction.template = "employee_client_action.EmployeeClientAction";

registry.category("actions").add("employee_client_action", EmployeeClientAction);
