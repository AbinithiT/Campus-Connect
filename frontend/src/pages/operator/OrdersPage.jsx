import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import StatusBadge from "../../components/StatusBadge";

export default function OrdersPage() {
  const { user } = useAuth();
  const activeRoles = user?.active_roles || [user?.role];
  const isMini =
    activeRoles.includes("MINI_CANTEEN_OPERATOR") && !activeRoles.includes("CANTEEN_OPERATOR");

  const [orders, setOrders] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Partial fulfilment modal/inline editor
  const [partialOrder, setPartialOrder] = useState(null);
  const [adjustments, setAdjustments] = useState({});
  const [partialReason, setPartialReason] = useState("");

  const loadOrders = async (statusVal = statusFilter) => {
    setError("");
    try {
      const data = await canteenApi.listOrders(statusVal ? { status: statusVal } : {});
      setOrders(data.results || data);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadOrders();
  }, []);

  const handleStatusChange = async (orderId, nextStatus) => {
    setError("");
    setSuccess("");
    try {
      await canteenApi.updateOrderStatus(orderId, nextStatus);
      setSuccess(`Order updated to ${nextStatus.replaceAll("_", " ")}.`);
      await loadOrders();
    } catch (err) {
      setError(err.message);
    }
  };

  const openPartialModal = (order) => {
    const initial = {};
    order.items.forEach((item) => {
      initial[item.id] = item.quantity;
    });
    setPartialOrder(order);
    setAdjustments(initial);
    setPartialReason("");
  };

  const submitPartialRequest = async (e) => {
    e.preventDefault();
    if (!partialOrder) return;
    setError("");
    setSuccess("");
    try {
      await canteenApi.requestPartialFulfilment({
        order_id: partialOrder.id,
        reason: partialReason,
        items: partialOrder.items.map((item) => ({
          order_item_id: item.id,
          fulfilled_quantity: Number(adjustments[item.id] ?? item.quantity),
        })),
      });
      setPartialOrder(null);
      setSuccess("Partial fulfilment approval request sent (5-minute student window).");
      await loadOrders();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>{isMini ? "Mini-Canteen Orders" : "Canteen Order Management"}</h2>
        <select
          className="form-control"
          style={{ width: 220 }}
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            loadOrders(e.target.value);
          }}
        >
          <option value="">All Statuses</option>
          <option value="CONFIRMED">Confirmed</option>
          <option value="PREPARING">Preparing</option>
          <option value="AWAITING_PARTIAL_APPROVAL">Awaiting Partial Approval</option>
          <option value="DISPATCHED">Dispatched</option>
          <option value="ARRIVED_AT_MINI_CANTEEN">Arrived at Mini-Canteen</option>
          <option value="READY_FOR_COLLECTION">Ready for Collection</option>
          <option value="COMPLETED">Completed</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {partialOrder && (
        <div className="card" style={{ borderColor: "var(--warning)" }}>
          <h3 className="card-title">
            Request Partial Fulfilment — {partialOrder.order_number}
          </h3>
          <form onSubmit={submitPartialRequest}>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Item</th>
                    <th>Ordered Qty</th>
                    <th>Available Qty</th>
                  </tr>
                </thead>
                <tbody>
                  {partialOrder.items.map((item) => (
                    <tr key={item.id}>
                      <td>{item.item_name_snapshot} (₹{item.unit_price_snapshot})</td>
                      <td>{item.quantity}</td>
                      <td>
                        <input
                          type="number"
                          min={0}
                          max={item.quantity}
                          className="form-control"
                          style={{ width: 90 }}
                          value={adjustments[item.id] ?? item.quantity}
                          onChange={(e) =>
                            setAdjustments({ ...adjustments, [item.id]: e.target.value })
                          }
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="form-group" style={{ marginTop: 12 }}>
              <label htmlFor="pf-reason">Reason for Partial Fulfilment</label>
              <input
                id="pf-reason"
                className="form-control"
                value={partialReason}
                onChange={(e) => setPartialReason(e.target.value)}
                placeholder="e.g. Limited quantity remaining"
              />
            </div>
            <div style={{ display: "flex", gap: 10 }}>
              <button type="submit" className="btn btn-primary">
                Send 5-Min Approval Request
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setPartialOrder(null)}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Order #</th>
                <th>Customer</th>
                <th>Location</th>
                <th>Items</th>
                <th>Total / Refunded</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((order) => (
                <tr key={order.id}>
                  <td>
                    <strong>{order.order_number}</strong>
                    <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                      {new Date(order.placed_at).toLocaleString()}
                    </div>
                  </td>
                  <td>{order.customer_name || order.customer_username}</td>
                  <td>{order.location_name}</td>
                  <td>
                    {order.items.map((it) => (
                      <div key={it.id}>
                        {it.item_name_snapshot} × {it.quantity}
                      </div>
                    ))}
                  </td>
                  <td>
                    <strong>₹{order.total_amount}</strong>
                    {Number(order.refunded_amount) > 0 && (
                      <div style={{ fontSize: 12, color: "var(--danger)" }}>
                        Refunded: ₹{order.refunded_amount}
                      </div>
                    )}
                  </td>
                  <td>
                    <StatusBadge status={order.status} />
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {!isMini && order.status === "CONFIRMED" && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleStatusChange(order.id, "PREPARING")}
                        >
                          Start Preparing
                        </button>
                      )}
                      {!isMini &&
                        order.location_code === "MAIN" &&
                        ["CONFIRMED", "PREPARING"].includes(order.status) && (
                          <button
                            type="button"
                            className="btn btn-success btn-sm"
                            onClick={() => handleStatusChange(order.id, "READY_FOR_COLLECTION")}
                          >
                            Mark Ready
                          </button>
                        )}
                      {isMini && order.status === "ARRIVED_AT_MINI_CANTEEN" && (
                        <button
                          type="button"
                          className="btn btn-success btn-sm"
                          onClick={() => handleStatusChange(order.id, "READY_FOR_COLLECTION")}
                        >
                          Mark Ready
                        </button>
                      )}
                      {!isMini && ["CONFIRMED", "PREPARING"].includes(order.status) && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => openPartialModal(order)}
                        >
                          Partial Fulfilment
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {orders.length === 0 && (
                <tr>
                  <td colSpan={7}>No orders match the current filter.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
