import axios from 'axios';

// Offline/local deployments must use the Django server on their own machine.
export const resolveApiBaseUrl = (hostname, configuredApiUrl) => {
  const isLoopback = ['localhost', '127.0.0.1', '::1'].includes(hostname);
  const isPrivateNetworkHost = (
    /^10(?:\.\d{1,3}){3}$/.test(hostname)
    || /^192\.168(?:\.\d{1,3}){2}$/.test(hostname)
    || /^172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}$/.test(hostname)
    || /^169\.254(?:\.\d{1,3}){2}$/.test(hostname)
    || hostname.endsWith('.local')
  );
  const configuredApiIsLocal = configuredApiUrl
    && /^https?:\/\/(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?:\/|$)/i.test(configuredApiUrl);

  if (isLoopback) {
    return configuredApiIsLocal ? configuredApiUrl : 'http://127.0.0.1:8000/api';
  }
  if (isPrivateNetworkHost) {
    return `http://${hostname}:8000/api`;
  }
  return configuredApiUrl || '/api';
};

const API_BASE_URL = resolveApiBaseUrl(window.location.hostname, process.env.REACT_APP_API_URL);

const getCsrfToken = () => {
  const name = 'csrftoken';
  const cookies = document.cookie.split(';').map((cookie) => cookie.trim());
  const match = cookies.find((cookie) => cookie.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.substring(name.length + 1)) : '';
};

const prepareImageUpload = (data) => {
  if (!data || !Object.values(data).some((value) => value instanceof Blob)) {
    return { data, config: {} };
  }

  const formData = new FormData();
  Object.entries(data).forEach(([key, value]) => {
    if (value !== undefined && value !== null) {
      const formValue = value instanceof Blob
        ? value
        : ['phone_numbers', 'contacts', 'bank_accounts'].includes(key) && Array.isArray(value)
          ? JSON.stringify(value)
          : String(value);
      formData.append(key, formValue);
    }
  });

  return {
    data: formData,
    config: {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    },
  };
};

const getMediaUrl = (path) => {
  if (!path || /^https?:\/\//i.test(path)) return path;
  const apiUrl = new URL(API_BASE_URL, window.location.origin);
  return new URL(path, `${apiUrl.origin}/`).toString();
};

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

export const fetchAllPages = async (request, params = {}) => {
  const items = [];
  let page = 1;

  while (true) {
    const response = await request({ ...params, page });
    const payload = response.data;
    if (Array.isArray(payload)) {
      return items.concat(payload);
    }
    if (!Array.isArray(payload?.results)) {
      throw new Error('Unexpected paginated API response');
    }

    items.push(...payload.results);
    if (!payload.next) {
      return items;
    }
    page += 1;
  }
};

export const downloadExport = async (url, format, filename, payload = null) => {
  const response = payload
    ? await api.post(url, { ...payload, format }, { responseType: 'blob' })
    : await api.get(url, { params: { format }, responseType: 'blob' });
  const disposition = response.headers['content-disposition'] || '';
  const serverFilename = disposition.match(/filename="?([^";]+)"?/i)?.[1];
  const extension = format === 'xlsx' ? 'xlsx' : format;
  const blobUrl = window.URL.createObjectURL(response.data);
  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = serverFilename || `${filename}.${extension}`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(blobUrl);
};

// Add token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Token ${token}`;
  }

  if (config.method && ['post', 'put', 'patch', 'delete'].includes(config.method.toLowerCase())) {
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      config.headers['X-CSRFToken'] = csrfToken;
    }
  }

  return config;
});

// Handle 401 responses
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      if (window.location.pathname !== '/login') {
        window.location.replace('/login');
      }
    }
    return Promise.reject(error);
  }
);

