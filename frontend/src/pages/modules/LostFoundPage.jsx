import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { lostFoundApi } from "../../api/client";
import KecLogo from "../../components/KecLogo";
import StatusBadge from "../../components/StatusBadge";
import ThemeToggle from "../../components/ThemeToggle";
import { useAuth } from "../../context/AuthContext";

export default function LostFoundPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const activeRoles = user?.active_roles || [];
  const isOfficer = activeRoles.includes("LOST_FOUND_OFFICER") || activeRoles.includes("MAIN_ADMIN");

  const [items, setItems] = useState([]);
  const [claims, setClaims] = useState([]);
  const [form, setForm] = useState({
    item_type: "LOST",
    title: "",
    category: "General",
    location_detail: "",
    reported_date: new Date().toISOString().slice(0, 10),
    description: "",
  });
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState("");
  const [previewModalUrl, setPreviewModalUrl] = useState("");
  const [claimProof, setClaimProof] = useState({});
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadData = async () => {
    setError("");
    try {
      const itemsRes = await lostFoundApi.listItems();
      setItems(itemsRes.results || itemsRes);
      if (isOfficer) {
        const claimsRes = await lostFoundApi.listClaims();
        setClaims(claimsRes.results || claimsRes);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleImageChange = (e) => {
    const file = e.target.files?.[0] || null;
    setImageFile(file);
    if (file) {
      setImagePreview(URL.createObjectURL(file));
    } else {
      setImagePreview("");
    }
  };

  const handleReportSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    const payload = new FormData();
    payload.append("item_type", form.item_type);
    payload.append("title", form.title.trim());
    payload.append("category", form.category.trim() || "General");
    payload.append("location_detail", form.location_detail.trim());
    payload.append("reported_date", form.reported_date);
    payload.append("description", form.description.trim());
    if (imageFile) {
      payload.append("image", imageFile);
    }

    try {
      await lostFoundApi.createItem(payload);
      setForm({ ...form, title: "", location_detail: "", description: "" });
      setImageFile(null);
      setImagePreview("");
      setMessage("Lost & Found report submitted with details.");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleClaimSubmit = async (itemId) => {
    setError("");
    setMessage("");
    const proof = (claimProof[itemId] || "").trim();
    if (!proof) {
      setError("Enter ownership proof details before submitting a claim.");
      return;
    }
    try {
      await lostFoundApi.submitClaim(itemId, proof);
      setClaimProof({ ...claimProof, [itemId]: "" });
      setMessage("Claim submitted for officer verification.");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleModerate = async (itemId, nextStatus) => {
    setError("");
    try {
      await lostFoundApi.moderateItem(itemId, nextStatus);
      setMessage(`Item status updated to ${nextStatus}.`);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReviewClaim = async (claimId, decision) => {
    setError("");
    try {
      await lostFoundApi.reviewClaim(claimId, decision, `Reviewed by ${user.email}`);
      setMessage(`Claim ${decision.toLowerCase()}d.`);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="student-header">
        <KecLogo
          subtitle={
            isOfficer
              ? "Lost & Found · Officer Workspace"
              : "Lost & Found · Report or Claim Items"
          }
        />
        <nav className="student-nav">
          <Link to="/workspace">Workspace</Link>
          <ThemeToggle />
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={async () => {
              await logout();
              navigate("/login", { replace: true });
            }}
          >
            Sign Out
          </button>
        </nav>
      </header>

      <main className="portal-content" style={{ flex: 1 }}>
        <div className="page-header" style={{ marginBottom: 16 }}>
          <div>
            <h2>Lost &amp; Found</h2>
            <div style={{ fontSize: "0.92rem", color: "var(--text-secondary)", marginTop: 4 }}>
              Report missing or found belongings, or submit ownership proof to claim an item.
            </div>
          </div>
        </div>

        {!isOfficer && (
          <div className="lf-steps-bar">
            <div className="lf-step-item">
              <span className="lf-step-num">01</span>
              <span>Attach a clear photo when reporting a lost or found item.</span>
            </div>
            <div className="lf-step-item">
              <span className="lf-step-num">02</span>
              <span>Enter identifying proof details and click <strong>Claim</strong>.</span>
            </div>
            <div className="lf-step-item">
              <span className="lf-step-num">03</span>
              <span>An authorised officer verifies proof before handover.</span>
            </div>
          </div>
        )}

        {error && <div className="alert alert-danger">{error}</div>}
        {message && <div className="alert alert-success">{message}</div>}

        {previewModalUrl && (
          <div
            onClick={() => setPreviewModalUrl("")}
            style={{
              position: "fixed",
              inset: 0,
              background: "rgba(15, 23, 42, 0.78)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              zIndex: 1000,
              padding: 20,
            }}
          >
            <img
              src={previewModalUrl}
              alt="Item full view"
              style={{ maxWidth: "90vw", maxHeight: "85vh", borderRadius: 12, background: "#fff" }}
            />
          </div>
        )}

        <div className="lf-layout">
          <div className="card" style={{ marginBottom: 0 }}>
            <h3 className="card-title">Report Lost or Found Item</h3>
            <form onSubmit={handleReportSubmit}>
              <div className="lf-form-row">
                <div className="form-group">
                  <label>Type</label>
                  <select
                    className="form-control"
                    value={form.item_type}
                    onChange={(e) => setForm({ ...form, item_type: e.target.value })}
                  >
                    <option value="LOST">Lost Item</option>
                    <option value="FOUND">Found Item</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Date</label>
                  <input
                    type="date"
                    className="form-control"
                    value={form.reported_date}
                    onChange={(e) => setForm({ ...form, reported_date: e.target.value })}
                    required
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Item Title</label>
                <input
                  className="form-control"
                  placeholder="e.g. Blue Water Bottle / Student ID"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  required
                />
              </div>

              <div className="form-group">
                <label>Campus Location</label>
                <input
                  className="form-control"
                  placeholder="e.g. IT Block Ground Floor"
                  value={form.location_detail}
                  onChange={(e) => setForm({ ...form, location_detail: e.target.value })}
                  required
                />
              </div>

              <div className="form-group">
                <label>Description</label>
                <textarea
                  className="form-control"
                  rows={3}
                  placeholder="Color, brand, stickers, or identifying marks..."
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  required
                />
              </div>

              <div className="form-group">
                <label htmlFor="lf-image">Attach Photo (JPG / PNG / WEBP)</label>
                <input
                  id="lf-image"
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp"
                  className="form-control"
                  onChange={handleImageChange}
                />
                {imagePreview && (
                  <img
                    src={imagePreview}
                    alt="Preview"
                    style={{
                      marginTop: 10,
                      maxHeight: 130,
                      borderRadius: 9,
                      border: "1px solid var(--border-color)",
                    }}
                  />
                )}
              </div>

              <button type="submit" className="btn btn-primary btn-block">
                Submit Report
              </button>
            </form>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 20, minWidth: 0 }}>
            {isOfficer && (
              <div className="card" style={{ marginBottom: 0 }}>
                <h3 className="card-title">Officer Claim Verification Queue</h3>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Item</th>
                        <th>Claimant</th>
                        <th>Proof</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {claims.map((c) => (
                        <tr key={c.id}>
                          <td>{c.item_title}</td>
                          <td>{c.claimant_email}</td>
                          <td>{c.proof_description}</td>
                          <td>
                            {c.status === "PENDING" ? (
                              <div style={{ display: "flex", gap: 6 }}>
                                <button
                                  type="button"
                                  className="btn btn-success btn-sm"
                                  onClick={() => handleReviewClaim(c.id, "APPROVE")}
                                >
                                  Approve
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-danger btn-sm"
                                  onClick={() => handleReviewClaim(c.id, "REJECT")}
                                >
                                  Reject
                                </button>
                              </div>
                            ) : (
                              <StatusBadge status={c.status} />
                            )}
                          </td>
                        </tr>
                      ))}
                      {claims.length === 0 && (
                        <tr>
                          <td colSpan={4}>No claims pending review.</td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="card" style={{ marginBottom: 0 }}>
              <h3 className="card-title">Campus Lost &amp; Found Registry ({items.length})</h3>
              <div className="lf-registry-grid">
                {items.map((item) => (
                  <div key={item.id} className="menu-card">
                    {item.image ? (
                      <img
                        src={item.image}
                        alt={item.title}
                        className="menu-card-img"
                        style={{ cursor: "pointer" }}
                        onClick={() => setPreviewModalUrl(item.image)}
                      />
                    ) : (
                      <div className="menu-card-placeholder">
                        {item.item_type} · No Photo Attached
                      </div>
                    )}
                    <div className="menu-card-body">
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: 8,
                        }}
                      >
                        <span
                          className={`badge ${
                            item.item_type === "FOUND" ? "badge-success" : "badge-warning"
                          }`}
                        >
                          {item.item_type}
                        </span>
                        <StatusBadge status={item.status} />
                      </div>
                      <strong style={{ fontSize: "1.04rem" }}>{item.title}</strong>
                      <div style={{ fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                        {item.description}
                      </div>
                      <div style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                        <strong>Where:</strong> {item.location_detail} · {item.reported_date}
                        <br />
                        <strong>Reported by:</strong> {item.reporter_name || item.reporter_email}
                      </div>

                      {item.reporter !== user?.id &&
                        !["RESOLVED", "CLOSED"].includes(item.status) && (
                          <div style={{ display: "flex", gap: 6, marginTop: "auto", paddingTop: 6 }}>
                            <input
                              className="form-control"
                              style={{ padding: "7px 10px", fontSize: "0.86rem" }}
                              placeholder="Proof / ID details..."
                              value={claimProof[item.id] || ""}
                              onChange={(e) =>
                                setClaimProof({ ...claimProof, [item.id]: e.target.value })
                              }
                            />
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => handleClaimSubmit(item.id)}
                            >
                              Claim
                            </button>
                          </div>
                        )}

                      {isOfficer && !["RESOLVED", "CLOSED"].includes(item.status) && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleModerate(item.id, "RESOLVED")}
                        >
                          Mark Resolved
                        </button>
                      )}
                    </div>
                  </div>
                ))}
                {items.length === 0 && (
                  <p style={{ color: "var(--text-secondary)", margin: 0 }}>
                    No Lost &amp; Found records yet.
                  </p>
                )}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
