import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { canteenApi } from "../../api/client";

function getMenuPhoto(item) {
  if (item?.image) return item.image;
  const name = (item?.name || "").toLowerCase();

  // Breakfast & Tiffin
  if (name.includes("ghee roast")) return "/images/menu/ghee-roast.jpg";
  if (name.includes("masala dosa") || name.includes("dosa")) return "/images/kec-canteen.jpg";
  if (name.includes("idli")) return "/images/menu/idli.jpg";
  if (name.includes("poori")) return "/images/menu/poori-masala.jpg";
  if (name.includes("pongal")) return "/images/menu/pongal-vada.jpg";
  if (name.includes("medu vada") || name.includes("vada")) return "/images/menu/medu-vada.jpg";

  // Meals & Rice Bowls
  if (name.includes("paneer fried rice")) return "/images/menu/paneer-fried-rice.jpg";
  if (name.includes("veg fried rice") || name.includes("fried rice")) return "/images/menu/veg-fried-rice.jpg";
  if (name.includes("biryani")) return "/images/menu/biryani.jpg";
  if (name.includes("sambar rice") || name.includes("sambar")) return "/images/menu/sambar-rice.jpg";
  if (name.includes("curd rice") || name.includes("curd")) return "/images/menu/curd-rice.jpg";
  if (name.includes("lemon rice") || name.includes("lemon")) return "/images/menu/lemon-rice.jpg";
  if (name.includes("veg meals") || name.includes("meals")) return "/images/menu/meals.jpg";

  // Snacks & Bakery (only exact matches — no wrong dish fallbacks)
  if (name.includes("paneer puff")) return "/images/menu/paneer-puff.jpg";
  if (name.includes("veg puff")) return "/images/menu/veg-puff.jpg";
  if (name.includes("sandwich")) return "/images/menu/grilled-sandwich.jpg";
  if (name.includes("bread omelette") || name.includes("omelette")) return "/images/menu/bread-omelette.jpg";
  if (name.includes("samosa")) return "/images/menu/snacks.jpg";

  // Beverages & Juices (cleanly cropped individual photos)
  if (name.includes("masala tea") || name.includes("tea")) return "/images/menu/masala-tea.jpg";
  if (name.includes("filter coffee") || name.includes("coffee")) return "/images/menu/filter-coffee.jpg";
  if (name.includes("lime") || name.includes("mint cooler")) return "/images/menu/lime-cooler.jpg";
  if (name.includes("mango lassi") || name.includes("lassi")) return "/images/menu/mango-lassi.jpg";
  if (name.includes("rose milk") || name.includes("rose")) return "/images/menu/rose-milk.jpg";

  // Desserts & Sweets (cleanly cropped individual photos)
  if (name.includes("jamun")) return "/images/menu/gulab-jamun.jpg";
  if (name.includes("brownie")) return "/images/menu/brownie.jpg";

  // Honest placeholder for dishes without a dedicated photo yet
  return null;
}