// Authentication APIs
export const authAPI = {
  login: (credentials) => api.post('/auth/login/', credentials),
  logout: () => api.post('/auth/logout/'),
  getProfile: () => api.get('/auth/profile/'),
  register: (userData) => {
    const request = prepareImageUpload(userData);
    return api.post('/auth/register/', request.data, request.config);
  },
  getUsers: () => api.get('/auth/users/'),
  getDrivers: () => api.get('/auth/drivers/'),
  updateDriver: (driverId, data) => {
    const request = prepareImageUpload(data);
    return api.patch(`/auth/drivers/${driverId}/`, request.data, request.config);
  },
  updateDriverStatus: (driverId, status) =>
    api.patch(`/auth/drivers/${driverId}/status/`, { status }),
  updateUserRole: (userId, data) => api.patch(`/auth/users/${userId}/role/`, data),
};

export { getMediaUrl };

// Branch APIs
export const branchAPI = {
  getBranches: (params = {}) => api.get('/branches/', { params }),
  getBranch: (id) => api.get(`/branches/${id}/`),
  createBranch: (data) => {
    const request = prepareImageUpload(data);
    return api.post('/branches/', request.data, request.config);
  },
  updateBranch: (id, data) => {
    const request = prepareImageUpload(data);
    return api.put(`/branches/${id}/`, request.data, request.config);
  },
  deleteBranch: (id) => api.delete(`/branches/${id}/`),
  getHeadquarters: () => api.get('/branches/headquarters/'),
  getCustodyTransactions: (branchId) => api.get(`/branches/${branchId}/transactions/`),
  addCustodyBalance: (branchId, data) => api.post(`/branches/${branchId}/add-custody/`, data),
  withdrawCustodyToDriver: (branchId, data) => api.post(`/branches/${branchId}/withdraw-custody/`, data),
  getCustodyStatus: (branchId) => api.get(`/branches/${branchId}/custody-status/`),
  getCustodyAlerts: (branchId) => api.get(`/branches/${branchId}/alerts/`),
  acknowledgeAlert: (alertId) => api.post(`/branches/alerts/${alertId}/acknowledge/`),
  getCustodyStatistics: (branchId) => api.get(`/branches/${branchId}/statistics/`),
  getAllBranchesSummary: () => api.get('/branches/summary/'),
};

// Vehicle APIs
export const vehicleAPI = {
  getVehicles: (params = {}) => api.get('/vehicles/', { params }),
  getVehicle: (id) => api.get(`/vehicles/${id}/`),
  getVehicle360: (id) => api.get(`/vehicles/${id}/360/`),
  createVehicle: (data) => {
    const request = prepareImageUpload(data);
    return api.post('/vehicles/', request.data, request.config);
  },
  updateVehicle: (id, data) => {
    const request = prepareImageUpload(data);
    return api.put(`/vehicles/${id}/`, request.data, request.config);
  },
  deleteVehicle: (id) => api.delete(`/vehicles/${id}/`),
  getAvailableVehicles: () => api.get('/vehicles/available/'),
  updateVehicleStatus: (id, status, notes = '') => 
    api.patch(`/vehicles/${id}/status/`, { status, notes }),
  getVehicleHistory: (id) => api.get(`/vehicles/${id}/history/`),
  getVehiclesLifecycle: () => api.get('/vehicles/lifecycle/by-status/'),
  getVehicleLifecycleStats: () => api.get('/vehicles/lifecycle/statistics/'),
  getVehicleLifecycleTimeline: (vehicleId) => api.get(`/vehicles/${vehicleId}/lifecycle/timeline/`),
  moveVehicleLifecycle: (vehicleId, data) => api.post(`/vehicles/${vehicleId}/lifecycle/move/`, data),
  
  // Trailer APIs
  getTrailers: (params = {}) => api.get('/vehicles/trailers/', { params }),
  getTrailer: (id) => api.get(`/vehicles/trailers/${id}/`),
  createTrailer: (data) => {
    const request = prepareImageUpload(data);
    return api.post('/vehicles/trailers/', request.data, request.config);
  },
  updateTrailer: (id, data) => {
    const request = prepareImageUpload(data);
    return api.put(`/vehicles/trailers/${id}/`, request.data, request.config);
  },
  deleteTrailer: (id) => api.delete(`/vehicles/trailers/${id}/`),
  getAvailableTrailers: () => api.get('/vehicles/trailers/available/'),
  getTrailerAssignments: (params = {}) => api.get('/vehicles/trailer-assignments/', { params }),
  createTrailerAssignment: (data) => api.post('/vehicles/trailer-assignments/', data),
  releaseTrailerAssignment: (id) => api.post(`/vehicles/trailer-assignments/${id}/release/`),
};

