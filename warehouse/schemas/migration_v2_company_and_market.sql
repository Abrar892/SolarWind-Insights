-- ============================================================================
-- Additive Migration v2: SolarWind Pakistan Energy Solutions (Company BI)
-- Preserves all existing 14 Kimball tables untouched.
-- ============================================================================
PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- NEW CONFORMED DIMENSIONS (Synthetic Company Domain)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS Dim_Customer (
    customer_key INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    segment TEXT NOT NULL,
    city TEXT NOT NULL,
    province TEXT NOT NULL,
    created_date TEXT NOT NULL,
    data_type TEXT NOT NULL DEFAULT 'Synthetic Demo'
);

CREATE TABLE IF NOT EXISTS Dim_Product (
    product_key INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    brand TEXT NOT NULL,
    rated_watts REAL NOT NULL,
    unit_sell_price_pkr REAL NOT NULL,
    unit_cost_pkr REAL NOT NULL,
    data_type TEXT NOT NULL DEFAULT 'Synthetic Demo'
);

CREATE TABLE IF NOT EXISTS Dim_Supplier (
    supplier_key INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id TEXT NOT NULL UNIQUE,
    supplier_name TEXT NOT NULL,
    city TEXT NOT NULL,
    lead_time_days INTEGER NOT NULL,
    rating REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS Dim_Employee (
    employee_key INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT NOT NULL UNIQUE,
    employee_name TEXT NOT NULL,
    role TEXT NOT NULL,
    city TEXT NOT NULL,
    hire_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Dim_Project (
    project_key INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL UNIQUE,
    sales_order_id TEXT NOT NULL,
    city TEXT NOT NULL,
    crew_id TEXT NOT NULL,
    capacity_kw REAL NOT NULL,
    planned_start_date TEXT NOT NULL,
    planned_end_date TEXT NOT NULL,
    actual_end_date TEXT,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Dim_Inverter (
    inverter_key INTEGER PRIMARY KEY AUTOINCREMENT,
    inverter_id TEXT NOT NULL UNIQUE,
    asset_id TEXT NOT NULL,
    brand TEXT NOT NULL,
    rated_kw REAL NOT NULL,
    install_date TEXT NOT NULL
);

-- ----------------------------------------------------------------------------
-- NEW FACT TABLES (Explicit Grains)
-- ----------------------------------------------------------------------------
-- Grain: 1 Lead
CREATE TABLE IF NOT EXISTS Fact_Customer_Leads (
    lead_key INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL UNIQUE,
    customer_key INTEGER NOT NULL,
    employee_key INTEGER NOT NULL,
    lead_source TEXT NOT NULL,
    city TEXT NOT NULL,
    created_date TEXT NOT NULL,
    status TEXT NOT NULL,
    est_capacity_kw REAL NOT NULL,
    FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key),
    FOREIGN KEY (employee_key) REFERENCES Dim_Employee(employee_key)
);

-- Grain: 1 Sales Order Line
CREATE TABLE IF NOT EXISTS Fact_Sales (
    sale_line_key INTEGER PRIMARY KEY AUTOINCREMENT,
    line_id TEXT NOT NULL UNIQUE,
    sales_order_id TEXT NOT NULL,
    invoice_id TEXT NOT NULL,
    customer_key INTEGER NOT NULL,
    product_key INTEGER NOT NULL,
    employee_key INTEGER NOT NULL,
    order_date TEXT NOT NULL,
    quantity REAL NOT NULL,
    line_subtotal_pkr REAL NOT NULL,
    line_tax_pkr REAL NOT NULL,
    line_total_pkr REAL NOT NULL,
    line_cogs_pkr REAL NOT NULL,
    gross_profit_pkr REAL NOT NULL,
    FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key),
    FOREIGN KEY (product_key) REFERENCES Dim_Product(product_key),
    FOREIGN KEY (employee_key) REFERENCES Dim_Employee(employee_key)
);

-- Grain: 1 Payment Transaction
CREATE TABLE IF NOT EXISTS Fact_Payments (
    payment_key INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id TEXT NOT NULL UNIQUE,
    invoice_id TEXT NOT NULL,
    customer_key INTEGER NOT NULL,
    payment_date TEXT NOT NULL,
    amount_pkr REAL NOT NULL,
    payment_method TEXT NOT NULL,
    FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key)
);

