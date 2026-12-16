import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

export default function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [locations, setLocations] = useState([]);
  const [selectedLoc, setSelectedLoc] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const activeRoles = user?.active_roles || [user?.role];
  const isMini =
    activeRoles.includes("MINI_CANTEEN_OPERATOR") && !activeRoles.includes("CANTEEN_OPERATOR");

  const loadData = async (locCode = selectedLoc) => {
    setLoading(true);
    setError("");
    try {
      const [sumData, locData] = await Promise.all([
        canteenApi.getDashboardSummary(isMini ? "" : locCode),
        canteenApi.listLocations(),
      ]);
      setSummary(sumData);
      setLocations(locData);
    } catch (err) {
      setError(err.message || "Failed to load dashboard metrics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData("");
  }, []);

  const handleFilterChange = (e) => {
    const val = e.target.value;
    setSelectedLoc(val);
    loadData(val);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>
            {isMini
              ? `${user?.assigned_canteen_location?.name || "Mini-Canteen"} Dashboard`
              : "Main Canteen Operations Dashboard"}
          </h2>
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            Live order pipeline, payment totals, and menu availability
          </div>
        </div>
        {!isMini && (
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <label htmlFor="dash-loc-filter" style={{ fontSize: 13, fontWeight: 600 }}>
              Location Scope:
            </label>
            <select
              id="dash-loc-filter"
              className="form-control"
              style={{ width: 200 }}
              value={selectedLoc}
              onChange={handleFilterChange}
            >
              <option value="">All Locations</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.code}>
                  {loc.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {loading && <div className="card">Loading operational metrics...</div>}

      {summary && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Total Orders</div>
              <div className="kpi-value">{summary.orders.total_orders}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Pending Payment</div>
              <div className="kpi-value">{summary.orders.pending_orders}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Confirmed</div>
              <div className="kpi-value">{summary.orders.confirmed_orders}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Preparing</div>
              <div className="kpi-value">{summary.orders.preparing_orders}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Ready for Collection</div>
              <div className="kpi-value">{summary.orders.ready_for_collection_orders}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Completed</div>
              <div className="kpi-value">{summary.orders.completed_orders}</div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3 className="card-title">Payment Summary (INR)</h3>
              <table>
                <tbody>
                  <tr>
                    <td>Total Collected (Verified)</td>
                    <td>
                      <strong>₹{summary.payments.total_collected}</strong>
                    </td>
                  </tr>
                  <tr>
                    <td>Total Refunded</td>
                    <td>₹{summary.payments.total_refunded}</td>
                  </tr>
                  <tr>
                    <td>Net Revenue</td>
                    <td>
                      <strong>₹{summary.payments.net_revenue}</strong>
                    </td>
                  </tr>
                  <tr>
                    <td>Successful / Pending / Failed</td>
                    <td>
                      {summary.payments.successful_payments} / {summary.payments.pending_payments} /{" "}
                      {summary.payments.failed_payments}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="card">
              <h3 className="card-title">Menu &amp; Cutoff Overview</h3>
              <table>
                <tbody>
                  <tr>
                    <td>Master Catalog Items</td>
                    <td>{summary.menu_availability.total_master_items}</td>
                  </tr>
                  <tr>
                    <td>Globally Enabled &amp; Available</td>
                    <td>{summary.menu_availability.enabled_master_items}</td>
                  </tr>
                  <tr>
                    <td>Location Slots Available ({summary.scope})</td>
                    <td>
                      {summary.menu_availability.available_slots} /{" "}
                      {summary.menu_availability.configured_slots}
                    </td>
                  </tr>
                  <tr>
                    <td>Mini-Canteen Cutoff / Arrival</td>
                    <td>11:30 AM IST Cutoff • 12:30 PM Arrival (Free)</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