// Traffic responsibility and driver ledger APIs
export const trafficAPI = {
  getDriverLedger: (params = {}) => api.get('/traffic/driver-ledger/', { params }),
  getOpenDriverLedger: (params = {}) => api.get('/traffic/driver-ledger/open/', { params }),
  settleDriverLedgerEntry: (id, data = {}) => api.post(`/traffic/driver-ledger/${id}/settle/`, data),
};

// Company APIs
export const companyAPI = {
  getCompanies: () => api.get('/companies/'),
  getCompany: (id) => api.get(`/companies/${id}/`),
  createCompany: (data) => {
    const request = prepareImageUpload(data);
    return api.post('/companies/', request.data, request.config);
  },
  updateCompany: (id, data) => {
    const request = prepareImageUpload(data);
    return api.put(`/companies/${id}/`, request.data, request.config);
  },
  deleteCompany: (id) => api.delete(`/companies/${id}/`),
  getRoutes: (companyId) => api.get(`/companies/${companyId}/routes/`),
  getAllRoutes: (params) => api.get('/companies/routes/', { params }),
  createRoute: (data) => api.post('/companies/routes/', data),
  updateRoute: (id, data) => api.put(`/companies/routes/${id}/`, data),
  deleteRoute: (id) => api.delete(`/companies/routes/${id}/`),
};

// Journey APIs
export const journeyAPI = {
  getJourneys: (params = {}) => api.get('/journeys/', { params }),
  getJourney: (id) => api.get(`/journeys/${id}/`),
  startJourney: (data) => api.post('/journeys/start/', data),
  endJourney: (id, data) => api.post(`/journeys/${id}/end/`, data),
  closeJourney: (id, data) => api.post(`/journeys/${id}/close/`, data),
  deleteJourney: (id) => api.delete(`/journeys/${id}/`),
  getJourneyTotals: (id) => api.get(`/journeys/${id}/totals/`),
  getJourneyReport: (id) => api.get(`/journeys/${id}/report/`),
  exportTripCard: (id, format) => api.get(`/journeys/${id}/export-card/`, { params: { format }, responseType: 'blob' }),
  printTripCard: (id) => api.post(`/journeys/${id}/print-card/`),
  returnTripCard: (id, notes) => 
    api.post(`/journeys/${id}/return-card/`, { driver_notes: notes }),
  assignResources: (id, data) => api.post(`/journeys/${id}/assign/`, data),
  getLegs: (journeyId) => api.get(`/journeys/${journeyId}/legs/`),
  createLeg: (journeyId, data) => api.post(`/journeys/${journeyId}/legs/`, data),
  recordLegExpenses: (journeyId, legId, data) =>
    api.post(`/journeys/${journeyId}/legs/${legId}/expenses/`, data),
  correctLeg: (journeyId, legId, data) =>
    api.post(`/journeys/${journeyId}/legs/${legId}/correct/`, data),
  getFuelTransactions: (journeyId) => api.get(`/journeys/${journeyId}/fuel-transactions/`),
  createFuelTransaction: (journeyId, data) => api.post(`/journeys/${journeyId}/fuel-transactions/`, data),
  getFuelStations: (params = {}) => api.get('/journeys/fuel-stations/', { params }),
  createFuelStation: (data) => api.post('/journeys/fuel-stations/', data),
  updateFuelStation: (id, data) => api.patch(`/journeys/fuel-stations/${id}/`, data),
  getFuelStationLedger: (params = {}) => api.get('/journeys/fuel-station-ledger/', { params }),
  getFuelStationPayments: (params = {}) => api.get('/journeys/fuel-station-payments/', { params }),
  createFuelStationPayment: (data) => api.post('/journeys/fuel-station-payments/', data),
  getFuelAccountingTransactions: (params = {}) => api.get('/journeys/fuel-accounting-transactions/', { params }),
  assignFuelTransactionStation: (id, station) => api.post(`/journeys/fuel-accounting-transactions/${id}/assign-station/`, { station }),
  getSettlement: (journeyId) => api.get(`/journeys/${journeyId}/settlement/`),
  approveSettlement: (journeyId, data = {}) => api.post(`/journeys/${journeyId}/settlement/`, data),
  updateLeg: (id, data) => api.put(`/journeys/legs/${id}/`, data),
  deleteLeg: (id) => api.delete(`/journeys/legs/${id}/`),
  getAdvances: (journeyId) => api.get(`/journeys/${journeyId}/advances/`),
  createAdvance: (journeyId, data) => api.post(`/journeys/${journeyId}/advances/`, data),
  getExpenses: (legId) => api.get(`/journeys/legs/${legId}/expenses/`),
  createExpense: (legId, data) => api.post(`/journeys/legs/${legId}/expenses/`, data),
};

