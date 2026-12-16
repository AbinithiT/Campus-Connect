import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";

export default function CategoriesPage() {
  const [categories, setCategories] = useState([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [displayOrder, setDisplayOrder] = useState(0);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadCategories = async () => {
    try {
      const data = await canteenApi.listCategories();
      setCategories(data);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadCategories();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!name.trim()) {
      setError("Category name is required.");
      return;
    }
    try {
      await canteenApi.createCategory({
        name: name.trim(),
        description: description.trim(),
        display_order: Number(displayOrder) || 0,
      });
      setName("");
      setDescription("");
      setDisplayOrder(0);
      setSuccess("Food category created.");
      await loadCategories();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleActive = async (cat) => {
    setError("");
    try {
      await canteenApi.updateCategory(cat.id, { is_active: !cat.is_active });
      await loadCategories();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>Food Categories</h2>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Create New Category</h3>
          <form onSubmit={handleCreate}>
            <div className="form-group">
              <label htmlFor="cat-name">Category Name</label>
              <input
                id="cat-name"
                className="form-control"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Breakfast & Tiffin"
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="cat-desc">Description</label>
              <textarea
                id="cat-desc"
                className="form-control"
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label htmlFor="cat-order">Display Order</label>
              <input
                id="cat-order"
                type="number"
                min={0}
                className="form-control"
                value={displayOrder}
                onChange={(e) => setDisplayOrder(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary">
              Add Category
            </button>
          </form>
        </div>

        <div className="card">
          <h3 className="card-title">Existing Categories</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Order</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {categories.map((cat) => (
                  <tr key={cat.id}>
                    <td>
                      <strong>{cat.name}</strong>
                      {cat.description && (
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {cat.description}
                        </div>
                      )}
                    </td>
                    <td>{cat.display_order}</td>
                    <td>
                      <StatusBadge status={cat.is_active ? "APPROVED" : "CANCELLED"} />
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => toggleActive(cat)}
                      >
                        {cat.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
                {categories.length === 0 && (
                  <tr>
                    <td colSpan={4}>No categories configured yet.</td>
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
