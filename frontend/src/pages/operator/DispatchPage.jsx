import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import StatusBadge from "../../components/StatusBadge";

export default function DispatchPage() {
  const { user } = useAuth();
  const activeRoles = user?.active_roles || [user?.role];
  const isMini =
    activeRoles.includes("MINI_CANTEEN_OPERATOR") && !activeRoles.includes("CANTEEN_OPERATOR");

  const [batches, setBatches] = useState([]);
  const [eligibleOrders, setEligibleOrders] = useState([]);
  const [targetCode, setTargetCode] = useState("MCA");
  const [selectedOrderIds, setSelectedOrderIds] = useState([]);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = async () => {
    setError("");
    try {
      const batchRes = await canteenApi.listDispatchBatches();
      setBatches(batchRes.results || batchRes);
      if (!isMini) {
        const orderRes = await canteenApi.listOrders();
        const allOrders = orderRes.results || orderRes;
        setEligibleOrders(
          allOrders.filter(
            (o) =>
              o.location_code === targetCode &&
              ["CONFIRMED", "PREPARING"].includes(o.status)
          )
        );
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadData();
  }, [targetCode]);

  const toggleOrder = (orderId) => {
    setSelectedOrderIds((prev) =>
      prev.includes(orderId) ? prev.filter((id) => id !== orderId) : [...prev, orderId]
    );
  };

  const handleCreateBatch = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (selectedOrderIds.length === 0) {
      setError("Select at least one mini-canteen order to create a dispatch batch.");
      return;
    }
    try {
      await canteenApi.createDispatchBatch({
        target_location_code: targetCode,
        order_ids: selectedOrderIds,
        notes,
      });
      setSelectedOrderIds([]);
      setNotes("");
      setSuccess(`Dispatch batch created for ${targetCode} Mini-Canteen (Free Delivery, 12:30 PM arrival).`);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const runAction = async (fn, msg) => {
    setError("");
    setSuccess("");
    try {
      await fn();
      setSuccess(msg);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>{isMini ? "Mini-Canteen Dispatch Receiving" : "Dispatch Batch Management"}</h2>
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            Scheduled Arrival: 12:30 PM IST • Delivery Fee: FREE
          </div>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {!isMini && (
        <div className="card">
          <h3 className="card-title">Create Dispatch Batch (Main Canteen → Mini-Canteen)</h3>
          <form onSubmit={handleCreateBatch}>
            <div className="grid-2">
              <div className="form-group">
                <label htmlFor="dispatch-target">Target Mini-Canteen</label>
                <select
                  id="dispatch-target"
                  className="form-control"
                  value={targetCode}
                  onChange={(e) => {
                    setTargetCode(e.target.value);
                    setSelectedOrderIds([]);
                  }}
                >
                  <option value="MCA">MCA Mini-Canteen</option>
                  <option value="SNH">SNH Mini-Canteen</option>
                </select>
              </div>
              <div className="form-group">
                <label htmlFor="dispatch-notes">Batch Notes</label>
                <input
                  id="dispatch-notes"
                  className="form-control"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional runner / crate notes"
                />
              </div>
            </div>

            <div className="form-group">
              <label>Eligible Orders for {targetCode}</label>
              {eligibleOrders.length === 0 ? (
                <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
                  No confirmed/preparing orders waiting for {targetCode} dispatch.
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  {eligibleOrders.map((o) => (
                    <label key={o.id} style={{ display: "flex", gap: 8, fontWeight: 500 }}>
                      <input
                        type="checkbox"
                        checked={selectedOrderIds.includes(o.id)}
                        onChange={() => toggleOrder(o.id)}
                      />
                      <span>
                        {o.order_number} — {o.customer_username} (₹{o.total_amount}) [{o.status}]
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <button type="submit" className="btn btn-primary">
              Create Dispatch Batch (Free Delivery)
            </button>
          </form>
        </div>
      )}

      <div className="card">
        <h3 className="card-title">Dispatch Batches</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Batch Code</th>
                <th>Destination</th>
                <th>Scheduled Arrival</th>
                <th>Orders</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {batches.map((b) => (
                <tr key={b.id}>
                  <td>
                    <strong>{b.batch_code}</strong>
                    <div style={{ fontSize: 12, color: "var(--success)" }}>Delivery: FREE</div>
                  </td>
                  <td>{b.target_location_name}</td>
                  <td>{new Date(b.scheduled_arrival_at).toLocaleString()}</td>
                  <td>
                    {(b.items || []).map((it) => (
                      <div key={it.id}>
                        {it.order_number} ({it.received_status})
                      </div>
                    ))}
                  </td>
                  <td>
                    <StatusBadge status={b.status} />
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {!isMini && b.status === "DRAFT" && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() =>
                            runAction(
                              () => canteenApi.dispatchBatch(b.id),
                              `Batch ${b.batch_code} dispatched.`
                            )
                          }
                        >
                          Mark Dispatched
                        </button>
                      )}
                      {b.status === "DISPATCHED" && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() =>
                            runAction(
                              () => canteenApi.arriveBatch(b.id),
                              `Batch ${b.batch_code} marked as arrived.`
                            )
                          }
                        >
                          Mark Arrived
                        </button>
                      )}
                      {isMini && ["DISPATCHED", "ARRIVED"].includes(b.status) && (
                        <button
                          type="button"
                          className="btn btn-success btn-sm"
                          onClick={() =>
                            runAction(
                              () => canteenApi.receiveBatch(b.id),
                              `Batch ${b.batch_code} received; orders are now Ready for Collection.`
                            )
                          }
                        >
                          Confirm Received
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {batches.length === 0 && (
                <tr>
                  <td colSpan={6}>No dispatch batches found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
