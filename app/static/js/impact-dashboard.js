/**
 * Impact Dashboard Controller
 *
 * Manages the dashboard UI and interactions.
 */

class ImpactDashboard {
    constructor() {
        this.networkViz = null;
        this.selectedNode = null;
        this.refreshInterval = null;
    }

    /**
     * Initialize the dashboard
     */
    async initialize() {
        // Initialize network visualizer
        this.networkViz = new NetworkVisualizer('network-graph', {
            onNodeClick: (node) => this.handleNodeClick(node),
            onNodeHover: (node, isHover) => this.handleNodeHover(node, isHover)
        });

        await this.networkViz.initialize();

        // Load initial data
        await this.loadDashboardData();

        // Populate quick simulation dropdown
        await this.populateNodeDropdown();

        // Setup event listeners
        this.setupEventListeners();

        // Start auto-refresh
        this.startAutoRefresh();
    }

    /**
     * Load dashboard overview data
     */
    async loadDashboardData() {
        try {
            const response = await api.getDashboardOverview();
            if (response.success) {
                this.updateStats(response.data);
                this.updateIncidentsList(response.data.active_incidents);
            }
        } catch (error) {
            console.error('Failed to load dashboard data:', error);
        }

        // Load current impact
        try {
            const impactResponse = await api.getCurrentImpactSummary();
            if (impactResponse.success) {
                this.updateCurrentImpact(impactResponse.data);
            }
        } catch (error) {
            console.error('Failed to load impact summary:', error);
        }
    }

    /**
     * Update statistics display
     */
    updateStats(data) {
        document.getElementById('total-nodes').textContent =
            data.topology?.nodes?.total || '--';
        document.getElementById('total-customers').textContent =
            formatNumber(data.revenue?.total_customers || 0);
        document.getElementById('hourly-revenue').textContent =
            formatCurrency(data.revenue?.total_hourly_revenue || 0);
        document.getElementById('active-incidents').textContent =
            data.incidents?.active || 0;

        // Update health indicator
        const healthIndicator = document.getElementById('network-health-indicator');
        const healthText = document.getElementById('network-health-text');

        if (data.incidents?.active > 2) {
            healthIndicator.className = 'status-indicator critical';
            healthText.textContent = 'Critical Issues';
        } else if (data.incidents?.active > 0) {
            healthIndicator.className = 'status-indicator degraded';
            healthText.textContent = 'Network Degraded';
        } else {
            healthIndicator.className = 'status-indicator healthy';
            healthText.textContent = 'Network Healthy';
        }
    }

    /**
     * Update current impact display
     */
    updateCurrentImpact(data) {
        const container = document.getElementById('current-impact');

        if (!data.has_active_incidents) {
            container.innerHTML = '<div class="no-impact">No active incidents</div>';
            return;
        }

        container.innerHTML = `
            <div class="impact-stats">
                <div class="result-item">
                    <span class="result-label">Affected Customers</span>
                    <span class="result-value critical">${formatNumber(data.total_affected_customers)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Revenue Impact/Hour</span>
                    <span class="result-value warning">${formatCurrency(data.total_revenue_impact_per_hour)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Regions Affected</span>
                    <span class="result-value">${data.affected_regions.length}</span>
                </div>
            </div>
        `;
    }

    /**
     * Update incidents list
     */
    updateIncidentsList(incidents) {
        const container = document.getElementById('incidents-list');

        if (!incidents || incidents.length === 0) {
            container.innerHTML = '<div class="no-incidents">No active incidents</div>';
            return;
        }

        container.innerHTML = incidents.map(incident => `
            <div class="incident-item">
                <div class="incident-id">${incident.incident_id}</div>
                <div class="incident-details">
                    Node: ${incident.failed_node_id} |
                    Severity: ${incident.severity} |
                    Status: ${incident.status}
                </div>
            </div>
        `).join('');
    }

    /**
     * Populate node dropdown for quick simulation
     */
    async populateNodeDropdown() {
        const select = document.getElementById('quick-sim-node');
        if (!select) return;

        try {
            const response = await api.getNodes();
            if (response.success) {
                const options = response.data.map(node =>
                    `<option value="${node.node_id}">${node.node_id} - ${node.node_name}</option>`
                ).join('');
                select.innerHTML = '<option value="">Select a node...</option>' + options;
            }
        } catch (error) {
            console.error('Failed to load nodes:', error);
        }
    }

