import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";

export default function RefundsPage() {
  const [refunds, setRefunds] = useState([]);
  const [orders, setOrders] = useState([]);
  const [orderId, setOrderId] = useState("");
  const [amount, setAmount] = useState("");
  const [refundType, setRefundType] = useState("FULL");
  const [reason, setReason] = useState("OPERATOR_CANCELLED_UNFULFILLABLE");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = async () => {
    setError("");
    try {
      const [refRes, ordRes] = await Promise.all([
        canteenApi.listRefunds(),
        canteenApi.listOrders(),
      ]);
      setRefunds(refRes.results || refRes);
      setOrders(
        (ordRes.results || ordRes).filter((o) =>
          ["CONFIRMED", "PREPARING", "AWAITING_PARTIAL_APPROVAL"].includes(o.status)
        )
      );
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!orderId || Number(amount) <= 0) {
      setError("Select an eligible order and enter a positive refund amount.");
      return;
    }
    try {
      await canteenApi.createRefund({
        order_id: Number(orderId),
        amount: Number(amount).toFixed(2),
        refund_type: refundType,
        reason,
        notes,
      });
      setAmount("");
      setNotes("");
      setSuccess("Refund processed successfully.");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>Refund Management</h2>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Process Authorized Refund</h3>
          <div className="alert alert-info" style={{ fontSize: 12.5 }}>
            Policy: Uncollected orders ready for collection are not refundable. Refunds cannot
            exceed the verified payment amount.
          </div>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="ref-order">Eligible Order</label>
              <select
                id="ref-order"
                className="form-control"
                value={orderId}
                onChange={(e) => setOrderId(e.target.value)}
                required
              >
                <option value="">Select Order</option>
                {orders.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.order_number} — ₹{o.total_amount} ({o.status})
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="ref-type">Refund Type</label>
              <select
                id="ref-type"
                className="form-control"
                value={refundType}
                onChange={(e) => setRefundType(e.target.value)}
              >
                <option value="FULL">Full Refund</option>
                <option value="PARTIAL">Partial Refund</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="ref-amount">Amount (INR)</label>
              <input
                id="ref-amount"
                type="number"
                step="0.01"
                min="0.01"
                className="form-control"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="ref-reason">Reason</label>
              <select
                id="ref-reason"
                className="form-control"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              >
                <option value="OPERATOR_CANCELLED_UNFULFILLABLE">
                  Operator Cancelled (Unfulfillable)
                </option>
                <option value="PARTIAL_FULFILMENT_ADJUSTMENT">
                  Partial Fulfilment Adjustment
                </option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="ref-notes">Audit Notes</label>
              <input
                id="ref-notes"
                className="form-control"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary">
              Process Refund
            </button>
          </form>
        </div>

        <div className="card">
          <h3 className="card-title">Refund Audit Ledger</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Order #</th>
                  <th>Type</th>
                  <th>Amount</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {refunds.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.refund_reference}</strong>
                      <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                        {r.reason.replaceAll("_", " ")}
                      </div>
                    </td>
                    <td>{r.order_number}</td>
                    <td>{r.refund_type}</td>
                    <td>₹{r.amount}</td>
                    <td>
                      <StatusBadge status={r.status} />
                    </td>
                  </tr>
                ))}
                {refunds.length === 0 && (
                  <tr>
                    <td colSpan={5}>No refunds recorded.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