// Central alerts APIs
export const alertAPI = {
  getDashboard: () => api.get('/alerts/dashboard/'),
  getActive: () => api.get('/alerts/alerts/active/'),
  markRead: (id) => api.post(`/alerts/alerts/${id}/mark_read/`),
  acknowledge: (id) => api.post(`/alerts/alerts/${id}/acknowledge/`),
};

// Maintenance APIs
export const maintenanceAPI = {
  getGarageTools: (params = {}) => api.get('/maintenance/garage-tools/', { params }),
  createGarageTool: (data) => api.post('/maintenance/garage-tools/', data),
  updateGarageTool: (id, data) => api.put(`/maintenance/garage-tools/${id}/`, data),
  deleteGarageTool: (id) => api.delete(`/maintenance/garage-tools/${id}/`),
  getServiceCenters: (params = {}) => api.get('/maintenance/service-centers/', { params }),
  createServiceCenter: (data) => api.post('/maintenance/service-centers/', data),
  getOilTypes: () => api.get('/maintenance/oil-types/'),
  createOilType: (data) => api.post('/maintenance/oil-types/', data),
  getOilChanges: () => api.get('/maintenance/oil-changes/'),
  createOilChange: (data) => api.post('/maintenance/oil-changes/', data),
  getMaintenance: (params = {}) => api.get('/maintenance/maintenance/', { params }),
  exportMaintenanceCard: (id, format) => api.get(`/maintenance/maintenance-cards/${id}/export/`, { params: { format }, responseType: 'blob' }),
  getMaintenanceCards: (params = {}) => api.get('/maintenance/maintenance-cards/', { params }),
  createMaintenance: (data) => api.post('/maintenance/maintenance/', data),
  getVehicleHistory: (vehicleId) => api.get(`/maintenance/vehicles/${vehicleId}/history/`),
  getOilConsumption: (params = {}) => api.get('/maintenance/oil-consumption/', { params }),
  getUpcomingOilChanges: () => api.get('/maintenance/upcoming-oil-changes/'),
  getMonthlyInspectionPlans: (params = {}) => api.get('/maintenance/monthly-inspection-plans/', { params }),
  updateMonthlyInspectionPlan: (id, data) => api.put(`/maintenance/monthly-inspection-plans/${id}/`, data),
  getMonthlyInspectionChecklist: () => api.get('/maintenance/monthly-inspection-plans/checklist/'),
  getMonthlyInspections: (params = {}) => api.get('/maintenance/monthly-inspections/', { params }),
  createMonthlyInspection: (data) => api.post('/maintenance/monthly-inspections/', data),

  // Maintenance workflow requests / orders
  getRequests: () => api.get('/maintenance/requests/'),
  createRequest: (data) => api.post('/maintenance/requests/', data),
  getOrders: () => api.get('/maintenance/orders/'),
  createOrder: (data) => api.post('/maintenance/orders/', data),
  updateOrder: (id, data) => api.patch(`/maintenance/orders/${id}/`, data),
  finishMaintenance: (id, data) => api.post(`/maintenance/maintenance/${id}/finish/`, data),

  // Maintenance spare parts usage
  getMaintenanceUsage: (params = {}) => api.get('/spare-parts/maintenance-usage/', { params }),
  createMaintenanceUsage: (data) => api.post('/spare-parts/maintenance-usage/', data),
  getMaterialRequests: (params = {}) => api.get('/spare-parts/material-requests/', { params }),
  createMaterialRequest: (data) => api.post('/spare-parts/material-requests/', data),
  submitMaterialRequest: (id) => api.post(`/spare-parts/material-requests/${id}/submit/`),
  approveMaterialRequest: (id) => api.post(`/spare-parts/material-requests/${id}/approve/`),
  issueMaterialRequest: (id, data = {}) => api.post(`/spare-parts/material-requests/${id}/issue/`, data),
  cancelMaterialRequest: (id) => api.post(`/spare-parts/material-requests/${id}/cancel/`),
  getRemovedParts: (params = {}) => api.get('/spare-parts/removed-parts/', { params }),
  inspectRemovedPart: (id, data) => api.post(`/spare-parts/removed-parts/${id}/inspect/`, data),
  getSpareParts: (params = {}) => api.get('/spare-parts/spare-parts/', { params }),
  getWarehouses: (params = {}) => api.get('/spare-parts/warehouses/', { params }),
};

