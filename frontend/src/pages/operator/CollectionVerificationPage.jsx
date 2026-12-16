import React, { useState } from "react";
import { canteenApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";

export default function CollectionVerificationPage() {
  const [orderNumber, setOrderNumber] = useState("");
  const [pin, setPin] = useState("");
  const [verifiedOrder, setVerifiedOrder] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleVerify = async (e) => {
    e.preventDefault();
    setError("");
    setVerifiedOrder(null);
    if (!orderNumber.trim() || !pin.trim()) {
      setError("Enter both Order Number and the 6-digit Collection PIN.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await canteenApi.verifyCollectionPin({
        order_number: orderNumber.trim(),
        pin: pin.trim(),
      });
      setVerifiedOrder(res.order);
      setPin("");
    } catch (err) {
      setError(err.message || "Collection PIN verification failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>Collection PIN Verification</h2>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Verify Student Pickup PIN</h3>
          {error && <div className="alert alert-danger">{error}</div>}
          {verifiedOrder && (
            <div className="alert alert-success">
              Order <strong>{verifiedOrder.order_number}</strong> collected and marked COMPLETED.
            </div>
          )}

          <form onSubmit={handleVerify}>
            <div className="form-group">
              <label htmlFor="col-order-num">Order Number</label>
              <input
                id="col-order-num"
                className="form-control"
                placeholder="e.g. CC-ORD-20261214-XXXXXX"
                value={orderNumber}
                onChange={(e) => setOrderNumber(e.target.value)}
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="col-pin">Single-Use Collection PIN</label>
              <input
                id="col-pin"
                className="form-control"
                placeholder="6-digit PIN"
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                maxLength={12}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Verifying..." : "Verify PIN & Confirm Collection"}
            </button>
          </form>
        </div>

        <div className="card">
          <h3 className="card-title">Verification Audit Output</h3>
          {verifiedOrder ? (
            <table>
              <tbody>
                <tr>
                  <td>Order Number</td>
                  <td>
                    <strong>{verifiedOrder.order_number}</strong>
                  </td>
                </tr>
                <tr>
                  <td>Customer</td>
                  <td>{verifiedOrder.customer_name || verifiedOrder.customer_username}</td>
                </tr>
                <tr>
                  <td>Location</td>
                  <td>{verifiedOrder.location_name}</td>
                </tr>
                <tr>
                  <td>Order Status</td>
                  <td>
                    <StatusBadge status={verifiedOrder.status} />
                  </td>
                </tr>
                <tr>
                  <td>Collected At</td>
                  <td>
                    {verifiedOrder.collection?.collected_at
                      ? new Date(verifiedOrder.collection.collected_at).toLocaleString()
                      : "—"}
                  </td>
                </tr>
                <tr>
                  <td>Verified By</td>
                  <td>{verifiedOrder.collection?.verified_by_username || "—"}</td>
                </tr>
              </tbody>
            </table>
          ) : (
            <p style={{ color: "var(--text-secondary)", fontSize: 13.5 }}>
              Once verified, the PIN is permanently invalidated and cannot be reused for duplicate
              collection.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
