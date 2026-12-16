import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";

export default function StudentOrdersPage() {
  const [orders, setOrders] = useState([]);
  const [activePayment, setActivePayment] = useState(null);
  const [confirmedBanner, setConfirmedBanner] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const loadOrders = async () => {
    setError("");
    try {
      const res = await canteenApi.listOrders();
      setOrders(res.results || res);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadOrders();
  }, []);

  const handleInitiatePayment = async (order) => {
    setError("");
    setMessage("");
    setConfirmedBanner(null);
    setBusy(true);
    try {
      const idempotencyKey = `pay-${order.id}-${Date.now()}`;
      const res = await canteenApi.initiatePayment(order.id, idempotencyKey);
      setActivePayment({ order, payment: res.payment });
    } catch (err) {
      setError(err.message);
      await loadOrders();
    } finally {
      setBusy(false);
    }
  };

  const handleSimulateOutcome = async (outcome) => {
    if (!activePayment) return;
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await canteenApi.verifyPayment(
        activePayment.payment.payment_reference,
        outcome,
        outcome === "FAILED" ? "Simulated gateway test failure" : ""
      );
      setActivePayment(null);
      if (outcome === "SUCCESS") {
        setConfirmedBanner({
          orderNumber: res.order.order_number,
          locationName: res.order.location_name,
          totalAmount: res.order.total_amount,
          paymentReference: res.payment.payment_reference,
          pin: res.order.collection?.pin || "",
        });
        setMessage(
          `Order Confirmed! ${res.order.order_number} has been sent to ${res.order.location_name} kitchen.`
        );
      } else {
        setError("Simulated payment marked FAILED. You may retry within the 5-minute grace period.");
      }
      await loadOrders();
    } catch (err) {
      setError(err.message);
      setActivePayment(null);
      await loadOrders();
    } finally {
      setBusy(false);
    }
  };

  const handleFulfilmentDecision = async (reqId, decision) => {
    setError("");
    setMessage("");
    try {
      await canteenApi.respondPartialFulfilment(reqId, decision);
      setMessage(
        decision === "APPROVE"
          ? "Partial fulfilment approved; partial refund issued."
          : "Partial fulfilment rejected; order cancelled with full refund."
      );
      await loadOrders();
    } catch (err) {
      setError(err.message);
      await loadOrders();
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>My Orders, Payments &amp; Collection PIN</h2>
        <button type="button" className="btn btn-secondary btn-sm" onClick={loadOrders}>
          Refresh
        </button>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      {confirmedBanner && (
        <div
          className="card"
          style={{ borderColor: "var(--success)", background: "#f0fdf4" }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
            <div>
              <span className="badge badge-success" style={{ marginBottom: 6 }}>
                Payment Verified • Order Confirmed
              </span>
              <h3 className="card-title" style={{ marginBottom: 6 }}>
                Order {confirmedBanner.orderNumber} Confirmed!
              </h3>
              <div style={{ fontSize: 13.5, color: "var(--text-primary)" }}>
                Collection Location: <strong>{confirmedBanner.locationName}</strong> • Paid{" "}
                <strong>₹{confirmedBanner.totalAmount}</strong> (Ref:{" "}
                <code>{confirmedBanner.paymentReference}</code>)
              </div>
              <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 4 }}>
                The canteen operator has been notified of your confirmed order.
              </div>
            </div>
            {confirmedBanner.pin && (
              <div style={{ textAlign: "right" }}>
                <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                  Your Single-Use Collection PIN
                </div>
                <span className="pin-box">{confirmedBanner.pin}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {activePayment && (
        <div className="card" style={{ borderColor: "var(--primary)" }}>
          <h3 className="card-title">
            Simulated Payment Checkout — {activePayment.order.order_number}
          </h3>
          <div className="alert alert-info">
            <strong>Academic Demonstration (Simulated Mode):</strong> Reference{" "}
            <code>{activePayment.payment.payment_reference}</code> • Amount{" "}
            <strong>₹{activePayment.payment.amount}</strong> • Expires{" "}
            {new Date(activePayment.payment.expires_at).toLocaleTimeString()}
          </div>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-success"
              disabled={busy}
              onClick={() => handleSimulateOutcome("SUCCESS")}
            >
              Verify Payment (Simulate Success)
            </button>
            <button
              type="button"
              className="btn btn-danger"
              disabled={busy}
              onClick={() => handleSimulateOutcome("FAILED")}
            >
              Simulate Failure
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={busy}
              onClick={() => setActivePayment(null)}
            >
              Close
            </button>
          </div>
        </div>
      )}

      {orders.map((order) => {
        const pendingFulfilment = (order.fulfilment_requests || []).find(
          (fr) => fr.status === "PENDING_STUDENT_APPROVAL"
        );
        return (
          <div key={order.id} className="card">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: 10,
                marginBottom: 12,
              }}
            >
              <div>
                <strong style={{ fontSize: 16 }}>{order.order_number}</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Collection Point: <strong>{order.location_name}</strong> • Placed{" "}
                  {new Date(order.placed_at).toLocaleString()}
                </div>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <StatusBadge status={order.status} />
                <strong>₹{order.total_amount}</strong>
              </div>
            </div>

            <div style={{ marginBottom: 12 }}>
              {order.items.map((it) => (
                <div key={it.id} style={{ fontSize: 13.5 }}>
                  {it.item_name_snapshot} × {it.quantity} (₹{it.unit_price_snapshot} each) = ₹
                  {it.line_total}
                </div>
              ))}
            </div>

            {order.status === "PENDING_PAYMENT" && (
              <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={busy}
                  onClick={() => handleInitiatePayment(order)}
                >
                  Pay Now (5-Min Grace Deadline:{" "}
                  {new Date(order.payment_deadline).toLocaleTimeString()})
                </button>
              </div>
            )}

            {order.collection && (
              <div style={{ marginTop: 10 }}>
                {order.collection.is_collected ? (
                  <span className="badge badge-success">
                    Collected at {new Date(order.collection.collected_at).toLocaleString()}
                  </span>
                ) : order.collection.pin ? (
                  <div>
                    <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 4 }}>
                      Single-Use Collection PIN (show to operator at pickup):
                    </div>
                    <span className="pin-box">{order.collection.pin}</span>
                  </div>
                ) : null}
              </div>
            )}

            {pendingFulfilment && (
              <div className="alert alert-warning" style={{ marginTop: 12, marginBottom: 0 }}>
                <strong>Partial Fulfilment Approval Required</strong> (expires{" "}
                {new Date(pendingFulfilment.expires_at).toLocaleTimeString()}):{" "}
                {pendingFulfilment.reason || "Item quantities adjusted"}. Revised total:{" "}
                <strong>₹{pendingFulfilment.revised_amount}</strong> (Refund:{" "}
                <strong>₹{pendingFulfilment.refund_amount}</strong>).
                <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                  <button
                    type="button"
                    className="btn btn-success btn-sm"
                    onClick={() => handleFulfilmentDecision(pendingFulfilment.id, "APPROVE")}
                  >
                    Approve Partial Fulfilment
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleFulfilmentDecision(pendingFulfilment.id, "REJECT")}
                  >
                    Reject (Cancel &amp; Full Refund)
                  </button>
                </div>
              </div>
            )}

            {Number(order.refunded_amount) > 0 && (
              <div style={{ marginTop: 8, fontSize: 13, color: "var(--info)" }}>
                Total Refunded: ₹{order.refunded_amount}
              </div>
            )}
          </div>
        );
      })}

      {orders.length === 0 && <div className="card">You have not placed any canteen orders yet.</div>}
    </div>
  );
}
