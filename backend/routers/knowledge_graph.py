"""Energy Knowledge Graph Endpoints (/api/v1/knowledge-graph)."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from nexus_ai.knowledge.graph import CampusEnergyKnowledgeGraph

router = APIRouter(prefix="/knowledge-graph", tags=["Energy Knowledge Graph"])
_kg = CampusEnergyKnowledgeGraph()


@router.get("")
def get_knowledge_graph(
    building_id: Optional[str] = Query(default="all"),
    db: Session = Depends(get_db),
):
    return _kg.export_subgraph(db, building_id=building_id)


@router.get("/propagate")
def propagation_query(
    node_id: str = Query(default="BLDG:Academic_Block_1"),
    db: Session = Depends(get_db),
):
    return _kg.propagation_analysis(db, start_node=node_id)
