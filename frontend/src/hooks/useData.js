import { useState, useEffect, useCallback } from 'react';
import { message } from 'antd';

/**
 * Custom hook for fetching data with error handling, loading states, and retries
 * @param {Function} fetchFunction - Async function to fetch data
 * @param {Array} dependencies - Dependency array to trigger refetch
 * @param {Object} options - Additional options
 * @param {number} options.retries - Number of retries on failure (default: 2)
 * @param {number} options.retryDelay - Delay between retries in ms (default: 1000)
 * @param {boolean} options.showError - Show error message (default: true)
 * @returns {Object} - {data, loading, error, refetch}
 */
export const useData = (fetchFunction, dependencies = [], options = {}) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [retryCount, setRetryCount] = useState(0);

  const {
    retries = 2,
    retryDelay = 1000,
    showError = true,
  } = options;

  const fetchData = useCallback(async () => {
    if (!fetchFunction) return;

    setLoading(true);
    setError(null);

    try {
      const result = await fetchFunction();
      setData(result.data);
      setError(null);
      setRetryCount(0);
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 
                          err.response?.data?.error || 
                          err.message || 
                          'حدث خطأ في جلب البيانات';
      
      setError(err);

      if (retryCount < retries) {
        setTimeout(() => {
          setRetryCount(prev => prev + 1);
        }, retryDelay);
      } else {
        if (showError) {
          message.error(errorMessage);
        }
      }
    } finally {
      setLoading(false);
    }
  }, [fetchFunction, retryCount, retries, retryDelay, showError]);

  useEffect(() => {
    fetchData();
  }, [fetchData, ...dependencies]);

  const refetch = useCallback(() => {
    setRetryCount(0);
    fetchData();
  }, [fetchData]);

  return { data, loading, error, refetch };
};

/**
 * Hook for handling create/update operations
 * @param {Function} apiFunction - API function to call
 * @param {Function} onSuccess - Callback on success
 * @param {Function} onError - Callback on error
 * @returns {Object} - {execute, loading, error}
 */
export const useMutate = (apiFunction, onSuccess, onError) => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const execute = useCallback(async (data) => {
    setLoading(true);
    setError(null);

    try {
      const result = await apiFunction(data);
      message.success('تم العملية بنجاح');
      if (onSuccess) onSuccess(result.data);
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 
                          err.response?.data?.error || 
                          err.message || 
                          'حدث خطأ';
      setError(err);
      message.error(errorMessage);
      if (onError) onError(err);
    } finally {
      setLoading(false);
    }
  }, [apiFunction, onSuccess, onError]);

  return { execute, loading, error };
};

export default useData;