-- Grain: 1 Project Cost Summary
CREATE TABLE IF NOT EXISTS Fact_Project_Cost (
    project_cost_key INTEGER PRIMARY KEY AUTOINCREMENT,
    project_key INTEGER NOT NULL UNIQUE,
    customer_key INTEGER NOT NULL,
    planned_cost_pkr REAL NOT NULL,
    actual_cost_pkr REAL NOT NULL,
    cost_variance_pkr REAL NOT NULL,
    FOREIGN KEY (project_key) REFERENCES Dim_Project(project_key),
    FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key)
);

-- Grain: 1 Project Milestone
CREATE TABLE IF NOT EXISTS Fact_Installation (
    installation_key INTEGER PRIMARY KEY AUTOINCREMENT,
    milestone_id TEXT NOT NULL UNIQUE,
    project_key INTEGER NOT NULL,
    milestone_name TEXT NOT NULL,
    sequence_no INTEGER NOT NULL,
    is_delayed INTEGER NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (project_key) REFERENCES Dim_Project(project_key)
);

-- Grain: 1 Purchase Order Line
CREATE TABLE IF NOT EXISTS Fact_Procurement (
    proc_line_key INTEGER PRIMARY KEY AUTOINCREMENT,
    po_line_id TEXT NOT NULL UNIQUE,
    po_id TEXT NOT NULL,
    supplier_key INTEGER NOT NULL,
    product_key INTEGER NOT NULL,
    po_date TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit_cost_pkr REAL NOT NULL,
    line_total_pkr REAL NOT NULL,
    FOREIGN KEY (supplier_key) REFERENCES Dim_Supplier(supplier_key),
    FOREIGN KEY (product_key) REFERENCES Dim_Product(product_key)
);

-- Grain: 1 Inventory Snapshot (Product x Warehouse x Snapshot Date)
CREATE TABLE IF NOT EXISTS Fact_Inventory_Snapshot (
    snapshot_key INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_date TEXT NOT NULL,
    product_key INTEGER NOT NULL,
    warehouse_name TEXT NOT NULL,
    on_hand_qty REAL NOT NULL,
    reorder_level REAL NOT NULL,
    unit_cost_pkr REAL NOT NULL,
    inventory_value_pkr REAL NOT NULL,
    FOREIGN KEY (product_key) REFERENCES Dim_Product(product_key),
    UNIQUE(snapshot_date, product_key, warehouse_name)
);

-- Grain: 1 Maintenance Work Order
CREATE TABLE IF NOT EXISTS Fact_Maintenance (
    maint_key INTEGER PRIMARY KEY AUTOINCREMENT,
    work_order_id TEXT NOT NULL UNIQUE,
    asset_id TEXT NOT NULL,
    employee_key INTEGER NOT NULL,
    opened_date TEXT NOT NULL,
    fault_category TEXT NOT NULL,
    downtime_hours REAL NOT NULL,
    labor_cost_pkr REAL NOT NULL,
    parts_cost_pkr REAL NOT NULL,
    total_cost_pkr REAL NOT NULL,
    FOREIGN KEY (employee_key) REFERENCES Dim_Employee(employee_key)
);

-- Grain: 1 Inverter/Asset x Day
CREATE TABLE IF NOT EXISTS Fact_Inverter_Performance (
    perf_key INTEGER PRIMARY KEY AUTOINCREMENT,
    gen_id TEXT NOT NULL UNIQUE,
    inverter_key INTEGER NOT NULL,
    obs_date TEXT NOT NULL,
    expected_kwh REAL NOT NULL,
    actual_kwh REAL NOT NULL,
    availability_pct REAL NOT NULL,
    data_type TEXT NOT NULL,
    FOREIGN KEY (inverter_key) REFERENCES Dim_Inverter(inverter_key)
);

-- Grain: 1 Operating Expense Category x Month
CREATE TABLE IF NOT EXISTS Fact_Operating_Expense (
    opex_key INTEGER PRIMARY KEY AUTOINCREMENT,
    opex_id TEXT NOT NULL UNIQUE,
    month TEXT NOT NULL,
    expense_category TEXT NOT NULL,
    amount_pkr REAL NOT NULL
);
