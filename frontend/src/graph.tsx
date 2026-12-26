import { useState } from "react";
import {
	ReactFlow,
	Background,
	Controls,
	MarkerType,
	Position,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Database, GitBranch } from "lucide-react";
import { useReport, Refs } from "./workspace";
import { Badge } from "./pages";
import { ids, label, resourceName } from "./api";
export default function Graph() {
	const { report: r, facts } = useReport();
	const all = r.dependency_nodes,
		links = r.dependency_edges;
	const [chosen, set] = useState(all[0]?.node_id);
	if (!links.length)
		return (
			<section className="panel stack">
				<h2>
					<GitBranch />
					No dependency edges recorded
				</h2>
				<p>
					Resource: {resourceName(r.original_signal.resource_id)}. No verified
					topology is available in this investigation.
				</p>
			</section>
		);
	const depth = new Map<string, number>();
	let frontier = all.filter(
		(n) => !links.some((l) => l.target_node_id === n.node_id),
	);
	let layer = 0;
	while (depth.size < all.length) {
		if (!frontier.length)
			frontier = all.filter((n) => !depth.has(n.node_id)).slice(0, 1);
		for (const n of frontier) depth.set(n.node_id, layer);
		frontier = all.filter(
			(n) =>
				!depth.has(n.node_id) &&
				links.some(
					(l) =>
						l.target_node_id === n.node_id &&
						depth.get(l.source_node_id) === layer,
				),
		);
		layer++;
	}
	const nodes = all.map((n) => {
		const col = depth.get(n.node_id) || 0,
			siblings = all.filter((m) => depth.get(m.node_id) === col);
		const impact = r.impacts.find((i) => i.resource === n.resource_name);
		const origin = r.diagnosis.originating_resource === n.resource_name;
		const status = origin
			? "Verified origin"
			: impact?.status === "direct"
				? "Direct impact"
				: impact?.status === "observed_propagation"
					? "Observed propagation"
					: impact?.status === "potential"
						? "Potential impact"
						: impact?.status === "concurrent_failure"
							? "Concurrent failure observed"
							: impact?.status === "unknown"
								? "Impact unknown"
								: impact
									? label(impact.status)
									: "Not assessed";
		return {
			id: n.node_id,
			type: "default",
			sourcePosition: Position.Right,
			targetPosition: Position.Left,
			position: {
				x: col * 330,
				y: (siblings.indexOf(n) - (siblings.length - 1) / 2) * 155,
			},
			selected: chosen === n.node_id,
			className:
				origin || impact?.status === "direct"
					? "failure"
					: impact
						? "downstream"
						: "",
			data: {
				label: (
					<>
						<Database />
						<b>{resourceName(n.resource_name)}</b>
						<small>{status}</small>
					</>
				),
			},
		};
	});
	const edgeId = (l: (typeof links)[number]) =>
		[
			l.source_node_id,
			l.target_node_id,
			l.relationship_type,
			...ids(l.evidence_references),
		].join(":");
	const edges = links.map((l) => ({
		id: edgeId(l),
		source: l.source_node_id,
		target: l.target_node_id,
		markerEnd: { type: MarkerType.ArrowClosed, color: "#7faef6" },
		label: label(l.relationship_type),
		labelStyle: { fill: "#c6d5e9", fontSize: 11 },
		labelBgStyle: { fill: "#111620", fillOpacity: 0.95 },
		labelBgPadding: [6, 3] as [number, number],
		style: { stroke: "#7faef6", strokeWidth: 2 },
	}));
	const resource = all.find((n) => n.node_id === chosen);
	const name = resource?.resource_name;
	return (
		<section className="panel stack">
			<div className="between">
				<h2>
					<GitBranch />
					Dependency graph
				</h2>
				<small>
					{nodes.length} resources · {edges.length} edges
				</small>
			</div>
			<p>
				Arrows point from provider to dependent. Select a resource to inspect
				its evidence. An unclassified dependency is not assumed healthy.
			</p>
			<div className="row impact-legend">
				<Badge value="Verified origin" />
				<Badge value="Direct impact" />
				<Badge value="Observed propagation" />
				<Badge value="Potential impact" />
				<Badge value="Concurrent failure observed" />
				<Badge value="Impact unknown" />
			</div>
			<div className="graph">
				<ReactFlow
					nodes={nodes}
					edges={edges}
					nodesDraggable={false}
					nodesConnectable={false}
					onNodeClick={(_, node) => set(node.id)}
					fitView
					minZoom={0.08}
					maxZoom={2}
					fitViewOptions={{ maxZoom: 1.2 }}
					colorMode="dark"
				>
					<Background color="#364356" />
					<Controls showInteractive={false} />
				</ReactFlow>
			</div>
			<h2>{resourceName(name)}</h2>
			<small>
				{label(resource?.resource_type)} ·{" "}
				{resource?.resource_name === r.diagnosis.originating_resource
					? "Verified originating resource"
					: label(r.impacts.find((i) => i.resource === name)?.status)}
			</small>
			<Refs keys={ids(facts.filter((f) => f.resource_id === name))} />
			{links
				.filter(
					(l) => l.source_node_id === chosen || l.target_node_id === chosen,
				)
				.map((l) => (
					<div className="row" key={edgeId(l)}>
						{resourceName(
							all.find((n) => n.node_id === l.source_node_id)?.resource_name,
						)}{" "}
						→{" "}
						{resourceName(
							all.find((n) => n.node_id === l.target_node_id)?.resource_name,
						)}{" "}
						· {label(l.relationship_type)}
						<Refs keys={ids(l.evidence_references)} />
					</div>
				))}
		</section>
	);
}
