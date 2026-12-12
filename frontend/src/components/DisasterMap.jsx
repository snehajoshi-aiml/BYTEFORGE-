import { useEffect, useMemo } from 'react'
import {
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  ZoomControl,
  useMap,
  useMapEvents,
} from 'react-leaflet'
import { DEMO_MAP_CENTER, DEMO_MAP_ZOOM } from '../data/demoOperationsData'
import {
  HAZARD_SEVERITY_STYLES,
  HAZARD_STATUS_META,
  HAZARD_TYPE_META,
  SHELTER_STYLES,
  createHazardDivIcon,
  createLocationPickerIcon,
  createRouteStartIcon,
  createShelterDivIcon,
  getShelterVisualKey,
} from '../utils/mapIcons'

function MapViewportController({ selectedItem, activeRoute, resetNonce }) {
  const map = useMap()

  useEffect(() => {
    if (!selectedItem) return
    const lat = selectedItem.latitude ?? selectedItem.lat
    const lng = selectedItem.longitude ?? selectedItem.lng
    if (typeof lat === 'number' && typeof lng === 'number') {
      map.flyTo([lat, lng], 15, { duration: 0.65 })
    }
  }, [map, selectedItem])

  useEffect(() => {
    if (!activeRoute?.route_coordinates?.length) return
    map.fitBounds(activeRoute.route_coordinates, {
      padding: [55, 55],
      maxZoom: 15,
      duration: 0.65,
    })
  }, [map, activeRoute])

  useEffect(() => {
    if (resetNonce === 0) return
    map.flyTo(DEMO_MAP_CENTER, DEMO_MAP_ZOOM, { duration: 0.65 })
  }, [map, resetNonce])

  return null
}

function MapClickPicker({
  isPickingLocation,
  isPickingRouteStart,
  onMapLocationPicked,
  onRouteStartPicked,
}) {
  useMapEvents({
    click(event) {
      const coords = {
        latitude: Number(event.latlng.lat.toFixed(4)),
        longitude: Number(event.latlng.lng.toFixed(4)),
      }
      if (isPickingLocation) {
        onMapLocationPicked(coords)
      } else if (isPickingRouteStart) {
        onRouteStartPicked(coords)
      }
    },
  })
  return null
}

