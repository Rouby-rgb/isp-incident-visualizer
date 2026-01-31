/**
 * Network Visualizer using D3.js
 *
 * Renders the ISP network topology as an interactive graph.
 */

class NetworkVisualizer {
    constructor(containerId, options = {}) {
        this.containerId = containerId;
        this.container = document.getElementById(containerId);
        this.options = {
            width: options.width || this.container.clientWidth || 800,
            height: options.height || this.container.clientHeight || 500,
            nodeRadius: {
                core: 25,
                aggregation: 18,
                access: 12
            },
            ...options
        };

        this.nodes = [];
        this.links = [];
        this.simulation = null;
        this.svg = null;
        this.g = null;
        this.zoom = null;

        this.onNodeClick = options.onNodeClick || (() => {});
        this.onNodeHover = options.onNodeHover || (() => {});
    }

    /**
     * Initialize the visualization
     */
    async initialize() {
        // Clear existing content
        this.container.innerHTML = '';

        // Create SVG
        this.svg = d3.select(`#${this.containerId}`)
            .append('svg')
            .attr('width', '100%')
            .attr('height', '100%')
            .attr('viewBox', `0 0 ${this.options.width} ${this.options.height}`);

        // Create zoom behavior
        this.zoom = d3.zoom()
            .scaleExtent([0.3, 3])
            .on('zoom', (event) => {
                this.g.attr('transform', event.transform);
            });

        this.svg.call(this.zoom);

        // Create main group for transformations
        this.g = this.svg.append('g');

        // Create groups for links and nodes
        this.linksGroup = this.g.append('g').attr('class', 'links');
        this.nodesGroup = this.g.append('g').attr('class', 'nodes');

        // Load and render data
        await this.loadData();
        this.render();
    }

    /**
     * Load topology data from API
     */
    async loadData() {
        try {
            const response = await api.getTopologyGraph();
            if (response.success) {
                this.nodes = response.data.nodes;
                this.links = response.data.edges;
            }
        } catch (error) {
            console.error('Failed to load topology:', error);
        }
    }

    /**
     * Render the network graph
     */
    render() {
        // Create force simulation
        this.simulation = d3.forceSimulation(this.nodes)
            .force('link', d3.forceLink(this.links)
                .id(d => d.id)
                .distance(d => {
                    // Longer distance for core-to-aggregation links
                    if (d.type === 'core_to_aggregation') return 120;
                    if (d.type === 'aggregation_to_access') return 80;
                    return 100;
                }))
            .force('charge', d3.forceManyBody().strength(-300))
            .force('center', d3.forceCenter(this.options.width / 2, this.options.height / 2))
            .force('collision', d3.forceCollide().radius(d => this.getNodeRadius(d.type) + 10));

        // Render links
        const link = this.linksGroup.selectAll('line')
            .data(this.links)
            .join('line')
            .attr('class', d => `link-line ${d.style || ''} ${d.status}`)
            .attr('stroke', d => d.status === 'failed' ? '#ef4444' : '#334155')
            .attr('stroke-width', d => Math.max(1, d.bandwidth / 50))
            .attr('stroke-dasharray', d => d.style === 'dashed' ? '5,5' : null);

        // Render nodes
        const node = this.nodesGroup.selectAll('g')
            .data(this.nodes)
            .join('g')
            .attr('class', 'node-group')
            .call(d3.drag()
                .on('start', (event, d) => this.dragStarted(event, d))
                .on('drag', (event, d) => this.dragged(event, d))
                .on('end', (event, d) => this.dragEnded(event, d)));

        // Node circles
        node.append('circle')
            .attr('class', 'node-circle')
            .attr('r', d => this.getNodeRadius(d.type))
            .attr('fill', d => this.getNodeColor(d))
            .attr('stroke', d => d.critical ? '#f59e0b' : '#1e293b')
            .attr('stroke-width', d => d.critical ? 3 : 2)
            .on('click', (event, d) => this.onNodeClick(d))
            .on('mouseover', (event, d) => this.onNodeHover(d, true))
            .on('mouseout', (event, d) => this.onNodeHover(d, false));

        // Node labels
        node.append('text')
            .attr('class', 'node-label')
            .attr('dy', d => this.getNodeRadius(d.type) + 12)
            .attr('text-anchor', 'middle')
            .text(d => d.id)
            .style('font-size', '9px')
            .style('fill', '#94a3b8');

        // Update positions on simulation tick
        this.simulation.on('tick', () => {
            link
                .attr('x1', d => d.source.x)
                .attr('y1', d => d.source.y)
                .attr('x2', d => d.target.x)
                .attr('y2', d => d.target.y);

            node.attr('transform', d => `translate(${d.x},${d.y})`);
        });
    }

    /**
     * Get node radius based on type
     */
    getNodeRadius(type) {
        return this.options.nodeRadius[type] || 15;
    }

    /**
     * Get node color based on status and type
     */
    getNodeColor(node) {
        // Status takes precedence
        if (node.status === 'failed') return '#ef4444';
        if (node.status === 'degraded') return '#f59e0b';
        if (node.status === 'affected') return '#f97316';

        // Otherwise use type color
        const typeColors = {
            core: '#8b5cf6',
            aggregation: '#3b82f6',
            access: '#22c55e'
        };
        return typeColors[node.type] || '#64748b';
    }

    /**
     * Drag event handlers
     */
    dragStarted(event, d) {
        if (!event.active) this.simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
    }

    dragged(event, d) {
        d.fx = event.x;
        d.fy = event.y;
    }

    dragEnded(event, d) {
        if (!event.active) this.simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
    }

    /**
     * Update node status
     */
    updateNodeStatus(nodeId, status) {
        const node = this.nodes.find(n => n.id === nodeId);
        if (node) {
            node.status = status;
            this.nodesGroup.selectAll('.node-circle')
                .filter(d => d.id === nodeId)
                .attr('fill', this.getNodeColor(node));
        }
    }

    /**
     * Highlight a node
     */
    highlightNode(nodeId, highlight = true) {
        this.nodesGroup.selectAll('.node-circle')
            .filter(d => d.id === nodeId)
            .attr('stroke-width', highlight ? 5 : 2)
            .attr('stroke', highlight ? '#3b82f6' : '#1e293b');
    }

    /**
     * Reset view to center
     */
    resetView() {
        this.svg.transition()
            .duration(750)
            .call(this.zoom.transform, d3.zoomIdentity);
    }

    /**
     * Refresh the visualization
     */
    async refresh() {
        await this.loadData();

        // Update nodes
        this.nodesGroup.selectAll('.node-circle')
            .data(this.nodes, d => d.id)
            .attr('fill', d => this.getNodeColor(d));

        // Update links
        this.linksGroup.selectAll('line')
            .data(this.links, d => d.id)
            .attr('stroke', d => d.status === 'failed' ? '#ef4444' : '#334155');
    }

    /**
     * Get nodes data
     */
    getNodes() {
        return this.nodes;
    }
}
