import React from "react";

const VARIANT_MAP = {
  CONFIRMED: "badge-info",
  PREPARING: "badge-warning",
  READY_FOR_COLLECTION: "badge-success",
  ARRIVED_AT_MINI_CANTEEN: "badge-info",
  DISPATCHED: "badge-info",
  COMPLETED: "badge-success",
  SUCCESS: "badge-success",
  PROCESSED: "badge-success",
  RECEIVED: "badge-success",
  APPROVED: "badge-success",
  PENDING_PAYMENT: "badge-warning",
  PENDING: "badge-warning",
  AWAITING_PARTIAL_APPROVAL: "badge-warning",
  PENDING_STUDENT_APPROVAL: "badge-warning",
  DRAFT: "badge",
  FAILED: "badge-danger",
  CANCELLED: "badge-danger",
  EXPIRED_UNPAID: "badge-danger",
  EXPIRED: "badge-danger",
  REJECTED: "badge-danger",
  TIMED_OUT_CANCELLED: "badge-danger",
};

export default function StatusBadge({ status }) {
  const cls = VARIANT_MAP[status] || "badge";
  return <span className={`badge ${cls}`}>{String(status || "").replaceAll("_", " ")}</span>;
}