function DisasterMap({
  shelters,
  hazards,
  roadSegments = [],
  activeRoute = null,
  routeVisible = true,
  routeStartPreview = null,
  visibleLayers,
  selectedItem,
  onSelectItem,
  resetNonce,
  onResetView,
  isPickingLocation = false,
  isPickingRouteStart = false,
  pickedLocation = null,
  onMapLocationPicked,
  onRouteStartPicked,
  onCancelPickingLocation,
  onCancelPickRouteStart,
}) {
  const visibleShelters = useMemo(
    () => (visibleLayers.shelters ? shelters : []),
    [shelters, visibleLayers.shelters]
  )

  const visibleHazards = useMemo(
    () =>
      hazards.filter(
        (hazard) =>
          hazard.status !== 'rejected' && Boolean(visibleLayers[hazard.hazard_type])
      ),
    [hazards, visibleLayers]
  )

  const passableSegments = useMemo(
    () =>
      visibleLayers.road_network
        ? roadSegments.filter((seg) => !seg.blocked)
        : [],
    [roadSegments, visibleLayers.road_network]
  )

  const blockedSegments = useMemo(
    () => roadSegments.filter((seg) => seg.blocked),
    [roadSegments]
  )

  const isAnyPickerActive = isPickingLocation || isPickingRouteStart

  return (
    <section
      className={`map-stage ${isAnyPickerActive ? 'map-stage--picking' : ''}`}
      aria-label="Interactive disaster relief map"
    >
      <div className="map-overlay-top">
        {isPickingLocation ? (
          <div className="map-picker-banner" role="status">
            <span>Click anywhere on the map to select hazard coordinates</span>
            <button
              type="button"
              className="map-reset-btn"
              onClick={onCancelPickingLocation}
            >
              Cancel Picker
            </button>
          </div>
        ) : isPickingRouteStart ? (
          <div className="map-picker-banner" role="status">
            <span>Click anywhere on the map to set your route starting point</span>
            <button
              type="button"
              className="map-reset-btn"
              onClick={onCancelPickRouteStart}
            >
              Cancel
            </button>
          </div>
        ) : (
          <span className="map-demo-pill">Synthetic Demo Scenario · OpenStreetMap</span>
        )}
        <button type="button" className="map-reset-btn" onClick={onResetView}>
          Center Map
        </button>
      </div>

      <MapContainer
        center={DEMO_MAP_CENTER}
        zoom={DEMO_MAP_ZOOM}
        scrollWheelZoom
        zoomControl={false}
        className="leaflet-map-canvas"
      >
        <ZoomControl position="bottomright" />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapViewportController
          selectedItem={selectedItem}
          activeRoute={activeRoute}
          resetNonce={resetNonce}
        />
        <MapClickPicker
          isPickingLocation={isPickingLocation}
          isPickingRouteStart={isPickingRouteStart}
          onMapLocationPicked={onMapLocationPicked}
          onRouteStartPicked={onRouteStartPicked}
        />

        {passableSegments.map((seg) => (
          <Polyline
            key={`road-${seg.id}`}
            positions={seg.coordinates}
            pathOptions={{
              color: '#64748b',
              weight: 2.5,
              opacity: 0.48,
            }}
          >
            <Popup className="bf-popup">
              <div className="popup-card">
                <div className="popup-header">
                  <span className="popup-type-tag" style={{ color: '#334155', backgroundColor: '#e2e8f0' }}>
                    {seg.id} · PASSABLE
                  </span>
                  <span className="popup-demo-tag">Synthetic Road</span>
                </div>
                <h4>{seg.name}</h4>
                <p className="popup-sub">
                  {seg.source_node} ↔ {seg.target_node} · {seg.distance_km.toFixed(2)} km
                </p>
                <p className="popup-desc">
                  Condition: {seg.road_condition} · Vehicle: {seg.vehicle_cost} min · Walk:{' '}
                  {seg.walking_cost} min
                </p>
              </div>
            </Popup>
          </Polyline>
        ))}

        {blockedSegments.map((seg) => (
          <Polyline
            key={`blocked-${seg.id}`}
            positions={seg.coordinates}
            pathOptions={{
              color: '#dc2626',
              weight: 5,
              opacity: 0.9,
              dashArray: '8 6',
            }}
          >
            <Popup className="bf-popup">
              <div className="popup-card">
                <div className="popup-header">
                  <span className="popup-type-tag" style={{ color: '#b91c1c', backgroundColor: '#fee2e2' }}>
                    {seg.id} · BLOCKED ROAD
                  </span>
                  <span className="popup-demo-tag">Verified Hazard</span>
                </div>
                <h4>{seg.name}</h4>
                <p className="popup-sub">
                  {seg.source_node} ↔ {seg.target_node} · {seg.distance_km.toFixed(2)} km
                </p>
                <p className="popup-desc">
                  Excluded from route calculation due to:{' '}
                  <strong>{seg.blocking_hazard_titles.join(', ') || 'Verified hazard'}</strong>
                </p>
              </div>
            </Popup>
          </Polyline>
        ))}

        {routeVisible && activeRoute?.route_coordinates?.length >= 2 && (
          <>
            <Polyline
              key={`route-halo-${activeRoute.route_id}`}
              positions={activeRoute.route_coordinates}
              pathOptions={{
                color: '#ffffff',
                weight: 9,
                opacity: 0.92,
              }}
            />
            <Polyline
              key={`route-line-${activeRoute.route_id}`}
              positions={activeRoute.route_coordinates}
              pathOptions={{
                color: '#0284c7',
                weight: 5,
                opacity: 0.98,
              }}
            />
          </>
        )}

        {(activeRoute?.start_coordinates || routeStartPreview) && (
          <Marker
            position={activeRoute?.start_coordinates || routeStartPreview}
            icon={createRouteStartIcon()}
          >
            <Popup className="bf-popup">
              <div className="popup-card">
                <h4>Route Starting Point</h4>
                <p className="popup-coords">
                  {(activeRoute?.start_coordinates?.[0] ?? routeStartPreview[0]).toFixed(4)},{' '}
                  {(activeRoute?.start_coordinates?.[1] ?? routeStartPreview[1]).toFixed(4)}
                </p>
              </div>
            </Popup>
          </Marker>
        )}

        {pickedLocation && (
          <Marker
            position={[pickedLocation.latitude, pickedLocation.longitude]}
            icon={createLocationPickerIcon()}
          />
        )}

        {visibleShelters.map((shelter) => {
          const visualKey = getShelterVisualKey(shelter)
          const style = SHELTER_STYLES[visualKey] || SHELTER_STYLES.open
          const isSelected =
            selectedItem?.kind === 'shelter' && selectedItem?.id === shelter.id
          return (
            <Marker
              key={`shelter-${shelter.id}`}
              position={[shelter.latitude, shelter.longitude]}
              icon={createShelterDivIcon(shelter, isSelected)}
              eventHandlers={{
                click: () => {
                  if (!isAnyPickerActive) {
                    onSelectItem({ kind: 'shelter', ...shelter })
                  }
                },
              }}
            >
              <Popup className="bf-popup">
                <div className="popup-card">
                  <div className="popup-header">
                    <span
                      className="popup-type-tag"
                      style={{ color: style.color, backgroundColor: style.ring }}
                    >
                      {shelter.operational_status.toUpperCase()}
                    </span>
                    {shelter.is_demo && <span className="popup-demo-tag">Synthetic Demo</span>}
                  </div>
                  <h4>{shelter.name}</h4>
                  <p className="popup-sub">{shelter.sector || 'Unspecified Sector'}</p>
                  <div className="popup-metric-row">
                    <span>Available Beds</span>
                    <strong>
                      {shelter.available_beds} / {shelter.total_beds} (Occ: {shelter.occupied_beds})
                    </strong>
                  </div>
                  <div className="popup-resources-row">
                    <span>Food: {shelter.resources?.food_units ?? 0}</span>
                    <span>Water: {shelter.resources?.water_liters ?? 0}L</span>
                    <span>Med: {shelter.resources?.medical_kits ?? 0}</span>
                  </div>
                  {shelter.facilities?.length > 0 && (
                    <ul className="popup-tags">
                      {shelter.facilities.map((facility) => (
                        <li key={facility}>{facility}</li>
                      ))}
                    </ul>
                  )}
                  <p className="popup-coords">
                    {shelter.latitude.toFixed(4)}, {shelter.longitude.toFixed(4)}
                  </p>
                </div>
              </Popup>
            </Marker>
          )
        })}

        {visibleHazards.map((hazard) => {
          const severity =
            HAZARD_SEVERITY_STYLES[hazard.severity] || HAZARD_SEVERITY_STYLES.medium
          const typeMeta = HAZARD_TYPE_META[hazard.hazard_type] || { label: hazard.hazard_type }
          const statusMeta = HAZARD_STATUS_META[hazard.status] || HAZARD_STATUS_META.pending
          const isSelected =
            selectedItem?.kind === 'hazard' && selectedItem?.id === hazard.id

          return (
            <Marker
              key={`hazard-${hazard.id}`}
              position={[hazard.latitude, hazard.longitude]}
              icon={createHazardDivIcon(hazard, isSelected)}
              eventHandlers={{
                click: () => {
                  if (!isAnyPickerActive) {
                    onSelectItem({ kind: 'hazard', ...hazard })
                  }
                },
              }}
            >
              <Popup className="bf-popup">
                <div className="popup-card">
                  <div className="popup-header">
                    <span
                      className="popup-type-tag"
                      style={{ color: severity.color, backgroundColor: severity.ring }}
                    >
                      {typeMeta.label} · {hazard.severity.toUpperCase()}
                    </span>
                    {hazard.is_demo && <span className="popup-demo-tag">Synthetic Demo</span>}
                  </div>
                  <h4>{hazard.title}</h4>
                  <div className="popup-badges">
                    <span
                      className="popup-status-pill"
                      style={{ color: statusMeta.color, backgroundColor: statusMeta.ring }}
                    >
                      {statusMeta.label}
                    </span>
                    <span
                      className={
                        hazard.affects_routing ? 'status-active' : 'status-cleared'
                      }
                    >
                      {hazard.affects_routing
                        ? 'Affects Routing'
                        : 'Excluded from Routing'}
                    </span>
                  </div>
                  <p className="popup-desc">{hazard.description}</p>
                  <p className="popup-sub">
                    Reporter: {hazard.reporter_name}
                    {hazard.road_segment_id ? ` · Road: ${hazard.road_segment_id}` : ''}
                    {hazard.verified_by ? ` · Reviewed by ${hazard.verified_by}` : ''}
                  </p>
                  <p className="popup-coords">
                    {hazard.latitude.toFixed(4)}, {hazard.longitude.toFixed(4)}
                  </p>
                </div>
              </Popup>
            </Marker>
          )
        })}
      </MapContainer>
    </section>
  )
}

export default DisasterMap
