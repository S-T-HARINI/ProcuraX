"""
Regression tests for null-safety in optimizer landed costs and falsy-zero / conflict handling in the evidence graph.
"""

from procurax.graph import build_procurement_graph
from procurax.optimizer import optimize_allocation


def test_optimizer_preserves_null_transport_cost():
    suppliers = [
        {
            "supplier_id": "SUP-NO-FREIGHT",
            "supplier_name": "Missing Freight Supplier",
            "unit_price": 50.0,
            "transport_cost": None,
            "moq": 10,
            "capacity": 200,
            "currency": "INR",
        }
    ]

    res = optimize_allocation(suppliers, demand=100)
    assert res["is_feasible"] is True
    assert res["allocated_demand"] == 100
    assert res["total_cost"] is None
    assert res["budget_utilized_pct"] is None
    assert len(res["allocations"]) == 1

    alloc = res["allocations"][0]
    assert alloc["transport_cost"] is None
    assert alloc["unit_transport_cost"] is None
    assert alloc["landed_cost"] is None
    assert alloc["cost_per_unit"] is None
    assert alloc["cost_breakdown"]["is_complete"] is False
    assert "transport_cost" in alloc["cost_breakdown"]["missing_cost_inputs"]
    assert any("transport_cost" in w for w in res["warnings"])


def test_graph_preserves_explicit_zero_cost_and_budget():
    suppliers = [
        {
            "supplier_id": "SUP-001",
            "supplier_name": "Zero Cost Sample",
            "unit_price": 0.0,
            "transport_cost": 0.0,
            "moq": 1,
            "capacity": 100,
            "currency": "INR",
            "claims": [],
        }
    ]
    allocation = {
        "status": "optimal",
        "is_feasible": True,
        "requested_demand": 0,
        "target_demand": 999,
        "allocated_demand": 0,
        "total_allocated_quantity": 999,
        "total_cost": 0.0,
        "total_landed_cost": 999.0,
        "budget": 0.0,
        "budget_limit": 999.0,
        "allocations": [
            {
                "supplier_id": "SUP-001",
                "allocated_quantity": 0,
                "landed_cost": 0.0,
                "effective_unit_price": 0.0,
                "cost_breakdown": {
                    "total_landed_cost": 999.0,
                    "cost_per_unit": 999.0,
                },
            }
        ],
    }

    graph = build_procurement_graph(suppliers, allocation)
    rec = next(n for n in graph["nodes"] if n["id"] == "decision:recommendation")
    assert rec["demanded_quantity"] == 0
    assert rec["allocated_quantity"] == 0
    assert rec["total_procurement_cost"] == 0.0
    assert rec["budget"] == 0.0

    alloc_node = next(n for n in graph["nodes"] if n["id"] == "allocation:SUP-001")
    assert alloc_node["total_landed_cost"] == 0.0
    assert alloc_node["cost_per_unit"] == 0.0


def test_graph_keeps_conflicting_fields_for_multiple_suppliers():
    suppliers = [
        {
            "supplier_id": "SUP-001",
            "supplier_name": "Alpha",
            "unit_price": 80.0,
            "transport_cost": 100.0,
            "capacity": 100,
            "moq": 10,
            "conflicting_fields": ["unit_price"],
            "claims": [],
        },
        {
            "supplier_id": "SUP-002",
            "supplier_name": "Beta",
            "unit_price": 75.0,
            "transport_cost": 100.0,
            "capacity": 100,
            "moq": 10,
            "conflicting_fields": ["unit_price"],
            "claims": [],
        },
    ]

    graph = build_procurement_graph(suppliers)
    conflict_edges = [e for e in graph["edges"] if e["relation_type"] == "HAS_CONFLICT"]
    conflict_suppliers = {e["source"] for e in conflict_edges}
    assert conflict_suppliers == {"supplier:SUP-001", "supplier:SUP-002"}
