import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";

export default function PaymentsPage() {
  const [payments, setPayments] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    canteenApi
      .listPayments()
      .then((res) => setPayments(res.results || res))
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div>
      <div className="page-header">
        <h2>Payment Records</h2>
      </div>
      {error && <div className="alert alert-danger">{error}</div>}
      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Payment Reference</th>
                <th>Gateway Txn ID</th>
                <th>Mode</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Verified At</th>
              </tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.payment_reference}</strong>
                  </td>
                  <td>{p.gateway_transaction_id || "—"}</td>
                  <td>
                    <span className="badge badge-info">
                      {p.is_simulated ? "SIMULATED" : p.gateway_mode}
                    </span>
                  </td>
                  <td>₹{p.amount}</td>
                  <td>
                    <StatusBadge status={p.status} />
                  </td>
                  <td>{p.verified_at ? new Date(p.verified_at).toLocaleString() : "—"}</td>
                </tr>
              ))}
              {payments.length === 0 && (
                <tr>
                  <td colSpan={6}>No payment records found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
