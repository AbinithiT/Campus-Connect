import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { canteenApi } from "../../api/client";

export default function StudentCartPage() {
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [locations, setLocations] = useState([]);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [placing, setPlacing] = useState(false);

  const loadCart = async () => {
    try {
      const [cartData, locData] = await Promise.all([
        canteenApi.getCart(),
        canteenApi.listLocations(),
      ]);
      setCart(cartData);
      setLocations(locData);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadCart();
  }, []);

  const updateQty = async (itemId, qty) => {
    setError("");
    try {
      const updated = await canteenApi.updateCartItem(itemId, qty);
      setCart(updated);
    } catch (err) {
      setError(err.message);
    }
  };

  const changeLocation = async (code) => {
    setError("");
    setNotice("");
    if (!code) return;
    try {
      const updated = await canteenApi.setCartLocation(code);
      setCart(updated);
      if (updated.removed_unavailable_items?.length > 0) {
        setNotice(
          `Removed items unavailable at ${code}: ${updated.removed_unavailable_items.join(", ")}.`
        );
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const handlePlaceOrder = async () => {
    if (!cart?.location_detail?.code) {
      setError("Please select a collection location before placing your order.");
      return;
    }
    setError("");
    setPlacing(true);
    try {
      const idempotencyKey = `ord-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      await canteenApi.createOrder({
        location_code: cart.location_detail.code,
        use_cart: true,
        notes,
        idempotency_key: idempotencyKey,
      });
      navigate("/canteen/orders", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setPlacing(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>Shopping Cart &amp; Order Review</h2>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {notice && <div className="alert alert-warning">{notice}</div>}

      {cart && (
        <div className="grid-2">
          <div className="card">
            <h3 className="card-title">Selected Items</h3>
            {(cart.items || []).length === 0 ? (
              <p style={{ color: "var(--text-secondary)" }}>Your shopping cart is empty.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th>Unit Price</th>
                      <th>Quantity</th>
                      <th>Total</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {cart.items.map((item) => (
                      <tr key={item.id}>
                        <td>{item.food_item_name}</td>
                        <td>₹{item.unit_price}</td>
                        <td>
                          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => updateQty(item.id, item.quantity - 1)}
                            >
                              -
                            </button>
                            <span>{item.quantity}</span>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => updateQty(item.id, item.quantity + 1)}
                            >
                              +
                            </button>
                          </div>
                        </td>
                        <td>₹{item.line_total}</td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => updateQty(item.id, 0)}
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="card">
            <h3 className="card-title">Collection &amp; Summary</h3>
            <div className="form-group">
              <label htmlFor="cart-loc">Collection Location</label>
              <select
                id="cart-loc"
                className="form-control"
                value={cart.location_detail?.code || ""}
                onChange={(e) => changeLocation(e.target.value)}
              >
                <option value="">Select Location</option>
                {locations.map((loc) => (
                  <option key={loc.id} value={loc.code}>
                    {loc.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="cart-notes">Order Notes (Optional)</label>
              <input
                id="cart-notes"
                className="form-control"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Any preparation note"
              />
            </div>

            <table>
              <tbody>
                <tr>
                  <td>Subtotal</td>
                  <td>₹{cart.subtotal_amount}</td>
                </tr>
                <tr>
                  <td>Delivery Fee</td>
                  <td>
                    <span className="badge badge-success">FREE (₹{cart.delivery_fee})</span>
                  </td>
                </tr>
                <tr>
                  <td>
                    <strong>Payable Total</strong>
                  </td>
                  <td>
                    <strong>₹{cart.total_amount}</strong>
                  </td>
                </tr>
              </tbody>
            </table>

            {cart.location_detail?.is_past_cutoff && (
              <div className="alert alert-danger" style={{ marginTop: 14, fontSize: 12.5 }}>
                Order cutoff (11:30 AM IST) has passed for {cart.location_detail.name}. Switch to
                Main Canteen to place an order.
              </div>
            )}

            <div className="alert alert-warning" style={{ marginTop: 14, fontSize: 12.5 }}>
              Note: Orders cannot be cancelled by customers after placement. You have a 5-minute
              grace period to complete payment.
            </div>

            <button
              type="button"
              className="btn btn-primary btn-block"
              disabled={
                placing ||
                (cart.items || []).length === 0 ||
                Boolean(cart.location_detail?.is_past_cutoff)
              }
              onClick={handlePlaceOrder}
            >
              {cart.location_detail?.is_past_cutoff
                ? "Cutoff Passed for Selected Location"
                : placing
                  ? "Placing Order..."
                  : "Place Order & Proceed to Payment"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