// Reports APIs
export const reportAPI = {
  getReports: () => api.get('/reports/'),
  getJourneySummary: (params) => api.get('/reports/journey-summary/', { params }),
  getDriverPerformance: (params) => api.get('/reports/driver-performance/', { params }),
  getVehicleUsage: (params) => api.get('/reports/vehicle-usage/', { params }),
  getRouteFuelEfficiency: (params) => api.get('/reports/route-fuel-efficiency/', { params }),
  getVehicleMaintenanceCosts: (params) => api.get('/reports/vehicle-maintenance-costs/', { params }),
  getFinancial: (params) => api.get('/reports/financial/', { params }),
  getBranchCustody: (params) => api.get('/reports/branch-custody/', { params }),
  getControlCenter: () => api.get('/reports/control-center/'),
  getEntityOverview: (entityType, objectId) => api.get('/reports/entity-overview/', {
    params: { entity_type: entityType, object_id: objectId },
  }),
  getDashboardStats: () => api.get('/reports/dashboard/'),
  exportReport: (payload) => api.post('/reports/export/', payload, { responseType: 'blob' }),
};

// Spare Parts APIs
export const sparePartsAPI = {
  // Categories
  getCategories: (params = {}) => api.get('/spare-parts/categories/', { params }),
  createCategory: (data) => api.post('/spare-parts/categories/', data),
  updateCategory: (id, data) => api.put(`/spare-parts/categories/${id}/`, data),
  deleteCategory: (id) => api.delete(`/spare-parts/categories/${id}/`),

  // Suppliers
  getSuppliers: (params = {}) => api.get('/spare-parts/suppliers/', { params }),
  createSupplier: (data) => api.post('/spare-parts/suppliers/', data),
  updateSupplier: (id, data) => api.put(`/spare-parts/suppliers/${id}/`, data),
  deleteSupplier: (id) => api.delete(`/spare-parts/suppliers/${id}/`),

  // Warehouses
  getWarehouses: (params = {}) => api.get('/spare-parts/warehouses/', { params }),
  getWarehousesByBranch: (branchId) => api.get('/spare-parts/warehouses/', { params: { branch: branchId } }),
  createWarehouse: (data) => api.post('/spare-parts/warehouses/', data),
  updateWarehouse: (id, data) => api.put(`/spare-parts/warehouses/${id}/`, data),
  deleteWarehouse: (id) => api.delete(`/spare-parts/warehouses/${id}/`),

  // Spare Parts
  getSpareParts: (params = {}) => api.get('/spare-parts/spare-parts/', { params }),
  getSparePartsByCategory: (categoryId) => api.get('/spare-parts/spare-parts/', { params: { category: categoryId } }),
  getSparePartsBySupplier: (supplierId) => api.get('/spare-parts/spare-parts/', { params: { supplier: supplierId } }),
  createSparePart: (data) => api.post('/spare-parts/spare-parts/', data),
  updateSparePart: (id, data) => api.put(`/spare-parts/spare-parts/${id}/`, data),
  deleteSparePart: (id) => api.delete(`/spare-parts/spare-parts/${id}/`),

  // Warehouse Stock
  getWarehouseStock: (params = {}) => api.get('/spare-parts/warehouse-stock/', { params }),
  getStockMovements: (params = {}) => api.get('/spare-parts/stock-movements/', { params }),
  setOpeningBalance: (data) => api.post('/spare-parts/warehouse-stock/set_opening_balance/', data),
  setMinStockLevel: (id, data) => api.patch(`/spare-parts/warehouse-stock/${id}/set_min_stock_level/`, data),
  getStockTransfers: (params = {}) => api.get('/spare-parts/stock-transfers/', { params }),
  createStockTransfer: (data) => api.post('/spare-parts/stock-transfers/', data),
  approveStockTransfer: (id) => api.post(`/spare-parts/stock-transfers/${id}/approve/`),
  dispatchStockTransfer: (id) => api.post(`/spare-parts/stock-transfers/${id}/dispatch_stock/`),
  receiveStockTransfer: (id) => api.post(`/spare-parts/stock-transfers/${id}/receive/`),
  cancelStockTransfer: (id) => api.post(`/spare-parts/stock-transfers/${id}/cancel/`),
  getStocktakes: (params = {}) => api.get('/spare-parts/stocktakes/', { params }),
  createStocktake: (data) => api.post('/spare-parts/stocktakes/', data),
  approveStocktake: (id) => api.post(`/spare-parts/stocktakes/${id}/approve/`),
  cancelStocktake: (id) => api.post(`/spare-parts/stocktakes/${id}/cancel/`),
  getPartUnits: (params = {}) => api.get('/spare-parts/part-units/', { params }),
  installPartUnit: (id, data) => api.post(`/spare-parts/part-units/${id}/install/`, data),
  getPartRepairOrders: (params = {}) => api.get('/spare-parts/part-repair-orders/', { params }),
  createPartRepairOrder: (data) => api.post('/spare-parts/part-repair-orders/', data),
  completePartRepairOrder: (id, data) => api.post(`/spare-parts/part-repair-orders/${id}/complete/`, data),
  getWarehouseStockByWarehouse: (warehouseId) => 
    api.get('/spare-parts/warehouse-stock/by_warehouse/', { params: { warehouse_id: warehouseId } }),
  getLowStockItems: (params = {}) => api.get('/spare-parts/warehouse-stock/low_stock/', { params }),

  // Removed parts and garage scrap
  getRemovedParts: (params = {}) => api.get('/spare-parts/removed-parts/', { params }),

  // Purchase Invoices
  getPurchaseInvoices: (params = {}) => api.get('/spare-parts/purchase-invoices/', { params }),
  getPurchaseInvoice: (id) => api.get(`/spare-parts/purchase-invoices/${id}/`),
  getPendingInvoices: () => api.get('/spare-parts/purchase-invoices/', { params: { status: 'pending' } }),
  getPurchaseBackorders: (params = {}) => api.get('/spare-parts/purchase-backorders/', { params }),
  createPurchaseInvoice: (data) => api.post('/spare-parts/purchase-invoices/', data),
  updatePurchaseInvoice: (id, data) => api.put(`/spare-parts/purchase-invoices/${id}/`, data),
  deletePurchaseInvoice: (id) => api.delete(`/spare-parts/purchase-invoices/${id}/`),
  markInvoiceAsReceived: (id) => api.post(`/spare-parts/purchase-invoices/${id}/mark_received/`),
  getPurchaseOrders: (params = {}) => api.get('/spare-parts/purchase-orders/', { params }),
  getSupplierPayments: (params = {}) => api.get('/spare-parts/supplier-payments/', { params }),
  createSupplierPayment: (data) => api.post('/spare-parts/supplier-payments/', data),
  getSupplierInstallments: (params = {}) => api.get('/spare-parts/supplier-installments/', { params }),
  createPurchaseOrder: (data) => api.post('/spare-parts/purchase-orders/', data),
  approvePurchaseOrder: (id) => api.post(`/spare-parts/purchase-orders/${id}/approve/`),
  getGoodsReceipts: (params = {}) => api.get('/spare-parts/goods-receipts/', { params }),
  createGoodsReceipt: (data) => api.post('/spare-parts/goods-receipts/', data),

  // Maintenance Usage
  getMaintenanceUsage: (params = {}) => api.get('/spare-parts/maintenance-usage/', { params }),
  createMaintenanceUsage: (data) => api.post('/spare-parts/maintenance-usage/', data),
  deleteMaintenanceUsage: (id) => api.delete(`/spare-parts/maintenance-usage/${id}/`),

  // Stock Alerts
  getStockAlerts: () => api.get('/spare-parts/stock-alerts/'),
  getActiveAlerts: () => api.get('/spare-parts/stock-alerts/active_alerts/'),
  getCriticalAlerts: () => api.get('/spare-parts/stock-alerts/critical_alerts/'),
  acknowledgeAlert: (id) => api.post(`/spare-parts/stock-alerts/${id}/acknowledge/`),
};

