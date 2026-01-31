-- ISP Incident Impact Visualizer - Database Schema
-- SQLite Database Initialization Script

-- Drop existing tables if they exist (for clean reinstall)
DROP TABLE IF EXISTS impact_analysis;
DROP TABLE IF EXISTS incidents;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS links;
DROP TABLE IF EXISTS nodes;
DROP TABLE IF EXISTS service_tiers;
DROP TABLE IF EXISTS regions;

-- Regions table
-- Stores geographic regions served by the ISP
CREATE TABLE regions (
    region_id TEXT PRIMARY KEY,
    region_name TEXT NOT NULL,
    population INTEGER DEFAULT 0,
    lat REAL DEFAULT 0.0,
    lon REAL DEFAULT 0.0,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Service tiers table
-- Defines the service levels offered to customers
CREATE TABLE service_tiers (
    tier_name TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    bandwidth_mbps REAL DEFAULT 10,
    monthly_revenue REAL DEFAULT 25.0,
    sla_uptime_percent REAL DEFAULT 99.0,
    priority INTEGER DEFAULT 4 CHECK(priority BETWEEN 1 AND 4),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Network nodes table
-- Stores all network infrastructure nodes (core, aggregation, access)
CREATE TABLE nodes (
    node_id TEXT PRIMARY KEY,
    node_type TEXT NOT NULL CHECK(node_type IN ('core', 'aggregation', 'access')),
    node_name TEXT NOT NULL,
    region_id TEXT REFERENCES regions(region_id),
    capacity_gbps REAL DEFAULT 0.0,
    redundancy_level TEXT DEFAULT 'single-homed',
    redundant_pair TEXT,
    upstream_nodes TEXT,  -- JSON array of upstream node IDs
    mttr_hours REAL DEFAULT 2.0,
    is_critical INTEGER DEFAULT 0,
    connected_customers INTEGER DEFAULT 0,
    service_distribution TEXT,  -- JSON object with tier counts
    lat REAL DEFAULT 0.0,
    lon REAL DEFAULT 0.0,
    status TEXT DEFAULT 'operational' CHECK(status IN ('operational', 'degraded', 'failed', 'affected', 'maintenance')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Network links table
-- Stores connections between network nodes
CREATE TABLE links (
    link_id TEXT PRIMARY KEY,
    source_node TEXT NOT NULL REFERENCES nodes(node_id),
    target_node TEXT NOT NULL REFERENCES nodes(node_id),
    link_type TEXT DEFAULT 'core_to_aggregation',
    bandwidth_gbps REAL DEFAULT 10.0,
    latency_ms REAL DEFAULT 1.0,
    redundancy TEXT DEFAULT 'none',
    cost_per_hour_downtime REAL DEFAULT 0.0,
    status TEXT DEFAULT 'operational' CHECK(status IN ('operational', 'degraded', 'failed', 'maintenance')),
    utilization_percent REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Customers table
-- Stores individual customer records (optional, for detailed simulation)
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    access_node_id TEXT NOT NULL REFERENCES nodes(node_id),
    service_tier TEXT NOT NULL REFERENCES service_tiers(tier_name),
    monthly_revenue REAL DEFAULT 0.0,
    status TEXT DEFAULT 'active' CHECK(status IN ('active', 'suspended', 'disconnected', 'pending')),
    region_id TEXT REFERENCES regions(region_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Incidents table
-- Records all simulated and actual network incidents
CREATE TABLE incidents (
    incident_id TEXT PRIMARY KEY,
    failed_node_id TEXT NOT NULL,
    target_type TEXT DEFAULT 'node' CHECK(target_type IN ('node', 'link')),
    failure_type TEXT NOT NULL,
    severity TEXT DEFAULT 'major' CHECK(severity IN ('minor', 'moderate', 'major', 'critical', 'catastrophic')),
    status TEXT DEFAULT 'active' CHECK(status IN ('active', 'investigating', 'identified', 'monitoring', 'resolved', 'closed')),
    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    end_time TIMESTAMP,
    root_cause TEXT,
    affected_nodes TEXT,  -- JSON array
    affected_links TEXT,  -- JSON array
    affected_regions TEXT,  -- JSON array
    notes TEXT,  -- JSON array of note objects
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Impact analysis table
-- Stores generated impact analysis reports
CREATE TABLE impact_analysis (
    analysis_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
    affected_customers_count INTEGER DEFAULT 0,
    affected_regions TEXT,  -- JSON array
    revenue_loss_per_hour REAL DEFAULT 0.0,
    total_projected_loss REAL DEFAULT 0.0,
    ettr_hours REAL DEFAULT 0.0,
    redundancy_available INTEGER DEFAULT 0,
    impact_details TEXT,  -- JSON object with detailed breakdown
    recommendations TEXT,  -- JSON array
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for common queries
CREATE INDEX idx_nodes_type ON nodes(node_type);
CREATE INDEX idx_nodes_region ON nodes(region_id);
CREATE INDEX idx_nodes_status ON nodes(status);
CREATE INDEX idx_links_source ON links(source_node);
CREATE INDEX idx_links_target ON links(target_node);
CREATE INDEX idx_links_status ON links(status);
CREATE INDEX idx_customers_node ON customers(access_node_id);
CREATE INDEX idx_customers_tier ON customers(service_tier);
CREATE INDEX idx_customers_status ON customers(status);
CREATE INDEX idx_incidents_status ON incidents(status);
CREATE INDEX idx_incidents_node ON incidents(failed_node_id);
CREATE INDEX idx_incidents_start ON incidents(start_time);
CREATE INDEX idx_impact_incident ON impact_analysis(incident_id);

-- Trigger to update updated_at timestamp on nodes
CREATE TRIGGER update_nodes_timestamp
AFTER UPDATE ON nodes
BEGIN
    UPDATE nodes SET updated_at = CURRENT_TIMESTAMP WHERE node_id = NEW.node_id;
END;

-- Trigger to update updated_at timestamp on links
CREATE TRIGGER update_links_timestamp
AFTER UPDATE ON links
BEGIN
    UPDATE links SET updated_at = CURRENT_TIMESTAMP WHERE link_id = NEW.link_id;
END;

-- Trigger to update updated_at timestamp on incidents
CREATE TRIGGER update_incidents_timestamp
AFTER UPDATE ON incidents
BEGIN
    UPDATE incidents SET updated_at = CURRENT_TIMESTAMP WHERE incident_id = NEW.incident_id;
END;
