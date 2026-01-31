# ISP Incident Impact Visualizer - Architecture Documentation

## System Overview

The ISP Incident Impact Visualizer is a production-grade web application designed to simulate and analyze network failures in an ISP environment. It follows clean architecture principles with clear separation between presentation, business logic, and data access layers.

## Architectural Decisions

### 1. Layered Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Routes    │  │  Templates  │  │  Static Assets      │  │
│  │  (Flask)    │  │   (Jinja2)  │  │  (JS/CSS)           │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Service Layer                             │
│  ┌────────────────┐  ┌────────────────┐  ┌───────────────┐  │
│  │ TopologyService│  │FailureSimulator│  │ ImpactAnalyzer│  │
│  ├────────────────┤  ├────────────────┤  ├───────────────┤  │
│  │ GraphTraversal │  │ RevenueCalc    │  │RestorationEst │  │
│  └────────────────┘  └────────────────┘  └───────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Repository Layer                          │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────┐  │
│  │ NodeRepository  │  │CustomerRepository│  │IncidentRepo│  │
│  └─────────────────┘  └──────────────────┘  └────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Data Layer                                │
│  ┌─────────────────┐  ┌──────────────────────────────────┐  │
│  │   SQLite DB     │  │      topology.json               │  │
│  └─────────────────┘  └──────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 2. Design Patterns Used

#### Repository Pattern
- **Purpose**: Abstract data access logic from business logic
- **Implementation**: `NodeRepository`, `CustomerRepository`, `IncidentRepository`
- **Benefits**: Testability, database-agnostic code, clean separation

```python
class NodeRepository:
    def get_node(self, node_id: str) -> Optional[NetworkNode]:
        # Data access logic encapsulated
        pass

    def save_node(self, node: NetworkNode) -> None:
        # Persistence logic encapsulated
        pass
```

#### Service Pattern
- **Purpose**: Encapsulate business logic
- **Implementation**: `TopologyService`, `FailureSimulator`, `ImpactAnalyzer`
- **Benefits**: Reusable logic, single responsibility, testability

```python
class FailureSimulator:
    def __init__(self, topology_service: TopologyService, db_path: str):
        # Dependency injection for testability
        pass

    def simulate_node_failure(self, node_id: str, ...) -> Dict[str, Any]:
        # Business logic for failure simulation
        pass
```

#### Factory Pattern
- **Purpose**: Create complex objects with consistent initialization
- **Implementation**: `NetworkNode.from_dict()`, `Incident.from_dict()`
- **Benefits**: Encapsulated object creation, validation at creation time

### 3. Network Topology Model

The network follows a realistic ISP hierarchical structure:

```
                    ┌─────────┐
                    │  Core   │ ◄── Redundant Pair
                    │ Router  │
                    └────┬────┘
                         │
         ┌───────────────┼───────────────┐
         │               │               │
    ┌────┴────┐    ┌────┴────┐    ┌────┴────┐
    │   Agg   │    │   Agg   │    │   Agg   │ ◄── Dual-homed
    │ Router  │    │ Router  │    │ Router  │
    └────┬────┘    └────┬────┘    └────┬────┘
         │               │               │
    ┌────┼────┐    ┌────┼────┐    ┌────┼────┐
    ▼    ▼    ▼    ▼    ▼    ▼    ▼    ▼    ▼
  ┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐
  │Acc││Acc││Acc││Acc││Acc││Acc││Acc││Acc││Acc│ ◄── Customer-facing
  └───┘└───┘└───┘└───┘└───┘└───┘└───┘└───┘└───┘
    │    │    │    │    │    │    │    │    │
    ▼    ▼    ▼    ▼    ▼    ▼    ▼    ▼    ▼
  [Customers distributed by service tier]
```

### 4. Redundancy Model

Three levels of redundancy are modeled:

1. **Core Redundancy (N+1)**
   - Primary/Secondary core router pairs
   - Automatic failover on primary failure
   - Both cores active (active-standby)

