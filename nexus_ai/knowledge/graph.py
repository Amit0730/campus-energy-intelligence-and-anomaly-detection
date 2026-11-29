"""NetworkX Energy Knowledge Graph: Campus -> Building -> Floor -> Equipment -> Meter -> Telemetry -> Incident -> Maintenance -> Outcome."""

import json
from typing import Any, Dict, List
import networkx as nx
from sqlalchemy.orm import Session

from backend.db_models import Building, Equipment, Incident, MaintenanceTicket


class CampusEnergyKnowledgeGraph:
    """Builds and queries the multi-layer structural and operational dependency graph."""

    def __init__(self):
        self.graph = nx.DiGraph()

    def build_from_db(self, db: Session) -> nx.DiGraph:
        g = nx.DiGraph()
        g.add_node("CAMPUS_ROOT", kind="Campus", label="Campus Microgrid")

        buildings = db.query(Building).all()
        for b in buildings:
            b_node = f"BLDG:{b.building_id}"
            g.add_node(b_node, kind="Building", label=b.name, building_type=b.building_type, area_sqm=b.area_sqm, cmd_limit_kva=b.cmd_limit_kva)
            g.add_edge("CAMPUS_ROOT", b_node, relation="CONTAINS_BUILDING")

            for floor_idx in range(1, max(1, b.twin_floors) + 1):
                f_node = f"FLOOR:{b.building_id}:F{floor_idx}"
                g.add_node(f_node, kind="Floor", label=f"{b.name} Floor {floor_idx}")
                g.add_edge(b_node, f_node, relation="HAS_FLOOR")

        for eq in db.query(Equipment).all():
            e_node = f"EQ:{eq.equipment_id}"
            g.add_node(e_node, kind="Equipment", category=eq.category, label=eq.name, health_score=eq.health_score, status=eq.status, rated_kw=eq.rated_kw)
            b_node = f"BLDG:{eq.building_id}"
            if eq.parent_equipment_id:
                p_node = f"EQ:{eq.parent_equipment_id}"
                g.add_edge(p_node, e_node, relation="FEEDS_POWER_TO")
            else:
                g.add_edge(b_node, e_node, relation="HOUSES_EQUIPMENT")

            if eq.category == "Meter":
                m_node = f"MTR:{eq.building_id}"
                g.add_node(m_node, kind="Meter", label=f"Smart Meter {eq.building_id}")
                g.add_edge(e_node, m_node, relation="RECORDS_METER")
                t_node = f"TEL:{eq.building_id}"
                g.add_node(t_node, kind="Telemetry", label=f"Hourly Stream {eq.building_id}")
                g.add_edge(m_node, t_node, relation="EMITS_TELEMETRY")

        for inc in db.query(Incident).order_by(Incident.detected_at.desc()).limit(40).all():
            i_node = f"INC:{inc.incident_id}"
            g.add_node(i_node, kind="Incident", label=inc.title[:50], state=inc.state, severity=inc.severity, energy_loss_kwh=inc.estimated_energy_loss_kwh)
            t_node = f"TEL:{inc.building_id}"
            if g.has_node(t_node):
                g.add_edge(t_node, i_node, relation="TRIGGERED_INCIDENT")
            if inc.equipment_id and g.has_node(f"EQ:{inc.equipment_id}"):
                g.add_edge(f"EQ:{inc.equipment_id}", i_node, relation="IMPLICATED_IN")
            if inc.verification_json and inc.verification_json != "{}":
                o_node = f"OUTCOME:{inc.incident_id}"
                g.add_node(o_node, kind="Outcome", label=f"Verified Outcome {inc.incident_id}", details=inc.verification_json[:120])
                g.add_edge(i_node, o_node, relation="PRODUCED_OUTCOME")

        for tk in db.query(MaintenanceTicket).order_by(MaintenanceTicket.created_at.desc()).limit(30).all():
            m_node = f"MAINT:{tk.ticket_id}"
            g.add_node(m_node, kind="MaintenanceAction", label=tk.title[:50], status=tk.status, priority=tk.priority)
            if tk.incident_id and g.has_node(f"INC:{tk.incident_id}"):
                g.add_edge(f"INC:{tk.incident_id}", m_node, relation="CREATED_MAINTENANCE")
            if g.has_node(f"EQ:{tk.equipment_id}"):
                g.add_edge(m_node, f"EQ:{tk.equipment_id}", relation="SERVICES_EQUIPMENT")

        self.graph = g
        return g

    def propagation_analysis(self, db: Session, start_node: str) -> Dict[str, Any]:
        g = self.build_from_db(db)
        if not g.has_node(start_node):
            return {"start_node": start_node, "found": False, "downstream": [], "upstream": []}
        downstream = list(nx.descendants(g, start_node))
        upstream = list(nx.ancestors(g, start_node))
        return {
            "start_node": start_node,
            "found": True,
            "node_attrs": dict(g.nodes[start_node]),
            "downstream_count": len(downstream),
            "downstream": [{"id": n, **dict(g.nodes[n])} for n in downstream[:25]],
            "upstream": [{"id": n, **dict(g.nodes[n])} for n in upstream[:15]],
        }

    def export_subgraph(self, db: Session, building_id: str | None = None) -> Dict[str, Any]:
        g = self.build_from_db(db)
        if building_id and building_id != "all":
            keep = {"CAMPUS_ROOT"}
            for node in g.nodes:
                if building_id in node:
                    keep.add(node)
                    keep.update(nx.descendants(g, node))
                    keep.update(nx.ancestors(g, node))
            sub = g.subgraph(keep)
        else:
            sub = g
        nodes = [{"id": n, **dict(sub.nodes[n])} for n in sub.nodes]
        edges = [{"source": u, "target": v, "relation": d.get("relation", "")} for u, v, d in sub.edges(data=True)]
        return {"node_count": len(nodes), "edge_count": len(edges), "nodes": nodes[:200], "edges": edges[:400]}
