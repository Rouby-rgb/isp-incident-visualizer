/**
 * API Client for ISP Incident Impact Visualizer
 *
 * Provides a centralized interface for all backend API calls.
 */

class APIClient {
    constructor(baseUrl = '') {
        this.baseUrl = baseUrl;
    }

    /**
     * Make an HTTP request to the API
     */
    async request(endpoint, options = {}) {
        const url = `${this.baseUrl}${endpoint}`;
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
            },
        };

        const mergedOptions = {
            ...defaultOptions,
            ...options,
            headers: {
                ...defaultOptions.headers,
                ...options.headers,
            },
        };

        try {
            const response = await fetch(url, mergedOptions);
            const data = await response.json();

            if (!response.ok) {
                throw new APIError(data.error || 'Request failed', response.status, data);
            }

            return data;
        } catch (error) {
            if (error instanceof APIError) {
                throw error;
            }
            throw new APIError(error.message, 0, null);
        }
    }

    // Topology endpoints
    async getTopology() {
        return this.request('/api/topology');
    }

    async getTopologySummary() {
        return this.request('/api/topology/summary');
    }

    async reloadTopology() {
        return this.request('/api/topology/reload', { method: 'POST' });
    }

    async getNodes(filters = {}) {
        const params = new URLSearchParams(filters).toString();
        const endpoint = params ? `/api/nodes?${params}` : '/api/nodes';
        return this.request(endpoint);
    }

    async getNode(nodeId) {
        return this.request(`/api/nodes/${nodeId}`);
    }

    async getNodeRedundancy(nodeId) {
        return this.request(`/api/nodes/${nodeId}/redundancy`);
    }

    async getLinks(filters = {}) {
        const params = new URLSearchParams(filters).toString();
        const endpoint = params ? `/api/links?${params}` : '/api/links';
        return this.request(endpoint);
    }

    async getLink(linkId) {
        return this.request(`/api/links/${linkId}`);
    }

    async getRegions() {
        return this.request('/api/regions');
    }

    async getServiceTiers() {
        return this.request('/api/service-tiers');
    }

    // Simulation endpoints
    async simulateFailure(params) {
        return this.request('/api/simulate-failure', {
            method: 'POST',
            body: JSON.stringify(params),
        });
    }

    async previewFailure(params) {
        return this.request('/api/simulate-failure/preview', {
            method: 'POST',
            body: JSON.stringify(params),
        });
    }

    async resolveIncident(incidentId) {
        return this.request(`/api/simulate-failure/resolve/${incidentId}`, {
            method: 'POST',
        });
    }

    async resetSimulations() {
        return this.request('/api/simulate-failure/reset', {
            method: 'POST',
        });
    }

    async getActiveFailures() {
        return this.request('/api/simulate-failure/active');
    }

    async compareFailures(nodeIds) {
        return this.request('/api/simulate-failure/compare', {
            method: 'POST',
            body: JSON.stringify({ node_ids: nodeIds }),
        });
    }

    // Impact endpoints
    async getIncidents(filters = {}) {
        const params = new URLSearchParams(filters).toString();
        const endpoint = params ? `/api/incidents?${params}` : '/api/incidents';
        return this.request(endpoint);
    }

    async getIncident(incidentId) {
        return this.request(`/api/incidents/${incidentId}`);
    }

    async getIncidentImpact(incidentId) {
        return this.request(`/api/incidents/${incidentId}/impact`);
    }

    async getIncidentStatistics() {
        return this.request('/api/incidents/statistics');
    }

    async getRevenueSummary() {
        return this.request('/api/revenue/summary');
    }

    async getRevenueAtRisk(nodeId) {
        return this.request(`/api/revenue/at-risk/${nodeId}`);
    }

    async getVulnerabilityReport() {
        return this.request('/api/vulnerability-report');
    }

    // Dashboard endpoints
    async getDashboardOverview() {
        return this.request('/api/dashboard/overview');
    }

    async getNetworkStatus() {
        return this.request('/api/dashboard/network-status');
    }

    async getTopologyGraph() {
        return this.request('/api/dashboard/topology-graph');
    }

    async getCurrentImpactSummary() {
        return this.request('/api/dashboard/impact-summary');
    }
}

/**
 * Custom API Error class
 */
class APIError extends Error {
    constructor(message, status, data) {
        super(message);
        this.name = 'APIError';
        this.status = status;
        this.data = data;
    }
}

// Create global API client instance
const api = new APIClient();

// Utility functions
function formatCurrency(value) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
    }).format(value);
}

function formatNumber(value) {
    return new Intl.NumberFormat('en-US').format(value);
}

function formatDuration(hours) {
    if (hours < 1) {
        return `${Math.round(hours * 60)} minutes`;
    }
    const h = Math.floor(hours);
    const m = Math.round((hours - h) * 60);
    if (m === 0) {
        return `${h} hour${h !== 1 ? 's' : ''}`;
    }
    return `${h}h ${m}m`;
}

function getStatusColor(status) {
    const colors = {
        operational: '#22c55e',
        degraded: '#f59e0b',
        failed: '#ef4444',
        affected: '#f97316',
    };
    return colors[status] || '#64748b';
}

function getNodeTypeColor(type) {
    const colors = {
        core: '#8b5cf6',
        aggregation: '#3b82f6',
        access: '#22c55e',
    };
    return colors[type] || '#64748b';
}