// Driver Accounting APIs
export const accountingAPI = {
  getAccountingList: (month) => api.get('/auth/accounting/', { params: { month } }),
  getAccountingDetail: (driverId, month) =>
    api.get(`/auth/accounting/${driverId}/`, { params: { month } }),
  getAccountingHistory: (driverId, status) =>
    api.get(`/auth/accounting/${driverId}/history/`, { params: { status } }),
  markAccountingPaid: (accountingId, data) =>
    api.patch(`/auth/accounting/${accountingId}/paid/`, data),
  updateAccountingDeductions: (accountingId, data) => 
    api.patch(`/auth/accounting/${accountingId}/deductions/`, data),
};

export const advanceAPI = {
  getAdvances: () => api.get('/journeys/advances/'),
  createAdvance: (data) => api.post('/journeys/advances/', data),
  decideAdvance: (id, decision, branch) =>
    api.post(`/journeys/advances/${id}/decision/`, { decision, ...(branch ? { branch } : {}) }),
};

// Settings APIs (System & Oil Management)
export const settingsAPI = {
  // System Settings
  getSystemSettings: () => api.get('/settings/system-settings/1/'),
  updateSystemSettings: (data) => api.patch('/settings/system-settings/1/', data),
  
  // Oil Types
  getOilTypes: () => api.get('/settings/oil-types/'),
  getOilType: (id) => api.get(`/settings/oil-types/${id}/`),
  createOilType: (data) => api.post('/settings/oil-types/', data),
  updateOilType: (id, data) => api.patch(`/settings/oil-types/${id}/`, data),
  deleteOilType: (id) => api.delete(`/settings/oil-types/${id}/`),
  
  // Vehicle Oil Levels
  getVehicleOilLevels: (params = {}) => api.get('/settings/vehicle-oil-levels/', { params }),
  getOilTopUps: (params = {}) => api.get('/settings/oil-top-ups/', { params }),
  createOilTopUp: (data) => api.post('/settings/oil-top-ups/', data),
  getVehicleOilLevel: (id) => api.get(`/settings/vehicle-oil-levels/${id}/`),
  createVehicleOilLevel: (data) => api.post('/settings/vehicle-oil-levels/', data),
  updateVehicleOilLevel: (id, data) => api.patch(`/settings/vehicle-oil-levels/${id}/`, data),
  deleteVehicleOilLevel: (id) => api.delete(`/settings/vehicle-oil-levels/${id}/`),
  
  // Oil Alerts
  getOilAlerts: () => api.get('/settings/oil-alerts/'),
  refillOilForVehicle: (vehicleId, data) =>
    api.post(`/settings/refill-oil/${vehicleId}/`, data),
  refillOil: (vehicleId, oilTypeId, data) => 
    api.post(`/settings/refill-oil/${vehicleId}/${oilTypeId}/`, data),
};

export default api;
