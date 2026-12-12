# HACKATHON DEMO SCRIPT — "From Flood Report to Safe Shelter in Real Time"

1. **Step 1 — Open Crisis Map (Hubballi Demo)**:
   - Open `http://localhost:5173`. Show Hubballi shelters (Open, Limited, Full, Closed), road network, and verified hazards.
2. **Step 2 — Calculate Initial Safe Route**:
   - In **Route Navigator**, use default Hubballi start `(15.3652, 75.1080)` (or click **Select Start on Map** / **My Location**).
   - Click **Calculate Safe Route** (and optionally **Compare Dijkstra vs A\***). Show the route polyline to `Vidyanagar Community Relief Center (Demo)` via `SEG-02`.
3. **Step 3 — Submit Citizen Hazard Report (Pending)**:
   - Click **+ Report Hazard**, select `Flooded Road`, `Critical`, link `SEG-02 — Western Ridge Road (Demo)`, enter description, and submit.
   - Show the report in **Hazards & Verify** as `PENDING` and confirm the active route on the map is unchanged.
4. **Step 4 — Verify Hazard**:
   - In **Hazards & Verify** (`Authorized Coordinator`), click **Verify** on the new report.
5. **Step 5 — Automatic Rerouting**:
   - Return to **Operations Map**. Show `SEG-02` now dashed red (blocked) and the route automatically recalculated via `SEG-08 → SEG-11 → SEG-01` (with `Auto-Recalculated` badge).
6. **Step 6 — Shelter Capacity Change**:
   - Open **Shelters**, edit `Vidyanagar` to `180/180` (`Full`). Return to **Operations Map** and observe the route automatically select `Unkal Civic Auditorium Shelter (Demo)`.
7. **Step 7 — Offline Mode**:
   - Toggle DevTools **Network → Offline**. Show **OFFLINE** indicator, cached shelters, cached emergency contacts, and submit a citizen hazard report into the IndexedDB queue (`QUEUED`).
8. **Step 8 — Reconnect & Sync**:
   - Restore network. Observe automatic sync (`SYNCHRONIZED`, `Status: PENDING`) without duplicate creation.
