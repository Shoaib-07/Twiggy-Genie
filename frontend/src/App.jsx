import { useEffect, useMemo, useState } from "react";
import {
  ShoppingBag, Search, Send, Plus, Minus, Trash2, LogOut,
  Utensils, MapPin, MessageCircle, Package, RefreshCw, CheckCircle2
} from "lucide-react";
import "./App.css";

const API = "https://twiggy-genie-9afh.onrender.com";
const THREAD_KEY = "twiggy_genie_thread_id";

async function api(path, { token, ...options } = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${API}${path}`, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === "string" ? detail : detail?.message || JSON.stringify(detail) || `Request failed (${response.status})`);
  }
  return data;
}

function newThreadId() {
  return `web-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("twiggy_token") || "");
  const [authMode, setAuthMode] = useState("login");
  const [auth, setAuth] = useState({ email: "", password: "", name: "", city: "Bengaluru", diet: "veg", allergens: "", default_budget: 500 });
  const [authBusy, setAuthBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [city, setCity] = useState("Bengaluru");
  const [restaurants, setRestaurants] = useState([]);
  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [searchBusy, setSearchBusy] = useState(false);

  const [cart, setCart] = useState({ items: [], total_items: 0, total_amount: 0 });
  const [cartBusy, setCartBusy] = useState(false);

  const [messages, setMessages] = useState([]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [threadId, setThreadId] = useState(() => localStorage.getItem(THREAD_KEY) || newThreadId());
  const [lastTrace, setLastTrace] = useState([]);

  const [trackingId, setTrackingId] = useState("");
  const [trackedOrder, setTrackedOrder] = useState(null);
  const [deliveryAddress, setDeliveryAddress] = useState("");
  const [deliveryLat, setDeliveryLat] = useState("12.9716");
  const [deliveryLng, setDeliveryLng] = useState("77.5946");

  const authenticated = Boolean(token);
  const cartTotal = useMemo(() => Number(cart.total_amount || 0), [cart]);

  useEffect(() => { localStorage.setItem(THREAD_KEY, threadId); }, [threadId]);

  useEffect(() => {
    if (authenticated) {
      refreshCart();
      loadRestaurants();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authenticated]);

  function clearAlerts() { setError(""); setNotice(""); }

  async function submitAuth(event) {
    event.preventDefault();
    clearAlerts();
    setAuthBusy(true);
    try {
      const endpoint = authMode === "signup" ? "/api/auth/signup" : "/api/auth/login";
      const payload = authMode === "signup"
        ? {
            email: auth.email, password: auth.password, name: auth.name,
            city: auth.city, diet: auth.diet,
            allergens: auth.allergens.split(",").map(x => x.trim().toLowerCase()).filter(Boolean),
            default_budget: Number(auth.default_budget)
          }
        : { email: auth.email, password: auth.password };
      const result = await api(endpoint, { method: "POST", body: JSON.stringify(payload) });
      localStorage.setItem("twiggy_token", result.token);
      setToken(result.token);
      setNotice(authMode === "signup" ? "Account created successfully." : "Welcome back!");
      setThreadId(newThreadId());
      setMessages([]);
    } catch (e) {
      setError(e.message);
    } finally {
      setAuthBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("twiggy_token");
    setToken("");
    setRestaurants([]);
    setMenu([]);
    setCart({ items: [], total_items: 0, total_amount: 0 });
    setMessages([]);
    setLastTrace([]);
    setTrackedOrder(null);
  }

  async function loadRestaurants() {
    setSearchBusy(true); clearAlerts();
    try {
      const query = new URLSearchParams({ city, veg_only: "false" });
      const result = await api(`/api/restaurants/?${query}`);
      setRestaurants(result.restaurants || []);
      setSelectedRestaurant(null);
      setMenu([]);
    } catch (e) { setError(e.message); }
    finally { setSearchBusy(false); }
  }

  async function openMenu(restaurant) {
    setSelectedRestaurant(restaurant);
    setMenu([]);
    clearAlerts();
    try {
      const result = await api(`/api/restaurants/${encodeURIComponent(restaurant.id)}/menu`);
      setMenu(result.menu || []);
    } catch (e) { setError(e.message); }
  }

  async function refreshCart() {
    if (!token) return;
    setCartBusy(true);
    try { setCart(await api("/api/cart/", { token })); }
    catch (e) { setError(e.message); }
    finally { setCartBusy(false); }
  }

  async function addDish(dish) {
    clearAlerts();
    try {
      await api("/api/cart/items", { token, method: "POST", body: JSON.stringify({ dish_id: dish.id, quantity: 1 }) });
      await refreshCart();
      setNotice(`${dish.name} added to cart.`);
    } catch (e) { setError(e.message); }
  }

  async function updateQuantity(item, quantity) {
    if (quantity < 1) return removeItem(item.item_id);
    try {
      await api(`/api/cart/items/${item.item_id}`, { token, method: "PATCH", body: JSON.stringify({ quantity }) });
      await refreshCart();
    } catch (e) { setError(e.message); }
  }

  async function removeItem(itemId) {
    try {
      await api(`/api/cart/items/${itemId}`, { token, method: "DELETE" });
      await refreshCart();
    } catch (e) { setError(e.message); }
  }

  async function sendChat(event) {
    event?.preventDefault();
    const message = chatInput.trim();
    if (!message || chatBusy) return;
    clearAlerts();
    setMessages(prev => [...prev, { role: "user", content: message }]);
    setChatInput("");
    setChatBusy(true);
    try {
      const result = await api("/api/chat", {
        token, method: "POST",
        body: JSON.stringify({ message, thread_id: threadId })
      });
      setMessages(prev => [...prev, { role: "assistant", content: result.reply, pending: result.pending_confirmation }]);
      setLastTrace(result.tool_trace || []);
      await refreshCart();
    } catch (e) {
      setError(e.message);
      setMessages(prev => [...prev, { role: "assistant", content: `Sorry, something went wrong: ${e.message}` }]);
    } finally { setChatBusy(false); }
  }

  async function trackOrder(event) {
    event.preventDefault(); clearAlerts(); setTrackedOrder(null);
    try {
      const result = await api(`/api/orders/${encodeURIComponent(trackingId)}`, { token });
      setTrackedOrder(result);
    } catch (e) { setError(e.message); }
  }

  async function cancelOrder() {
    if (!trackedOrder) return;
    try {
      const result = await api(`/api/orders/${trackedOrder.order_id}/cancel`, { token, method: "POST", body: "{}" });
      setNotice(result.message || "Order cancelled.");
      await trackOrder({ preventDefault() {} });
    } catch (e) { setError(e.message); }
  }

  function startCheckout() {
    const address = deliveryAddress.trim();
    if (!address) {
      setError("Enter your delivery address first.");
      return;
    }
    const prompt = `Please preview my current cart for delivery to ${address}. My delivery coordinates are latitude ${deliveryLat} and longitude ${deliveryLng}. Show me the complete order summary. Do not place the order until I explicitly confirm.`;
    setChatInput(prompt);
    document.getElementById("chat-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  if (!authenticated) {
    return (
      <main className="auth-shell">
        <div className="auth-art">
          <div className="brand-mark"><Utensils size={22} /> Twiggy Genie</div>
          <div className="auth-copy">
            <span className="eyebrow">YOUR AI FOOD COMPANION</span>
            <h1>Cravings, meet<br /><em>intelligence.</em></h1>
            <p>Discover food, build your cart and order through a conversational AI assistant.</p>
            <div className="food-orbit"><span>🍜</span><span>🥗</span><span>🍕</span><span>🍰</span></div>
          </div>
          <small>Powered by AI · Built for delightful food discovery</small>
        </div>
        <form className="auth-card" onSubmit={submitAuth}>
          <div className="mobile-brand"><Utensils size={20} /> Twiggy Genie</div>
          <span className="eyebrow">GET STARTED</span>
          <h2>{authMode === "login" ? "Welcome back" : "Create your account"}</h2>
          <p className="muted">{authMode === "login" ? "Sign in to continue your food journey." : "A few details to personalize your experience."}</p>
          <label>Email address<input type="email" required value={auth.email} onChange={e => setAuth({ ...auth, email: e.target.value })} placeholder="you@example.com" /></label>
          <label>Password<input type="password" required minLength={authMode === "signup" ? 8 : 1} value={auth.password} onChange={e => setAuth({ ...auth, password: e.target.value })} placeholder="Enter your password" /></label>
          {authMode === "signup" && <>
            <label>Your name<input required minLength={2} value={auth.name} onChange={e => setAuth({ ...auth, name: e.target.value })} placeholder="Full name" /></label>
            <div className="form-grid">
              <label>City<input required value={auth.city} onChange={e => setAuth({ ...auth, city: e.target.value })} /></label>
              <label>Food preference<select value={auth.diet} onChange={e => setAuth({ ...auth, diet: e.target.value })}><option value="veg">Vegetarian</option><option value="nonveg">Non-vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option></select></label>
            </div>
            <label>Allergens <span className="optional">(comma separated)</span><input value={auth.allergens} onChange={e => setAuth({ ...auth, allergens: e.target.value })} placeholder="peanut, dairy" /></label>
            <label>Default budget (₹)<input type="number" min="1" value={auth.default_budget} onChange={e => setAuth({ ...auth, default_budget: e.target.value })} /></label>
          </>}
          {error && <div className="alert error">{error}</div>}
          <button className="primary full" disabled={authBusy}>{authBusy ? "Please wait…" : authMode === "login" ? "Sign in" : "Create account"}</button>
          <p className="switch-auth">{authMode === "login" ? "New to Twiggy Genie?" : "Already have an account?"} <button type="button" className="text-button" onClick={() => { clearAlerts(); setAuthMode(authMode === "login" ? "signup" : "login"); }}> {authMode === "login" ? "Create account" : "Sign in"}</button></p>
        </form>
      </main>
    );
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#"><span className="brand-icon"><Utensils size={19} /></span> Twiggy <b>Genie</b></a>
        <div className="top-actions"><span className="status-dot">AI assistant online</span><button className="icon-button" title="Refresh cart" onClick={refreshCart}><RefreshCw size={17} /></button><button className="logout-button" onClick={logout}><LogOut size={16} /> Sign out</button></div>
      </header>

      <section className="welcome-strip">
        <div><span className="eyebrow">GOOD FOOD, SMART CHOICES</span><h1>What are you craving today?</h1><p>Explore local favourites or let Genie find the perfect meal.</p></div>
        <div className="welcome-emoji">🥢</div>
      </section>

      {(error || notice) && <div className={`global-alert ${error ? "error" : "success"}`}>{error || notice}<button onClick={clearAlerts}>×</button></div>}

      <main className="dashboard-grid">
        <section className="main-column">
          <section className="panel discovery-panel">
            <div className="section-heading"><div><span className="eyebrow">DISCOVER</span><h2>Restaurants near you</h2></div><span className="count-pill">{restaurants.length} places</span></div>
            <form className="search-row" onSubmit={e => { e.preventDefault(); loadRestaurants(); }}><div className="search-input"><Search size={18} /><input value={city} onChange={e => setCity(e.target.value)} placeholder="Search by city" /></div><button className="primary" disabled={searchBusy}>{searchBusy ? "Searching…" : "Search"}</button></form>
            <div className="restaurant-grid">
              {restaurants.map(r => <button key={r.id} className={`restaurant-card ${selectedRestaurant?.id === r.id ? "selected" : ""}`} onClick={() => openMenu(r)}>
                <div className="restaurant-art">{r.cuisine?.toLowerCase().includes("south") ? "🥘" : r.cuisine?.toLowerCase().includes("dessert") ? "🍰" : r.cuisine?.toLowerCase().includes("chinese") ? "🥡" : "🍽️"}</div>
                <div className="restaurant-info"><strong>{r.name}</strong><span>{r.cuisine || "Multi-cuisine"} · {r.city}</span><div className="restaurant-meta"><span>★ {Number(r.rating || 0).toFixed(1)}</span><span className={r.is_open ? "open" : "closed"}>{r.is_open ? "Open" : "Closed"}</span></div></div>
              </button>)}
              {!restaurants.length && <div className="empty-state">No restaurants loaded. Search a city to explore.</div>}
            </div>
          </section>

          {selectedRestaurant && <section className="panel menu-panel">
            <div className="section-heading"><div><span className="eyebrow">MENU</span><h2>{selectedRestaurant.name}</h2></div><span className="muted">{menu.length} dishes</span></div>
            <div className="dish-list">{menu.map(d => <div className="dish-row" key={d.id}><div className="dish-icon">🍴</div><div className="dish-details"><strong>{d.name}</strong><span>{d.veg_type} · {d.prep_minutes} min · ★ {Number(d.rating || 0).toFixed(1)}</span><small>Allergens: {(d.allergens || []).join(", ") || "None listed"}</small></div><strong className="dish-price">₹{d.price}</strong><button className="add-button" disabled={!selectedRestaurant.is_open} onClick={() => addDish(d)}><Plus size={16} /> Add</button></div>)}</div>
          </section>}

          <section className="panel tracking-panel">
            <div className="section-heading"><div><span className="eyebrow">ORDER UPDATES</span><h2>Track an order</h2></div><Package size={22} className="heading-icon" /></div>
            <form className="tracking-form" onSubmit={trackOrder}><input type="number" min="1" value={trackingId} onChange={e => setTrackingId(e.target.value)} placeholder="Enter order ID" required /><button className="secondary">Track order</button></form>
            {trackedOrder && <div className="tracked-card"><div><strong>Order #{trackedOrder.order_id}</strong><span className="order-status">{trackedOrder.status}</span></div><p>₹{trackedOrder.total_amount} · {trackedOrder.estimated_delivery_minutes} min estimated</p><small>{trackedOrder.delivery_address}</small>{trackedOrder.status === "PLACED" && <button className="danger-link" onClick={cancelOrder}>Cancel order</button>}</div>}
          </section>
        </section>

        <aside className="side-column">
          <section className="panel cart-panel">
            <div className="section-heading"><div><span className="eyebrow">YOUR SELECTION</span><h2><ShoppingBag size={20} /> Your cart</h2></div><span className="count-pill">{cart.total_items || 0} items</span></div>
            {cartBusy ? <p className="muted">Loading cart…</p> : cart.items?.length ? <div className="cart-items">{cart.items.map(item => <div className="cart-item" key={item.item_id}><div className="cart-item-info"><strong>{item.dish_name}</strong><small>₹{item.unit_price} each</small></div><div className="quantity-control"><button onClick={() => updateQuantity(item, item.quantity - 1)}><Minus size={13} /></button><span>{item.quantity}</span><button onClick={() => updateQuantity(item, item.quantity + 1)}><Plus size={13} /></button></div><strong>₹{item.subtotal}</strong><button className="remove-button" onClick={() => removeItem(item.item_id)} title="Remove"><Trash2 size={14} /></button></div>)}</div> : <div className="empty-cart"><ShoppingBag size={28} /><p>Your cart is waiting for something delicious.</p></div>}
            <div className="cart-total"><span>Subtotal</span><strong>₹{cartTotal.toFixed(2)}</strong></div>
            <div className="delivery-fields">
              <label><MapPin size={14} /> Delivery address<input value={deliveryAddress} onChange={e => setDeliveryAddress(e.target.value)} placeholder="House, street, area, city" /></label>
              <div className="form-grid"><label>Latitude<input value={deliveryLat} onChange={e => setDeliveryLat(e.target.value)} /></label><label>Longitude<input value={deliveryLng} onChange={e => setDeliveryLng(e.target.value)} /></label></div>
            </div>
            <button className="primary full" disabled={!cart.items?.length} onClick={startCheckout}>Preview order with Genie</button>
            <p className="tiny-note">Genie will show a preview. Your order is not placed until you explicitly confirm in chat.</p>
          </section>

          <section className="panel chat-panel" id="chat-panel">
            <div className="chat-heading"><div className="genie-avatar">✦</div><div><strong>Ask Twiggy Genie</strong><span><i /> Ready to help</span></div><MessageCircle size={19} /></div>
            <div className="chat-messages">
              {!messages.length && <div className="chat-welcome"><div className="genie-large">✦</div><strong>Hi! I'm your food Genie.</strong><p>Ask me to find restaurants, recommend dishes or manage your order.</p><div className="suggestions"><button onClick={() => setChatInput("Find the best vegetarian restaurants in Bengaluru")}>Find vegetarian food</button><button onClick={() => setChatInput("Show my cart")}>View my cart</button><button onClick={() => setChatInput("Help me choose a meal under ₹500")}>Meal under ₹500</button></div></div>}
              {messages.map((m, i) => <div key={i} className={`chat-bubble ${m.role}`}>{m.role === "assistant" && <span className="bubble-avatar">✦</span>}<div>{m.content.split("\n").map((line, j) => <p key={j}>{line || "\u00a0"}</p>)}{m.pending && <small className="pending-label">Confirmation pending</small>}</div></div>)}
              {chatBusy && <div className="typing">Genie is thinking…</div>}
            </div>
            <form className="chat-composer" onSubmit={sendChat}><textarea rows="2" value={chatInput} onChange={e => setChatInput(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); } }} placeholder="Message your Genie…" /><button className="send-button" disabled={!chatInput.trim() || chatBusy}><Send size={17} /></button></form>
            <div className="thread-footer"><span>Conversation saved</span><button onClick={() => { setThreadId(newThreadId()); setMessages([]); setLastTrace([]); }}>New chat</button></div>
            {lastTrace.length > 0 && <details className="tool-trace"><summary>Tool activity · {lastTrace.length}</summary>{lastTrace.map((t, i) => <div key={i} className="trace-item"><strong>{t.tool}</strong><pre>{JSON.stringify(t.arguments, null, 2)}</pre><span className={t.result?.success ? "trace-ok" : "trace-fail"}>{t.result?.message || "Completed"}</span></div>)}</details>}
          </section>
        </aside>
      </main>
      <footer className="footer">Twiggy Genie <span>·</span> Smart ordering, made simple</footer>
    </div>
  );
}
