# ISP Incident Impact Visualizer

A production-grade web application that simulates what happens when a core network node fails in an ISP environment and visualizes the cascading impact across the network infrastructure.

## Overview

This system provides:
- **Network Topology Visualization**: Interactive graph display of ISP network architecture
- **Failure Simulation**: Simulate node and link failures with configurable parameters
- **Impact Analysis**: Calculate affected customers, revenue loss, and restoration estimates
- **Redundancy Detection**: Automatically identify failover paths and backup configurations
- **Real-time Dashboard**: Monitor network health and active incidents

## Features

### Core Functionality
- ✅ Simulate failure of any network node or link
- ✅ Calculate cascading failure propagation through network hierarchy
- ✅ Identify redundancy paths and failover scenarios
- ✅ Calculate affected customers by service tier (Bronze/Silver/Gold/Platinum)
- ✅ Estimate revenue impact per hour and total projected loss
- ✅ Provide Estimated Time to Restore (ETTR) based on failure characteristics
- ✅ Generate actionable recommendations

### Network Model
- **Core Nodes**: Primary backbone routers with N+1 redundancy
- **Aggregation Nodes**: Mid-tier switches with dual-homing support
- **Access Nodes**: Last-mile equipment serving customers
- **Links**: Physical/logical connections with redundancy configurations

### Service Tiers
| Tier | Bandwidth | Monthly Revenue | SLA Uptime |
|------|-----------|-----------------|------------|
| Bronze | 10 Mbps | $25 | 99.0% |
| Silver | 50 Mbps | $50 | 99.5% |
| Gold | 100 Mbps | $100 | 99.9% |
| Platinum | 1 Gbps | $500 | 99.99% |

## Quick Start

### Prerequisites
- Python 3.11+
- pip package manager

### Installation

1. Clone the repository:
```bash
cd isp-incident-visualizer
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Run the application:
```bash
python run.py
```

5. Open your browser to `http://127.0.0.1:5000`

## Project Structure

```
isp-incident-visualizer/
├── app/
│   ├── __init__.py              # Flask application factory
│   ├── config.py                # Configuration management
│   ├── models/                  # Data models
│   │   ├── network_node.py      # Node model with hierarchy support
│   │   ├── network_link.py      # Link model with redundancy
│   │   ├── customer.py          # Customer data model
│   │   ├── service_tier.py      # Service tier definitions
│   │   ├── incident.py          # Incident tracking model
│   │   ├── impact_report.py     # Impact analysis model
│   │   └── region.py            # Geographic region model
│   ├── services/                # Business logic layer
│   │   ├── topology_service.py  # Topology loading and management
│   │   ├── graph_traversal.py   # BFS/DFS path analysis
│   │   ├── failure_simulator.py # Failure simulation engine
│   │   ├── impact_analyzer.py   # Cascading impact analysis
│   │   ├── revenue_calculator.py# Revenue loss calculations
│   │   └── restoration_estimator.py # ETTR calculations
│   ├── repositories/            # Data access layer
│   │   ├── node_repository.py   # Node/link data operations
│   │   ├── customer_repository.py # Customer data operations
│   │   └── incident_repository.py # Incident data operations
│   ├── routes/                  # API endpoints
│   │   ├── topology_routes.py   # GET topology, nodes, links
│   │   ├── simulation_routes.py # POST simulate failure
│   │   ├── impact_routes.py     # GET impact analysis
│   │   └── dashboard_routes.py  # Dashboard endpoints
│   ├── utils/                   # Utilities
│   │   ├── exceptions.py        # Custom exceptions
│   │   ├── validators.py        # Input validation
│   │   ├── formatters.py        # Data formatting
│   │   └── logger.py            # Logging setup
│   └── static/                  # Frontend assets
│       ├── css/styles.css       # Application styles
│       └── js/
│           ├── api-client.js    # Backend API client
│           ├── network-visualizer.js # D3.js graph
│           └── impact-dashboard.js   # Dashboard logic
├── data/
│   └── topology.json            # Network topology definition
├── templates/
│   ├── base.html                # Base template
│   ├── dashboard.html           # Main dashboard
│   └── simulation.html          # Simulation page
├── tests/                       # Test suite
├── migrations/
│   └── init_schema.sql          # Database schema
├── run.py                       # Application entry point
├── requirements.txt             # Python dependencies
└── ARCHITECTURE.md              # System design documentation
```