    /**
     * Handle node click in visualization
     */
    handleNodeClick(node) {
        this.selectedNode = node;
        this.showNodeDetails(node);
        this.networkViz.highlightNode(node.id, true);
    }

    /**
     * Handle node hover
     */
    handleNodeHover(node, isHover) {
        // Could show tooltip or highlight related nodes
    }

    /**
     * Show node details in info panel
     */
    async showNodeDetails(node) {
        const container = document.getElementById('node-details');

        container.innerHTML = `
            <div class="node-info">
                <h3>${node.id}</h3>
                <div class="info-row">
                    <span class="info-label">Name</span>
                    <span class="info-value">${node.label}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Type</span>
                    <span class="info-value">${node.type}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Region</span>
                    <span class="info-value">${node.region}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Status</span>
                    <span class="info-value"><span class="status-badge ${node.status}">${node.status}</span></span>
                </div>
                <div class="info-row">
                    <span class="info-label">Customers</span>
                    <span class="info-value">${formatNumber(node.customers)}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Critical</span>
                    <span class="info-value">${node.critical ? 'Yes' : 'No'}</span>
                </div>
            </div>
        `;

        // Load additional details
        try {
            const response = await api.getNode(node.id);
            if (response.success) {
                const data = response.data;
                container.innerHTML += `
                    <div class="node-info" style="margin-top: 1rem;">
                        <h3>Redundancy</h3>
                        <div class="info-row">
                            <span class="info-label">Has Redundancy</span>
                            <span class="info-value">${data.redundancy_info?.has_redundancy ? 'Yes' : 'No'}</span>
                        </div>
                        ${data.redundancy_info?.redundant_pair ? `
                        <div class="info-row">
                            <span class="info-label">Redundant Pair</span>
                            <span class="info-value">${data.redundancy_info.redundant_pair}</span>
                        </div>
                        ` : ''}
                        <div class="info-row">
                            <span class="info-label">Upstream Nodes</span>
                            <span class="info-value">${data.redundancy_info?.upstream_count || 0}</span>
                        </div>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Failed to load node details:', error);
        }
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Reset view button
        document.getElementById('reset-view-btn')?.addEventListener('click', () => {
            this.networkViz.resetView();
        });

        // Refresh button
        document.getElementById('refresh-btn')?.addEventListener('click', async () => {
            await this.refresh();
        });

        // Quick simulation button
        document.getElementById('quick-sim-btn')?.addEventListener('click', async () => {
            await this.runQuickSimulation();
        });

        // Reset simulation button
        document.getElementById('reset-sim-btn')?.addEventListener('click', async () => {
            await this.resetSimulations();
        });
    }

    /**
     * Run quick simulation
     */
    async runQuickSimulation() {
        const nodeId = document.getElementById('quick-sim-node')?.value;
        const failureType = document.getElementById('quick-sim-type')?.value;
        const severity = document.getElementById('quick-sim-severity')?.value;

        if (!nodeId) {
            alert('Please select a node');
            return;
        }

        try {
            const response = await api.simulateFailure({
                target_id: nodeId,
                target_type: 'node',
                failure_type: failureType,
                severity: severity
            });

            if (response.success) {
                alert(`Simulation created: ${response.data.incident_id}\nAffected customers: ${formatNumber(response.data.affected_customers)}`);
                await this.refresh();
            }
        } catch (error) {
            alert(`Simulation failed: ${error.message}`);
        }
    }

    /**
     * Reset all simulations
     */
    async resetSimulations() {
        if (!confirm('Reset all simulations and restore network?')) {
            return;
        }

        try {
            await api.resetSimulations();
            await this.refresh();
        } catch (error) {
            alert(`Reset failed: ${error.message}`);
        }
    }

    /**
     * Refresh all data
     */
    async refresh() {
        await this.networkViz.refresh();
        await this.loadDashboardData();
    }

    /**
     * Start auto-refresh
     */
    startAutoRefresh(interval = 30000) {
        this.refreshInterval = setInterval(() => {
            this.loadDashboardData();
        }, interval);
    }

    /**
     * Stop auto-refresh
     */
    stopAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}


/**
 * Simulation Page Controller
 */
class SimulationPage {
    constructor() {
        this.networkViz = null;
        this.selectedNodes = [];
    }

    async initialize() {
        // Initialize network visualizer
        this.networkViz = new NetworkVisualizer('sim-network-graph', {
            onNodeClick: (node) => this.handleNodeClick(node)
        });

        await this.networkViz.initialize();

        // Populate dropdowns
        await this.populateTargetDropdown();
        await this.populateComparisonNodes();

        // Setup event listeners
        this.setupEventListeners();
    }

    async populateTargetDropdown() {
        const select = document.getElementById('target-id');
        if (!select) return;

        const targetType = document.getElementById('target-type')?.value || 'node';

        try {
            let response;
            if (targetType === 'node') {
                response = await api.getNodes();
            } else {
                response = await api.getLinks();
            }

            if (response.success) {
                const idField = targetType === 'node' ? 'node_id' : 'link_id';
                const nameField = targetType === 'node' ? 'node_name' : 'link_type';

                const options = response.data.map(item =>
                    `<option value="${item[idField]}">${item[idField]} - ${item[nameField]}</option>`
                ).join('');
                select.innerHTML = '<option value="">Select target...</option>' + options;
            }
        } catch (error) {
            console.error('Failed to load targets:', error);
        }
    }

    async populateComparisonNodes() {
        const container = document.getElementById('comparison-nodes');
        if (!container) return;

        try {
            const response = await api.getNodes({ type: 'core' });
            const aggResponse = await api.getNodes({ type: 'aggregation' });

            const nodes = [...(response.data || []), ...(aggResponse.data || [])];

            container.innerHTML = nodes.map(node =>
                `<span class="node-chip" data-node-id="${node.node_id}">${node.node_id}</span>`
            ).join('');

            // Add click handlers
            container.querySelectorAll('.node-chip').forEach(chip => {
                chip.addEventListener('click', () => {
                    chip.classList.toggle('selected');
                });
            });
        } catch (error) {
            console.error('Failed to load comparison nodes:', error);
        }
    }

    handleNodeClick(node) {
        // Select node in dropdown
        const select = document.getElementById('target-id');
        if (select) {
            select.value = node.id;
        }
    }

    setupEventListeners() {
        // Target type change
        document.getElementById('target-type')?.addEventListener('change', () => {
            this.populateTargetDropdown();
        });

        // Preview button
        document.getElementById('preview-btn')?.addEventListener('click', async () => {
            await this.previewSimulation();
        });

        // Simulation form
        document.getElementById('simulation-form')?.addEventListener('submit', async (e) => {
            e.preventDefault();
            await this.runSimulation();
        });

        // Compare button
        document.getElementById('compare-btn')?.addEventListener('click', async () => {
            await this.compareScenarios();
        });
    }

    async previewSimulation() {
        const params = this.getSimulationParams();
        if (!params.target_id) {
            alert('Please select a target');
            return;
        }

        try {
            const response = await api.previewFailure(params);
            if (response.success) {
                this.showPreviewResults(response.data);
            }
        } catch (error) {
            alert(`Preview failed: ${error.message}`);
        }
    }

    async runSimulation() {
        const params = this.getSimulationParams();
        if (!params.target_id) {
            alert('Please select a target');
            return;
        }

        try {
            const response = await api.simulateFailure(params);
            if (response.success) {
                this.showSimulationResults(response.data);
                await this.networkViz.refresh();
            }
        } catch (error) {
            alert(`Simulation failed: ${error.message}`);
        }
    }

    getSimulationParams() {
        return {
            target_id: document.getElementById('target-id')?.value,
            target_type: document.getElementById('target-type')?.value,
            failure_type: document.getElementById('failure-type')?.value,
            severity: document.getElementById('severity')?.value
        };
    }

    showPreviewResults(data) {
        const container = document.getElementById('simulation-results');
        container.innerHTML = `
            <div class="preview-results">
                <h4>Preview (No Incident Created)</h4>
                <div class="result-item">
                    <span class="result-label">Potential Customers Affected</span>
                    <span class="result-value">${formatNumber(data.potential_impact?.affected_customers || 0)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Hourly Revenue at Risk</span>
                    <span class="result-value warning">${formatCurrency(data.potential_impact?.hourly_revenue_at_risk || 0)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Est. Restoration Time</span>
                    <span class="result-value">${formatDuration(data.potential_impact?.estimated_restoration_hours || 0)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Projected Total Loss</span>
                    <span class="result-value critical">${formatCurrency(data.potential_impact?.projected_loss || 0)}</span>
                </div>
            </div>
        `;
    }

    showSimulationResults(data) {
        const container = document.getElementById('simulation-results');
        container.innerHTML = `
            <div class="simulation-results">
                <h4>Incident Created: ${data.incident_id}</h4>
                <div class="result-item">
                    <span class="result-label">Affected Customers</span>
                    <span class="result-value critical">${formatNumber(data.affected_customers)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Revenue Loss/Hour</span>
                    <span class="result-value warning">${formatCurrency(data.revenue_loss_per_hour)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Est. Restoration</span>
                    <span class="result-value">${formatDuration(data.estimated_restoration_hours)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Total Projected Loss</span>
                    <span class="result-value critical">${formatCurrency(data.total_projected_loss)}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Redundancy Active</span>
                    <span class="result-value ${data.redundancy_available ? 'success' : ''}">${data.redundancy_available ? 'Yes' : 'No'}</span>
                </div>
                <div class="result-item">
                    <span class="result-label">Affected Regions</span>
                    <span class="result-value">${data.affected_regions.join(', ')}</span>
                </div>
            </div>
        `;

        // Show impact analysis
        if (data.impact_details) {
            const impactContainer = document.getElementById('impact-analysis');
            impactContainer.innerHTML = `
                <div class="impact-details">
                    <h4>Customer Impact by Tier</h4>
                    ${Object.entries(data.impact_details.customer_impact?.by_tier || {}).map(([tier, count]) => `
                        <div class="result-item">
                            <span class="result-label">${tier.charAt(0).toUpperCase() + tier.slice(1)}</span>
                            <span class="result-value">${formatNumber(count)}</span>
                        </div>
                    `).join('')}

                    <h4 style="margin-top: 1rem;">Recommendations</h4>
                    <ul style="font-size: 0.875rem; color: var(--text-secondary); padding-left: 1.5rem;">
                        ${(data.recommendations || []).map(rec => `<li>${rec}</li>`).join('')}
                    </ul>
                </div>
            `;
        }
    }

    async compareScenarios() {
        const selected = document.querySelectorAll('#comparison-nodes .node-chip.selected');
        const nodeIds = Array.from(selected).map(chip => chip.dataset.nodeId);

        if (nodeIds.length < 2) {
            alert('Please select at least 2 nodes to compare');
            return;
        }

        try {
            const response = await api.compareFailures(nodeIds);
            if (response.success) {
                this.showComparisonResults(response.data);
            }
        } catch (error) {
            alert(`Comparison failed: ${error.message}`);
        }
    }

    showComparisonResults(data) {
        const container = document.getElementById('comparison-results');
        container.innerHTML = `
            <table class="comparison-table">
                <thead>
                    <tr>
                        <th>Node</th>
                        <th>Type</th>
                        <th>Affected Nodes</th>
                        <th>Affected Customers</th>
                        <th>Regions</th>
                        <th>Redundancy</th>
                    </tr>
                </thead>
                <tbody>
                    ${data.scenarios.map(s => `
                        <tr>
                            <td>${s.node_id}</td>
                            <td>${s.node_type}</td>
                            <td>${s.affected_nodes}</td>
                            <td>${formatNumber(s.affected_customers)}</td>
                            <td>${s.affected_regions}</td>
                            <td>${s.has_redundancy ? 'Yes' : 'No'}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
            <p style="margin-top: 1rem; font-size: 0.875rem; color: var(--text-secondary);">
                Highest impact: <strong>${data.highest_impact_node}</strong>
            </p>
        `;
    }
}
