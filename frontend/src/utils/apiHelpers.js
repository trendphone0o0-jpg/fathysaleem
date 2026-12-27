/**
 * API Utilities and Helpers
 * Provides centralized error handling, request management, and data transformation
 */

/**
 * Extract error message from API response
 * @param {Error} error - Axios error object
 * @returns {string} - User-friendly error message
 */
export const getErrorMessage = (error) => {
  if (error.response?.data?.detail) {
    return error.response.data.detail;
  }
  
  if (error.response?.data?.error) {
    return error.response.data.error;
  }
  
  if (error.response?.data?.non_field_errors?.[0]) {
    return error.response.data.non_field_errors[0];
  }
  
  if (typeof error.response?.data === 'string') {
    return error.response.data;
  }
  
  if (error.message) {
    return error.message;
  }
  
  return 'حدث خطأ غير متوقع';
};

/**
 * Extract field errors from API response
 * @param {Error} error - Axios error object
 * @returns {Object} - Field errors
 */
export const getFieldErrors = (error) => {
  const fieldErrors = {};
  
  if (error.response?.data && typeof error.response.data === 'object') {
    Object.keys(error.response.data).forEach(key => {
      const value = error.response.data[key];
      if (Array.isArray(value)) {
        fieldErrors[key] = value[0];
      } else if (typeof value === 'string') {
        fieldErrors[key] = value;
      }
    });
  }
  
  return fieldErrors;
};

/**
 * Safe data extraction from API response
 * @param {Object} response - API response object
 * @param {string} dataPath - Path to data (e.g., 'results' or 'data')
 * @returns {Array|Object} - Extracted data
 */
export const extractResponseData = (response, dataPath = 'results') => {
  if (!response?.data) {
    return [];
  }
  
  if (dataPath && response.data[dataPath]) {
    return response.data[dataPath];
  }
  
  if (Array.isArray(response.data)) {
    return response.data;
  }
  
  return response.data;
};

/**
 * Handle pagination parameters
 * @param {number} page - Current page
 * @param {number} pageSize - Items per page
 * @returns {Object} - Pagination params for API
 */
export const getPaginationParams = (page = 1, pageSize = 20) => {
  return {
    page,
    page_size: pageSize,
    limit: pageSize,
    offset: (page - 1) * pageSize,
  };
};

/**
 * Format filter parameters for API requests
 * @param {Object} filters - Filter object
 * @returns {Object} - Formatted filter params
 */
export const formatFilterParams = (filters) => {
  const params = {};
  
  if (filters && typeof filters === 'object') {
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== null && value !== undefined && value !== '') {
        params[key] = value;
      }
    });
  }
  
  return params;
};

/**
 * Combine pagination and filter parameters
 * @param {number} page - Page number
 * @param {number} pageSize - Page size
 * @param {Object} filters - Filter object
 * @returns {Object} - Combined params
 */
export const getCombinedParams = (page = 1, pageSize = 20, filters = {}) => {
  return {
    ...getPaginationParams(page, pageSize),
    ...formatFilterParams(filters),
  };
};

/**
 * Format date for API requests
 * @param {Date|string} date - Date object or string
 * @returns {string} - Formatted date (YYYY-MM-DD)
 */
export const formatDateForAPI = (date) => {
  if (!date) return null;
  
  const d = new Date(date);
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  
  return `${d.getFullYear()}-${month}-${day}`;
};

/**
 * Check if request should retry
 * @param {Error} error - Axios error object
 * @returns {boolean} - Whether to retry
 */
export const shouldRetry = (error) => {
  if (!error.response) {
    return true; // Network error, retry
  }
  
  const status = error.response.status;
  // Retry on server errors and timeout, but not on 4xx errors
  return status >= 500 || status === 408 || status === 429;
};

/**
 * Calculate exponential backoff delay
 * @param {number} retryCount - Current retry count
 * @returns {number} - Delay in milliseconds
 */
export const getBackoffDelay = (retryCount) => {
  return Math.min(1000 * Math.pow(2, retryCount) + Math.random() * 1000, 10000);
};

/**
 * Transform data for table display
 * @param {Array} data - Array of records
 * @param {string} idField - Field name for record key
 * @returns {Array} - Data with key property
 */
export const formatTableData = (data, idField = 'id') => {
  if (!Array.isArray(data)) {
    return [];
  }
  
  return data.map(item => ({
    ...item,
    key: item[idField] || item.id,
  }));
};

/**
 * Build query string from params
 * @param {Object} params - Parameter object
 * @returns {string} - Query string
 */
export const buildQueryString = (params) => {
  const query = new URLSearchParams();
  
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== '') {
      query.append(key, value);
    }
  });
  
  const queryString = query.toString();
  return queryString ? `?${queryString}` : '';
};

export default {
  getErrorMessage,
  getFieldErrors,
  extractResponseData,
  getPaginationParams,
  formatFilterParams,
  getCombinedParams,
  formatDateForAPI,
  shouldRetry,
  getBackoffDelay,
  formatTableData,
  buildQueryString,
};