## API Reference

### Topology Endpoints

```
GET /api/topology              # Get complete network topology
GET /api/topology/summary      # Get topology statistics
POST /api/topology/reload      # Reload topology from JSON
GET /api/nodes                 # List all nodes (filter: ?type=core)
GET /api/nodes/<node_id>       # Get specific node details
GET /api/links                 # List all links
GET /api/regions               # List all regions
GET /api/service-tiers         # List service tier definitions
```

### Simulation Endpoints

```
POST /api/simulate-failure     # Run failure simulation
POST /api/simulate-failure/preview  # Preview impact without creating incident
POST /api/simulate-failure/resolve/<incident_id>  # Resolve an incident
POST /api/simulate-failure/reset    # Reset all simulations
GET /api/simulate-failure/active    # Get active failures
POST /api/simulate-failure/compare  # Compare failure scenarios
```

### Impact Endpoints

```
GET /api/incidents             # List all incidents
GET /api/incidents/<id>        # Get incident details
GET /api/incidents/<id>/impact # Get detailed impact analysis
GET /api/incidents/statistics  # Get incident statistics
GET /api/revenue/summary       # Get revenue summary
GET /api/revenue/at-risk/<node_id>  # Get revenue at risk for node
GET /api/vulnerability-report  # Get network vulnerability analysis
```

## Simulation Request Example

```json
POST /api/simulate-failure
{
  "target_id": "CORE-01",
  "target_type": "node",
  "failure_type": "hardware_failure",
  "severity": "critical"
}
```

### Response

```json
{
  "success": true,
  "data": {
    "incident_id": "INC-20260130-ABC123",
    "affected_customers": 15000,
    "affected_regions": ["R001", "R002", "R003"],
    "revenue_loss_per_hour": 5000.00,
    "estimated_restoration_hours": 4.0,
    "total_projected_loss": 20000.00,
    "redundancy_available": false,
    "impact_details": { ... },
    "recommendations": [
      "IMMEDIATE: Escalate to senior network operations team",
      "Activate disaster recovery procedures",
      "Notify customer service: 15,000 customers affected"
    ]
  }
}
```

## Testing

Run the test suite:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_failure_simulator.py -v
```

## Configuration

Configuration is managed through environment variables or the `.env` file:

```env
FLASK_ENV=development
FLASK_DEBUG=1
SECRET_KEY=your-secret-key
DATABASE_URL=sqlite:///data/isp_network.db
LOG_LEVEL=DEBUG
```

## Network Topology

The system uses a hierarchical network topology defined in `data/topology.json`:

- **2 Core Nodes**: Redundant backbone routers
- **8 Aggregation Nodes**: Regional distribution layer
- **24 Access Nodes**: Customer-facing equipment
- **49 Links**: Network connections with redundancy paths
- **6 Regions**: Geographic service areas
- **~8,000 Customers**: Distributed across service tiers

## Architecture Highlights

- **Clean Architecture**: Separation of concerns with models, services, and repositories
- **Repository Pattern**: Abstracted data access for testability
- **Service Layer**: Business logic encapsulation
- **Graph Algorithms**: NetworkX for path analysis and redundancy detection
- **Type Hints**: Full Python type annotations
- **Comprehensive Testing**: Unit tests for all major components

## Contributing

1. Fork the repository
2. Create a feature branch
3. Write tests for new functionality
4. Submit a pull request

## License

MIT License - See LICENSE file for details
