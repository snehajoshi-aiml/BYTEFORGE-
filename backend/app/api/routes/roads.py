"""REST API endpoints for managing road network nodes, connections, and accessibility."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.route import (
    RoadAccessibilityUpdate,
    RoadNodeCreate,
    RoadNodeInfo,
    RoadSegmentCreate,
    RoadSegmentInfo,
)
from app.services.road_service import (
    RoadConflictError,
    RoadNotFoundError,
    create_road_node,
    create_road_segment,
    delete_road_segment,
    get_road_segment,
    list_road_nodes,
    list_road_segments,
    update_road_accessibility,
)

router = APIRouter(prefix="/roads", tags=["roads"])


@router.get("/nodes", response_model=list[RoadNodeInfo])
def get_nodes() -> list[RoadNodeInfo]:
    """List all road network junction nodes."""
    return list_road_nodes()


@router.post("/nodes", response_model=RoadNodeInfo, status_code=status.HTTP_201_CREATED)
def add_node(payload: RoadNodeCreate) -> RoadNodeInfo:
    """Store a new road junction node."""
    try:
        return create_road_node(payload)
    except RoadConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[RoadSegmentInfo])
def get_roads(
    accessible: bool | None = Query(default=None),
) -> list[RoadSegmentInfo]:
    """List road segments with optional accessibility filter."""
    return list_road_segments(accessible=accessible)


@router.get("/{segment_id}", response_model=RoadSegmentInfo)
def get_road(segment_id: str) -> RoadSegmentInfo:
    """Get details and live accessibility status for a road segment."""
    try:
        return get_road_segment(segment_id)
    except RoadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("", response_model=RoadSegmentInfo, status_code=status.HTTP_201_CREATED)
def add_road(payload: RoadSegmentCreate) -> RoadSegmentInfo:
    """Store a new road connection between two existing nodes."""
    try:
        return create_road_segment(payload)
    except RoadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except RoadConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch("/{segment_id}/accessibility", response_model=RoadSegmentInfo)
@router.put("/{segment_id}/accessibility", response_model=RoadSegmentInfo)
def modify_road_accessibility(
    segment_id: str,
    payload: RoadAccessibilityUpdate,
) -> RoadSegmentInfo:
    """Update road accessibility, road condition, or distance."""
    try:
        return update_road_accessibility(segment_id, payload)
    except RoadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except RoadConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.delete("/{segment_id}")
def remove_road(segment_id: str) -> dict[str, object]:
    """Delete a road segment."""
    try:
        delete_road_segment(segment_id)
    except RoadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except RoadConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {"status": "deleted", "id": segment_id}
