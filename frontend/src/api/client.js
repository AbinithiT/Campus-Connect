/**
 * Centralized API client for CampusConnect Django session + CSRF backend.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) {
    return decodeURIComponent(parts.pop().split(";").shift());
  }
  return "";
}

async function safeFetch(url, options) {
  try {
    return await fetch(url, options);
  } catch {
    throw new ApiError(
      "Cannot connect to CampusConnect server. Ensure Vite frontend and Django backend are running, then refresh this page.",
      0
    );
  }
}

async function ensureCsrfCookie() {
  if (!getCookie("csrftoken")) {
    await safeFetch(`${API_BASE}/api/auth/csrf/`, {
      method: "GET",
      credentials: "include",
    });
  }
}

export class ApiError extends Error {
  constructor(message, status, details = null) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

function extractErrorMessage(payload, fallback) {
  if (!payload) return fallback;
  if (payload.error) {
    if (payload.error.details && typeof payload.error.details === "object") {
      const firstKey = Object.keys(payload.error.details)[0];
      const firstVal = payload.error.details[firstKey];
      if (Array.isArray(firstVal) && firstVal.length > 0) {
        return `${firstKey}: ${firstVal[0]}`;
      }
      if (typeof firstVal === "string") {
        return firstVal;
      }
    }
    if (payload.error.message) return payload.error.message;
  }
  if (payload.detail) return payload.detail;
  return fallback;
}

export async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const isFormData = options.body instanceof FormData;

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    await ensureCsrfCookie();
  }

  const headers = { ...(options.headers || {}) };
  if (!isFormData && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrfToken = getCookie("csrftoken");
    if (csrfToken) {
      headers["X-CSRFToken"] = csrfToken;
    }
  }

  const response = await safeFetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
    body: isFormData
      ? options.body
      : options.body && typeof options.body !== "string"
        ? JSON.stringify(options.body)
        : options.body,
  });

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const fallback =
      response.status >= 500 && !data
        ? "Cannot reach Django backend (HTTP 500). Please ensure the backend server is running on http://127.0.0.1:8000."
        : `Request failed with status ${response.status}`;
    throw new ApiError(
      extractErrorMessage(data, fallback),
      response.status,
      data?.error?.details || data
    );
  }
  return data;
}

export const ALLOWED_COLLEGE_DOMAINS = ["kongu.edu", "kongu.ac.in"];

export function isOfficialCollegeEmail(email) {
  const cleaned = String(email || "").trim().toLowerCase();
  const parts = cleaned.split("@");
  if (parts.length !== 2 || !parts[0]) return false;
  return ALLOWED_COLLEGE_DOMAINS.includes(parts[1]);
}

export const authApi = {
  getCsrf: () => apiRequest("/api/auth/csrf/"),
  me: () => apiRequest("/api/auth/me/"),
  signupCampus: (payload) =>
    apiRequest("/api/auth/signup/", {
      method: "POST",
      body: payload,
    }),
  registerStaff: (payload) =>
    apiRequest("/api/auth/staff-register/", {
      method: "POST",
      body: payload,
    }),
  activateAccount: (payload) =>
    apiRequest("/api/auth/activate/", {
      method: "POST",
      body: payload,
    }),
  loginCampus: (email, password) =>
    apiRequest("/api/auth/login/", {
      method: "POST",
      body: { email, password },
    }),
  loginStudentPortal: (email, password) =>
    apiRequest("/api/auth/student-login/", {
      method: "POST",
      body: { email, password },
    }),
  loginStaffPortal: (email, password) =>
    apiRequest("/api/auth/staff-login/", {
      method: "POST",
      body: { email, password },
    }),
  loginCanteenPortal: (email, password) =>
    apiRequest("/api/auth/canteen-login/", {
      method: "POST",
      body: { email, password },
    }),
  loginAdminPortal: (email, password) =>
    apiRequest("/api/auth/admin-login/", {
      method: "POST",
      body: { email, password },
    }),
  logout: () => apiRequest("/api/auth/logout/", { method: "POST" }),
};

export const rbacApi = {
  listModules: () => apiRequest("/api/rbac/modules/"),
  listRoles: () => apiRequest("/api/rbac/roles/"),
  listUsers: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/rbac/users/${qs ? `?${qs}` : ""}`);
  },
  createStaff: (payload) =>
    apiRequest("/api/rbac/staff/" === "/api/rbac/staff/" ? "/api/rbac/users/" : "/api/rbac/users/", {
      method: "POST",
      body: payload,
    }),
  updateUserStatus: (userId, accountStatus) =>
    apiRequest(`/api/rbac/users/${userId}/status/`, {
      method: "PATCH",
      body: { account_status: accountStatus },
    }),
  issueActivationToken: (userId) =>
    apiRequest(`/api/rbac/users/${userId}/activate-token/`, { method: "POST" }),
  assignRoles: (userId, payload) =>
    apiRequest(`/api/rbac/users/${userId}/roles/`, {
      method: "POST",
      body: payload,
    }),
  revokeRole: (userId, roleCode) =>
    apiRequest(`/api/rbac/users/${userId}/roles/revoke/`, {
      method: "POST",
      body: { role_code: roleCode },
    }),
  assignLocation: (userId, locationCode) =>
    apiRequest(`/api/rbac/users/${userId}/locations/`, {
      method: "POST",
      body: { location_code: locationCode },
    }),
  listStaffRequests: (statusVal = "") =>
    apiRequest(`/api/rbac/staff-requests/${statusVal ? `?status=${statusVal}` : ""}`),
  submitStaffRequest: (payload) =>
    apiRequest("/api/rbac/staff-requests/", { method: "POST", body: payload }),
  reviewStaffRequest: (reqId, payload) =>
    apiRequest(`/api/rbac/staff-requests/${reqId}/review/`, {
      method: "POST",
      body: payload,
    }),
  listAuditLogs: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/rbac/audit-logs/${qs ? `?${qs}` : ""}`);
  },
};

export const lostFoundApi = {
  listItems: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/lost-found/items/${qs ? `?${qs}` : ""}`);
  },
  createItem: (payload) =>
    apiRequest("/api/lost-found/items/", { method: "POST", body: payload }),
  moderateItem: (itemId, statusValue) =>
    apiRequest(`/api/lost-found/items/${itemId}/moderate/`, {
      method: "PATCH",
      body: { status: statusValue },
    }),
  submitClaim: (itemId, proofDescription) =>
    apiRequest(`/api/lost-found/items/${itemId}/claim/`, {
      method: "POST",
      body: { proof_description: proofDescription },
    }),
  listClaims: () => apiRequest("/api/lost-found/claims/"),
  reviewClaim: (claimId, decision, remarks = "") =>
    apiRequest(`/api/lost-found/claims/${claimId}/review/`, {
      method: "POST",
      body: { decision, remarks },
    }),
};

export const routesApi = {
  listRoutes: () => apiRequest("/api/routes/"),
  createRoute: (payload) =>
    apiRequest("/api/routes/", { method: "POST", body: payload }),
  updateRoute: (routeId, payload) =>
    apiRequest(`/api/routes/${routeId}/`, { method: "PATCH", body: payload }),
  listPlaces: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/routes/places/${qs ? `?${qs}` : ""}`);
  },
  createPlace: (payload) =>
    apiRequest("/api/routes/places/", { method: "POST", body: payload }),
  navigate: (fromId, toId) => {
    const qs = new URLSearchParams({ ...(fromId ? { from: fromId } : {}), to: toId }).toString();
    return apiRequest(`/api/routes/navigate/?${qs}`);
  },
};

export const canteenApi = {
  listLocations: () => apiRequest("/api/canteen/locations/"),
  listCategories: () => apiRequest("/api/canteen/categories/"),
  createCategory: (payload) =>
    apiRequest("/api/canteen/categories/", { method: "POST", body: payload }),
  updateCategory: (id, payload) =>
    apiRequest(`/api/canteen/categories/${id}/`, { method: "PATCH", body: payload }),
  listMenu: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/canteen/menu/${qs ? `?${qs}` : ""}`);
  },
  createMenuItem: (formData) =>
    apiRequest("/api/canteen/menu/", { method: "POST", body: formData }),
  updateMenuItem: (id, payload) =>
    apiRequest(`/api/canteen/menu/${id}/`, { method: "PATCH", body: payload }),
  updateLocationAvailability: (id, payload) =>
    apiRequest(`/api/canteen/menu/${id}/availability/`, { method: "PATCH", body: payload }),
  getCart: () => apiRequest("/api/canteen/cart/"),
  setCartLocation: (locationCode) =>
    apiRequest("/api/canteen/cart/location/", {
      method: "PATCH",
      body: { location_code: locationCode },
    }),
  addToCart: (foodItemId, quantity, locationCode) =>
    apiRequest("/api/canteen/cart/items/", {
      method: "POST",
      body: { food_item_id: foodItemId, quantity, location_code: locationCode },
    }),
  updateCartItem: (itemId, quantity) =>
    apiRequest(`/api/canteen/cart/items/${itemId}/`, {
      method: "PATCH",
      body: { quantity },
    }),
  removeCartItem: (itemId) =>
    apiRequest(`/api/canteen/cart/items/${itemId}/`, { method: "DELETE" }),
  clearCart: () => apiRequest("/api/canteen/cart/", { method: "DELETE" }),
  listOrders: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/canteen/orders/${qs ? `?${qs}` : ""}`);
  },
  createOrder: (payload) =>
    apiRequest("/api/canteen/orders/", { method: "POST", body: payload }),
  updateOrderStatus: (orderId, statusValue) =>
    apiRequest(`/api/canteen/orders/${orderId}/status/`, {
      method: "PATCH",
      body: { status: statusValue },
    }),
  listPayments: () => apiRequest("/api/canteen/payments/"),
  initiatePayment: (orderId, idempotencyKey) =>
    apiRequest("/api/canteen/payments/initiate/", {
      method: "POST",
      body: { order_id: orderId, gateway_mode: "SIMULATED", idempotency_key: idempotencyKey },
    }),
  verifyPayment: (paymentReference, outcome, failureReason = "") =>
    apiRequest("/api/canteen/payments/verify/", {
      method: "POST",
      body: {
        payment_reference: paymentReference,
        outcome,
        failure_reason: failureReason,
      },
    }),
  listRefunds: () => apiRequest("/api/canteen/refunds/"),
  createRefund: (payload) =>
    apiRequest("/api/canteen/refunds/", { method: "POST", body: payload }),
  listDispatchBatches: () => apiRequest("/api/canteen/dispatch/"),
  createDispatchBatch: (payload) =>
    apiRequest("/api/canteen/dispatch/", { method: "POST", body: payload }),
  dispatchBatch: (id) =>
    apiRequest(`/api/canteen/dispatch/${id}/dispatch/`, { method: "POST" }),
  arriveBatch: (id) =>
    apiRequest(`/api/canteen/dispatch/${id}/arrive/`, { method: "POST" }),
  receiveBatch: (id) =>
    apiRequest(`/api/canteen/dispatch/${id}/receive/`, { method: "POST" }),
  verifyCollectionPin: (payload) =>
    apiRequest("/api/canteen/collection/verify/", { method: "POST", body: payload }),
  requestPartialFulfilment: (payload) =>
    apiRequest("/api/canteen/fulfilment/request/", { method: "POST", body: payload }),
  respondPartialFulfilment: (id, decision) =>
    apiRequest(`/api/canteen/fulfilment/${id}/respond/`, {
      method: "POST",
      body: { decision },
    }),
  getDashboardSummary: (locationCode = "") =>
    apiRequest(`/api/canteen/dashboard/summary/${locationCode ? `?location=${locationCode}` : ""}`),
  listNotifications: () => apiRequest("/api/canteen/notifications/"),
  markNotificationRead: (id) =>
    apiRequest(`/api/canteen/notifications/${id}/read/`, { method: "POST" }),
  markAllNotificationsRead: () =>
    apiRequest("/api/canteen/notifications/read-all/", { method: "POST" }),
};