export default function StudentMenuPage() {
  const [locations, setLocations] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedLoc, setSelectedLoc] = useState("MAIN");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [menuItems, setMenuItems] = useState([]);
  const [cart, setCart] = useState(null);
  const [addingItemId, setAddingItemId] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const activeLocation = locations.find((l) => l.code === selectedLoc);
  const cartItems = cart?.items || [];
  const cartCount = cartItems.reduce((acc, it) => acc + it.quantity, 0);
  const cartMap = Object.fromEntries(cartItems.map((it) => [it.food_item, it]));

  const loadLocationsAndCart = async () => {
    try {
      const [locs, cats, cartData] = await Promise.all([
        canteenApi.listLocations(),
        canteenApi.listCategories(),
        canteenApi.getCart(),
      ]);
      setLocations(locs);
      setCategories(cats);
      setCart(cartData);
      if (cartData.location_detail?.code) {
        setSelectedLoc(cartData.location_detail.code);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const loadMenu = async (locCode, catId, searchVal = searchTerm) => {
    setError("");
    try {
      const params = { location: locCode };
      if (catId) params.category = catId;
      if (searchVal.trim()) params.search = searchVal.trim();
      const res = await canteenApi.listMenu(params);
      setMenuItems(res.results || res);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadLocationsAndCart();
  }, []);

  useEffect(() => {
    if (selectedLoc) {
      loadMenu(selectedLoc, selectedCategory, searchTerm);
    }
  }, [selectedLoc, selectedCategory, searchTerm]);

  const handleSelectLocation = async (code) => {
    setSelectedLoc(code);
    setError("");
    setMessage("");
    try {
      const updated = await canteenApi.setCartLocation(code);
      setCart(updated);
      if (updated.removed_unavailable_items?.length > 0) {
        setMessage(
          `Switched to ${code}. Removed items unavailable at ${code}: ${updated.removed_unavailable_items.join(", ")}.`
        );
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAdd = async (item) => {
    setError("");
    setMessage("");
    setAddingItemId(item.id);
    try {
      const updatedCart = await canteenApi.addToCart(item.id, 1, selectedLoc);
      setCart(updatedCart);
      const updatedQty =
        (updatedCart.items || []).find((ci) => ci.food_item === item.id)?.quantity || 1;
      setMessage(`Added ${item.name} (${selectedLoc}) to cart (Qty: ${updatedQty}).`);
    } catch (err) {
      setError(err.message);
    } finally {
      setAddingItemId(null);
    }
  };

  const handleUpdateQty = async (cartItem, nextQty) => {
    setError("");
    setMessage("");
    setAddingItemId(cartItem.food_item);
    try {
      const updatedCart = await canteenApi.updateCartItem(cartItem.id, nextQty);
      setCart(updatedCart);
    } catch (err) {
      setError(err.message);
    } finally {
      setAddingItemId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Canteen Menu &amp; Location Selection</h2>
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            Select your collection point before adding items to cart (Free Delivery)
          </div>
        </div>
        <Link className="btn btn-primary" to="/canteen/cart">
          Review Cart ({cartCount})
        </Link>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      <div className="card">
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
          <div style={{ flex: "1 1 260px" }}>
            <label style={{ display: "block", fontSize: 13, fontWeight: 600, marginBottom: 6 }}>
              Collection Location
            </label>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {locations.map((loc) => (
                <button
                  key={loc.id}
                  type="button"
                  className={`btn ${selectedLoc === loc.code ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => handleSelectLocation(loc.code)}
                >
                  {loc.name}
                </button>
              ))}
            </div>
          </div>

          <div style={{ minWidth: 210 }}>
            <label htmlFor="stu-cat-filter" style={{ display: "block", fontSize: 13.5, fontWeight: 600, marginBottom: 6 }}>
              Category
            </label>
            <select
              id="stu-cat-filter"
              className="form-control"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>

          <div style={{ minWidth: 210 }}>
            <label htmlFor="stu-menu-search" style={{ display: "block", fontSize: 13.5, fontWeight: 600, marginBottom: 6 }}>
              Search Menu
            </label>
            <input
              id="stu-menu-search"
              className="form-control"
              placeholder="Dosa, Biryani, Coffee..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        {activeLocation && (
          <div
            className={`alert ${activeLocation.is_past_cutoff ? "alert-danger" : "alert-info"}`}
            style={{ marginTop: 14, marginBottom: 0 }}
          >
            {activeLocation.order_cutoff_time
              ? activeLocation.is_past_cutoff
                ? `${activeLocation.name}: Order cutoff (11:30 AM IST) has passed for today.`
                : `${activeLocation.name}: Accepts orders until 11:30 AM IST • Scheduled arrival 12:30 PM IST (Free Delivery).`
              : `${activeLocation.name}: Open for counter collection (no 11:30 AM mini-canteen cutoff).`}
          </div>
        )}
      </div>

      <div className="menu-grid">
        {menuItems.map((item) => {
          const inCart = cartMap[item.id];
          const isBusy = addingItemId === item.id;
          const photoUrl = getMenuPhoto(item);
          return (
            <div key={item.id} className="menu-card">
              {photoUrl ? (
                <img
                  src={photoUrl}
                  alt={item.name}
                  className="menu-card-img"
                  loading="lazy"
                />
              ) : (
                <div className="menu-card-placeholder">{item.category_name}</div>
              )}
              <div className="menu-card-body">
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <strong>{item.name}</strong>
                  <strong>₹{item.price}</strong>
                </div>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", flex: 1 }}>
                  {item.description || "Freshly prepared at KEC Main Canteen."}
                </div>

                {inCart ? (
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={isBusy}
                      onClick={() => handleUpdateQty(inCart, inCart.quantity - 1)}
                    >
                      -
                    </button>
                    <strong style={{ fontSize: 13 }}>In Cart: {inCart.quantity}</strong>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={isBusy || activeLocation?.is_past_cutoff}
                      onClick={() => handleUpdateQty(inCart, inCart.quantity + 1)}
                    >
                      +
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm btn-block"
                    disabled={isBusy || activeLocation?.is_past_cutoff}
                    onClick={() => handleAdd(item)}
                  >
                    {activeLocation?.is_past_cutoff
                      ? "Cutoff Passed"
                      : isBusy
                        ? "Adding..."
                        : "Add to Cart"}
                  </button>
                )}
              </div>
            </div>
          );
        })}
        {menuItems.length === 0 && (
          <div className="card">No available food items configured for {selectedLoc}.</div>
        )}
      </div>
    </div>
  );
}
