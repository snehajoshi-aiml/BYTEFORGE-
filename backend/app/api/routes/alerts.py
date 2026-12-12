"""REST API endpoints for emergency alerts."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.alert import (
    AlertCategory,
    AlertCreate,
    AlertResponse,
    AlertSeverity,
    AlertStatus,
    AlertUpdate,
)
from app.services.alert_service import (
    AlertNotFoundError,
    acknowledge_alert,
    create_alert,
    delete_alert,
    get_alert_by_id,
    list_alerts,
    resolve_alert,
    update_alert,
)

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertResponse])
def get_alerts(
    status_filter: AlertStatus | None = Query(default=None, alias="status"),
    severity: AlertSeverity | None = Query(default=None),
    category: AlertCategory | None = Query(default=None),
) -> list[AlertResponse]:
    """List emergency alerts with optional status, severity, and category filters."""
    return list_alerts(
        status_filter=status_filter,
        severity_filter=severity,
        category_filter=category,
    )


@router.get("/{alert_id}", response_model=AlertResponse)
def get_alert(alert_id: int) -> AlertResponse:
    """Get details for a single emergency alert."""
    try:
        return get_alert_by_id(alert_id)
    except AlertNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def issue_alert(payload: AlertCreate) -> AlertResponse:
    """Create a new emergency alert."""
    return create_alert(payload)


@router.put("/{alert_id}", response_model=AlertResponse)
def modify_alert(alert_id: int, payload: AlertUpdate) -> AlertResponse:
    """Update an emergency alert."""
    try:
        return update_alert(alert_id, payload)
    except AlertNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse)
def ack_alert(alert_id: int) -> AlertResponse:
    """Mark an emergency alert as acknowledged."""
    try:
        return acknowledge_alert(alert_id)
    except AlertNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("/{alert_id}/resolve", response_model=AlertResponse)
def close_alert(alert_id: int) -> AlertResponse:
    """Mark an emergency alert as resolved."""
    try:
        return resolve_alert(alert_id)
    except AlertNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete("/{alert_id}")
def remove_alert(alert_id: int) -> dict[str, object]:
    """Delete an emergency alert."""
    try:
        delete_alert(alert_id)
    except AlertNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return {"status": "deleted", "id": alert_id}
