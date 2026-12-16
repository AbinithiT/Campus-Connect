import React, { useEffect, useState } from "react";
import { canteenApi } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

export default function MenuManagementPage() {
  const { user } = useAuth();
  const activeRoles = user?.active_roles || [user?.role];
  const isMini =
    activeRoles.includes("MINI_CANTEEN_OPERATOR") && !activeRoles.includes("CANTEEN_OPERATOR");
  const assignedLocCode =
    user?.assigned_locations?.[0]?.code || user?.assigned_canteen_location?.code;

  const [items, setItems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [locations, setLocations] = useState([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Form state for Main Canteen Operator
  const [categoryId, setCategoryId] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [price, setPrice] = useState("");
  const [imageFile, setImageFile] = useState(null);
  const [selectedLocs, setSelectedLocs] = useState(["MAIN", "MCA", "SNH"]);

  const loadAll = async () => {
    setError("");
    try {
      const [menuRes, catRes, locRes] = await Promise.all([
        canteenApi.listMenu(),
        canteenApi.listCategories(),
        canteenApi.listLocations(),
      ]);
      setItems(menuRes.results || menuRes);
      setCategories(catRes);
      setLocations(locRes);
      if (!categoryId && catRes.length > 0) {
        setCategoryId(String(catRes[0].id));
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCreateItem = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!name.trim() || !categoryId || Number(price) <= 0) {
      setError("Valid category, item name, and positive price are required.");
      return;
    }

    const formData = new FormData();
    formData.append("category", categoryId);
    formData.append("name", name.trim());
    formData.append("description", description.trim());
    formData.append("price", Number(price).toFixed(2));
    if (imageFile) {
      formData.append("image", imageFile);
    }
    selectedLocs.forEach((code) => formData.append("available_location_codes", code));

    try {
      await canteenApi.createMenuItem(formData);
      setName("");
      setDescription("");
      setPrice("");
      setImageFile(null);
      setSuccess("Food item added to menu.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleMasterFlag = async (item, field) => {
    setError("");
    try {
      await canteenApi.updateMenuItem(item.id, { [field]: !item[field] });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleLocationAvail = async (item, locCode, currentVal) => {
    setError("");
    try {
      await canteenApi.updateLocationAvailability(item.id, {
        location_code: locCode,
        is_available: !currentVal,
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleLocCheckbox = (code) => {
    setSelectedLocs((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );
  };

  return (
    <div>
      <div className="page-header">
        <h2>
          {isMini
            ? `${user?.assigned_canteen_location?.name} — Menu Availability`
            : "Food Menu Management"}
        </h2>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {!isMini && (
        <div className="card">
          <h3 className="card-title">Add Food Item</h3>
          <form onSubmit={handleCreateItem}>
            <div className="grid-2">
              <div>
                <div className="form-group">
                  <label htmlFor="item-cat">Category</label>
                  <select
                    id="item-cat"
                    className="form-control"
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                    required
                  >
                    <option value="">Select Category</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label htmlFor="item-name">Food Item Name</label>
                  <input
                    id="item-name"
                    className="form-control"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="item-price">Price (INR)</label>
                  <input
                    id="item-price"
                    type="number"
                    step="0.01"
                    min="0.01"
                    className="form-control"
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div>
                <div className="form-group">
                  <label htmlFor="item-desc">Description</label>
                  <textarea
                    id="item-desc"
                    className="form-control"
                    rows={3}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="item-img">Food Image (JPG/PNG/WEBP)</label>
                  <input
                    id="item-img"
                    type="file"
                    accept=".jpg,.jpeg,.png,.webp"
                    className="form-control"
                    onChange={(e) => setImageFile(e.target.files?.[0] || null)}
                  />
                </div>
                <div className="form-group">
                  <label>Initial Location Availability</label>
                  <div style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
                    {locations.map((loc) => (
                      <label
                        key={loc.id}
                        style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 500 }}
                      >
                        <input
                          type="checkbox"
                          checked={selectedLocs.includes(loc.code)}
                          onChange={() => handleLocCheckbox(loc.code)}
                        />
                        {loc.name}
                      </label>
                    ))}
                  </div>
                </div>
              </div>
            </div>
            <button type="submit" className="btn btn-primary">
              Add Menu Item
            </button>
          </form>
        </div>
      )}

      <div className="card">
        <h3 className="card-title">Menu Records &amp; Location Controls</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Item</th>
                <th>Category</th>
                <th>Price</th>
                {!isMini && <th>Master Controls</th>}
                <th>Location Availability</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      {item.image && (
                        <img
                          src={item.image}
                          alt={item.name}
                          style={{ width: 44, height: 44, objectFit: "cover", borderRadius: 6 }}
                        />
                      )}
                      <div>
                        <strong>{item.name}</strong>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {item.description}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td>{item.category_name}</td>
                  <td>₹{item.price}</td>
                  {!isMini && (
                    <td>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <button
                          type="button"
                          className={`btn btn-sm ${item.is_enabled ? "btn-success" : "btn-secondary"}`}
                          onClick={() => toggleMasterFlag(item, "is_enabled")}
                        >
                          {item.is_enabled ? "Enabled" : "Disabled"}
                        </button>
                        <button
                          type="button"
                          className={`btn btn-sm ${item.is_available ? "btn-primary" : "btn-secondary"}`}
                          onClick={() => toggleMasterFlag(item, "is_available")}
                        >
                          {item.is_available ? "In Stock" : "Manual Off"}
                        </button>
                      </div>
                    </td>
                  )}
                  <td>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {(item.location_availabilities || [])
                        .filter((av) => !isMini || av.location_code === assignedLocCode)
                        .map((av) => (
                          <button
                            key={av.id}
                            type="button"
                            className={`btn btn-sm ${av.is_available ? "btn-success" : "btn-secondary"}`}
                            onClick={() =>
                              toggleLocationAvail(item, av.location_code, av.is_available)
                            }
                          >
                            {av.location_code}: {av.is_available ? "On" : "Off"}
                          </button>
                        ))}
                    </div>
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={5}>No menu items found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