2. **Aggregation Redundancy (Dual-Homed)**
   - Each aggregation node connects to both cores
   - Failure of one core doesn't isolate aggregation layer
   - Load balancing across uplinks

3. **Link Redundancy**
   - Primary/Backup link configurations
   - Automatic rerouting on link failure
   - Some links have active-active mode

### 5. Graph Algorithm Implementation

The `GraphTraversal` service uses NetworkX for efficient graph operations:

```python
class GraphTraversal:
    def bfs_affected_nodes(self, failed_nodes: Set[str], core_nodes: Set[str]) -> Dict:
        """
        BFS from core nodes to find reachable/unreachable nodes
        after removing failed nodes from the graph.
        """
        # Create subgraph without failed nodes
        subgraph = self.graph.subgraph(active_nodes)

        # Find reachable nodes from any core
        reachable = set()
        for core in core_nodes:
            reachable.update(nx.descendants(subgraph, core))

        # Unreachable = All nodes - Reachable - Failed
        unreachable = all_nodes - reachable - failed_nodes

        return {'reachable': reachable, 'unreachable': unreachable}
```

### 6. Impact Calculation Pipeline

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   Failure    │───►│    Graph     │───►│   Impact     │
│  Simulation  │    │  Traversal   │    │   Analysis   │
└──────────────┘    └──────────────┘    └──────────────┘
                                               │
       ┌───────────────────────────────────────┤
       │                                       │
       ▼                                       ▼
┌──────────────┐                        ┌──────────────┐
│   Revenue    │                        │ Restoration  │
│  Calculator  │                        │  Estimator   │
└──────────────┘                        └──────────────┘
       │                                       │
       └───────────────────┬───────────────────┘
                           │
                           ▼
                   ┌──────────────┐
                   │   Impact     │
                   │   Report     │
                   └──────────────┘
```

### 7. Revenue Calculation Model

Revenue impact is calculated based on:

1. **Base Hourly Revenue**
   ```
   hourly_revenue = monthly_revenue / 730 hours
   ```

2. **Tier-based Revenue**
   ```
   total_hourly = Σ (customers_per_tier × tier_hourly_rate)
   ```

3. **Severity Multiplier**
   ```
   adjusted_loss = hourly_loss × severity_multiplier
   ```

4. **SLA Penalties**
   ```
   penalty = excess_downtime × hourly_revenue × tier_penalty_multiplier
   ```

### 8. ETTR (Estimated Time to Restore) Model

```
ETTR = Base_MTTR × Failure_Type_Mult × Severity_Mult × Time_of_Day_Mult
```

| Factor | Values |
|--------|--------|
| Base MTTR | Core: 4h, Aggregation: 2h, Access: 1h |
| Failure Type | Software: 0.5x, Hardware: 1.0x, Fiber Cut: 2.0x, Natural Disaster: 3.0x |
| Severity | Minor: 0.5x, Major: 1.5x, Critical: 2.0x, Catastrophic: 3.0x |
| Time of Day | Business Hours: 1.0x, Night: 1.5x, Weekend: 1.35x |

### 9. Data Model

#### Entity Relationship Diagram

```
┌─────────────┐       ┌─────────────┐
│   Region    │───────│    Node     │
├─────────────┤       ├─────────────┤
│ region_id   │◄──────│ region_id   │
│ region_name │       │ node_id     │
│ population  │       │ node_type   │
│ coordinates │       │ upstream    │
└─────────────┘       │ customers   │
                      └──────┬──────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
       ┌──────────┐   ┌──────────┐   ┌──────────┐
       │   Link   │   │ Customer │   │ Incident │
       ├──────────┤   ├──────────┤   ├──────────┤
       │ link_id  │   │cust_id   │   │incident_id│
       │ source   │   │node_id   │   │node_id    │
       │ target   │   │tier      │   │severity   │
       │ bandwidth│   │revenue   │   │status     │
       └──────────┘   └──────────┘   └─────┬─────┘
                                           │
                                           ▼
                                    ┌──────────┐
                                    │ Impact   │
                                    │ Analysis │
                                    ├──────────┤
                                    │analysis_id│
                                    │incident_id│
                                    │customers  │
                                    │revenue    │
                                    └──────────┘
