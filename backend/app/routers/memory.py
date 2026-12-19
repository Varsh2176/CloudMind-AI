from typing import Optional
from fastapi import APIRouter, Query
from app.memory_adapter import get_memory_adapter
from app.models import MemoryQueryRequest, ReflectRequest

router = APIRouter(prefix="/api/memory", tags=["Memory"])


@router.get("")
def list_memories(
    memory_type: Optional[str] = Query(default=None),
    team: Optional[str] = Query(default=None),
):
    adapter = get_memory_adapter()
    mt = None if (not memory_type or memory_type == "all") else memory_type
    tm = None if (not team or team == "all") else team
    items = adapter.list_all(memory_type=mt, team=tm)
    return {
        "adapter_mode": adapter.mode,
        "bank_id": adapter.bank_id,
        "count": len(items),
        "items": items,
    }


@router.post("/recall")
def recall_memories(payload: MemoryQueryRequest):
    adapter = get_memory_adapter()
    results = adapter.recall(
        query=payload.query,
        memory_types=payload.memory_types,
        limit=payload.limit,
    )
    return {
        "adapter_mode": adapter.mode,
        "bank_id": adapter.bank_id,
        "query": payload.query,
        "count": len(results),
        "results": results,
    }


@router.post("/reflect")
def reflect_memories(payload: ReflectRequest):
    adapter = get_memory_adapter()
    return adapter.reflect(query=payload.query)