```

### 10. API Design Principles

1. **RESTful Design**
   - Resources: `/api/nodes`, `/api/incidents`, `/api/topology`
   - Actions via HTTP methods: GET (read), POST (create/action)
   - Consistent response format

2. **Response Format**
   ```json
   {
     "success": true|false,
     "data": { ... },
     "error": "Error message (if success=false)",
     "count": 10  // For list endpoints
   }
   ```

3. **Error Handling**
   - Custom exceptions for domain errors
   - Proper HTTP status codes (400, 404, 500)
   - Detailed error messages in development

### 11. Frontend Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Dashboard Page                           │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────────────────────┐   │
│  │    Stats Bar    │  │                                 │   │
│  │  (4 stat cards) │  │                                 │   │
│  └─────────────────┘  │      Network Visualizer         │   │
│                       │         (D3.js Graph)           │   │
│  ┌─────────────────┐  │                                 │   │
│  │  Node Details   │  │                                 │   │
│  │    (Side)       │  └─────────────────────────────────┘   │
│  └─────────────────┘                                        │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────┐  │
│  │ Current Impact  │  │ Active Incidents│  │Quick Simulate│ │
│  └─────────────────┘  └─────────────────┘  └─────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 12. Security Considerations

1. **Input Validation**
   - All API inputs validated before processing
   - SQL injection prevention via parameterized queries
   - XSS prevention in frontend rendering

2. **Error Handling**
   - No sensitive information in error messages
   - Detailed logging for debugging
   - Generic error messages to clients

### 13. Performance Considerations

1. **Graph Operations**
   - In-memory NetworkX graph for fast traversals
   - Cached graph built once on startup
   - Refresh mechanism for updates

2. **Database**
   - Indexed columns for common queries
   - JSON fields for flexible nested data
   - Connection pooling via context managers

3. **Frontend**
   - Lazy loading of detailed node data
   - Efficient D3.js force simulation
   - Debounced API calls

### 14. Extensibility Points

1. **New Failure Types**
   - Add to `FailureType` enum
   - Update ETTR multipliers

2. **New Service Tiers**
   - Add to topology.json
   - Automatically handled by revenue calculator

3. **New Node Types**
   - Extend `NodeType` enum
   - Update graph traversal logic

4. **Custom Metrics**
   - Extend `ImpactDetails` model
   - Add new calculation services

### 15. Testing Strategy

```
┌─────────────────────────────────────────────────────────────┐
│                      Test Pyramid                            │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│                        ┌─────┐                               │
│                       /       \      E2E Tests               │
│                      /         \     (Manual/Selenium)       │
│                     /───────────\                            │
│                    /             \   Integration Tests       │
│                   /               \  (API endpoints)         │
│                  /─────────────────\                         │
│                 /                   \ Unit Tests             │
│                /                     \(Services, Models)     │
│               ─────────────────────────                      │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

- **Unit Tests**: Test individual services in isolation
- **Integration Tests**: Test API endpoints with real database
- **E2E Tests**: Manual testing of dashboard functionality

### 16. Deployment Considerations

1. **Development**
   - SQLite database
   - Flask development server
   - Debug mode enabled

2. **Production**
   - Consider PostgreSQL for scale
   - Gunicorn/uWSGI WSGI server
   - Nginx reverse proxy
   - Environment-based configuration

### 17. Future Enhancements

1. **Predictive Analysis**: ML-based failure prediction
2. **Historical Trends**: Time-series incident analysis
3. **Real-time Monitoring**: WebSocket updates
4. **Multi-tenancy**: Support multiple ISP networks
5. **Alert Integration**: Email/SMS/Slack notifications
6. **Capacity Planning**: Traffic simulation
