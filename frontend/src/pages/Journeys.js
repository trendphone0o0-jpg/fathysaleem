import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import Modal from '../components/AppModal';
import {
   Table,
   Button,
   Space,
   Form,
   Input,
   Select,
   DatePicker,
   Card,
   Tag,
   message,
   Row,
   Col,
   Statistic,
   Descriptions,
   Tabs,
   Spin,
   Alert,
   Radio,
   InputNumber,
  Steps,
} from 'antd';
import {
  PlusOutlined,
  EyeOutlined,
  PrinterOutlined,
  ReloadOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  UsergroupAddOutlined,
} from '@ant-design/icons';
import { journeyAPI, vehicleAPI, authAPI, branchAPI, companyAPI, maintenanceAPI, sparePartsAPI, reportAPI } from '../services/api';
import TripCardPreview from '../components/TripCardPreview';
import JourneyLegForm from '../components/JourneyLegForm';
import moment from 'moment';

const { Option } = Select;
const { TabPane } = Tabs;

const getDriverStatusText = (status) => ({
  available: 'متاح',
  on_journey: 'في مشوار',
  leave: 'إجازة',
  sick_leave: 'إجازة مرضية',
}[status] || status);

const areLegExpensesRecorded = (legs) =>
  Array.isArray(legs) && legs.length > 0 && legs.every((leg) => leg.expenses_recorded);

const getLegExpensesTotal = (legs = []) =>
  legs.reduce((total, leg) => total + Number(leg.expenses || 0), 0);

const Journeys = ({ user }) => {
  const [journeys, setJourneys] = useState([]);
  const [loading, setLoading] = useState(false);
  const [initialDataLoading, setInitialDataLoading] = useState(true);
  const [modalVisible, setModalVisible] = useState(false);
  const [startStep, setStartStep] = useState(0);
  const [startedJourney, setStartedJourney] = useState(null);
  const [detailModalVisible, setDetailModalVisible] = useState(false);
  const [reportModalVisible, setReportModalVisible] = useState(false);
  const [endJourneyModalVisible, setEndJourneyModalVisible] = useState(false);
  const [assignModalVisible, setAssignModalVisible] = useState(false);
  const [journeyTotals, setJourneyTotals] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [selectedJourney, setSelectedJourney] = useState(null);
  const [form] = Form.useForm();
  const [assignForm] = Form.useForm();
  const [endForm] = Form.useForm();
  const [legExpensesForm] = Form.useForm();
  const [closeForm] = Form.useForm();
  const [availableDrivers, setAvailableDrivers] = useState([]);
  const [availableVehicles, setAvailableVehicles] = useState([]);
  const [branches, setBranches] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [availableTrailers, setAvailableTrailers] = useState([]);
  const [selectedCompany, setSelectedCompany] = useState(null);
  const [tripType, setTripType] = useState('company');
  const salaryType = Form.useWatch('salary_type', form) || 'ton';
  const [startRouteSelected, setStartRouteSelected] = useState(false);
  const [maintenanceHistory, setMaintenanceHistory] = useState([]);
  const [spareParts, setSpareParts] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [maintenanceUsages, setMaintenanceUsages] = useState([]);
  const [usageModalVisible, setUsageModalVisible] = useState(false);
  const [selectedMaintenance, setSelectedMaintenance] = useState(null);
  const [usageForm] = Form.useForm();
  const [activeTab, setActiveTab] = useState('active');
  const [showAddLegForm, setShowAddLegForm] = useState(false);
  const [legExpensesModalVisible, setLegExpensesModalVisible] = useState(false);
  const [selectedLegForExpenses, setSelectedLegForExpenses] = useState(null);
  const [savingLegExpenses, setSavingLegExpenses] = useState(false);
  const [legForm] = Form.useForm();
  const [legCorrectionModalVisible, setLegCorrectionModalVisible] = useState(false);
  const [selectedLegForCorrection, setSelectedLegForCorrection] = useState(null);
  const [legCorrectionForm] = Form.useForm();
  const [vehicleStatusEnd, setVehicleStatusEnd] = useState(null);
  const [vehicleStatusClose, setVehicleStatusClose] = useState(null);
  const [legCompanies, setLegCompanies] = useState([]);
  const [legRoutes, setLegRoutes] = useState([]);
  const [tripCardPreviewVisible, setTripCardPreviewVisible] = useState(false);
  const [printCardLoading, setPrintCardLoading] = useState(false);
  const [advanceFormVisible, setAdvanceFormVisible] = useState(false);
  const [advanceForm] = Form.useForm();
  const [settlement, setSettlement] = useState(null);
  const [custodyOverview, setCustodyOverview] = useState(null);
  const [fuelForm] = Form.useForm();
  const [fuelFormVisible, setFuelFormVisible] = useState(false);
  const [fuelStations, setFuelStations] = useState([]);
  const [fuelStationsLoading, setFuelStationsLoading] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  useEffect(() => {
    if (searchParams.get('action') === 'start') {
      setModalVisible(true);
      const requestedTripType = searchParams.get('trip_type');
      if (requestedTripType === 'private') {
        setTripType('private');
        form.setFieldsValue({ trip_type: 'private' });
      }
      setSearchParams({}, { replace: true });
    }
  }, [form, searchParams, setSearchParams]);

  const resetStartJourney = useCallback(() => {
    setModalVisible(false);
    setStartStep(0);
    form.resetFields();
    setTripType('company');
    setSelectedCompany(null);
    setRoutes([]);
    setStartRouteSelected(false);
  }, [form]);

  const goToNextStartStep = useCallback(async () => {
    const fieldsByStep = [
      ['branch'],
      ['driver', 'vehicle', 'start_date'],
      tripType === 'company'
        ? ['trip_type', 'company', 'route', 'salary_type', 'from_location', 'to_location', 'distance_km']
        : ['trip_type', 'from_location', 'to_location', 'distance_km', 'salary', 'salary_type', 'cargo_type', 'loading_location'],
    ];

    try {
      await form.validateFields(fieldsByStep[startStep] || []);
      setStartStep((step) => Math.min(step + 1, 3));
    } catch (error) {
      // Ant Design displays the field-level validation messages.
    }
  }, [form, startStep, tripType]);

  // Fetch journeys based on active tab
  const fetchJourneys = useCallback(async () => {
    setLoading(true);
    try {
      const params = activeTab === 'active' ? { status: 'on_way' } : {};
      const response = await journeyAPI.getJourneys(params);
      setJourneys(response.data.results || response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب الرحلات';
      message.error(errorMsg);
      console.error('Error fetching journeys:', error);
    } finally {
      setLoading(false);
    }
  }, [activeTab]);

  const handleAddFuelTransaction = useCallback(async (values) => {
    if (!selectedJourney?.id) return;
    try {
      await journeyAPI.createFuelTransaction(selectedJourney.id, {
        ...values,
        station_name: fuelStations.find((station) => station.id === values.station)?.name || '',
        leg: values.leg || null,
        liters: Number(values.liters),
        total: Number(values.total),
        amount_paid_at_purchase: values.amount_paid_at_purchase === undefined
          ? undefined
          : Number(values.amount_paid_at_purchase),
        funding_source: values.funding_source || 'company',
        payment_date: values.payment_date ? values.payment_date.format('YYYY-MM-DD') : moment().format('YYYY-MM-DD'),
      });
      message.success('تم تسجيل معاملة السولار بنجاح');
      fuelForm.resetFields();
      setFuelFormVisible(false);
      const response = await journeyAPI.getJourney(selectedJourney.id);
      setSelectedJourney(response.data);
      const settlementResponse = await journeyAPI.getSettlement(selectedJourney.id);
      setSettlement(settlementResponse.data);
      fetchJourneys();
    } catch (error) {
      const data = error.response?.data || {};
      const errorMessage = Object.values(data).flat?.()[0] || data.detail || 'فشل في تسجيل السولار';
      message.error(String(errorMessage));
    }
  }, [selectedJourney, fuelForm, fetchJourneys, fuelStations]);

  const toggleFuelForm = useCallback(async () => {
    if (fuelFormVisible) {
      setFuelFormVisible(false);
      return;
    }

    setFuelFormVisible(true);
    setFuelStationsLoading(true);
    try {
      const stations = [];
      let page = 1;
      while (true) {
        const response = await journeyAPI.getFuelStations({ active: 'true', page });
        const data = response.data;
        stations.push(...(Array.isArray(data) ? data : data.results || []));
        if (Array.isArray(data) || !data.next) break;
        page += 1;
      }
      setFuelStations(stations);
      if (stations.length === 0) {
        message.info('لا توجد محطات وقود نشطة. أضف محطة من صفحة محاسبة الوقود أولاً.');
      }
    } catch (error) {
      const errorMessage = error.response?.data?.detail || 'تعذر تحميل محطات الوقود المسجلة';
      message.error(errorMessage);
      setFuelFormVisible(false);
    } finally {
      setFuelStationsLoading(false);
    }
  }, [fuelFormVisible]);

  // Fetch initial data for dropdowns and filters
  const fetchInitialData = useCallback(async () => {
    setInitialDataLoading(true);
    try {
      const [driversRes, vehiclesRes, branchesRes, companiesRes, trailersRes] = await Promise.all([
        authAPI.getDrivers(),
        vehicleAPI.getAvailableVehicles(),
        branchAPI.getBranches(),
        companyAPI.getCompanies(),
        vehicleAPI.getAvailableTrailers(),
      ]);
      
      setAvailableDrivers(driversRes.data.results || driversRes.data);
      setAvailableVehicles(vehiclesRes.data.results || vehiclesRes.data);
      setBranches(branchesRes.data.results || branchesRes.data);
      setCompanies(companiesRes.data.results || companiesRes.data);
      setAvailableTrailers(trailersRes.data.results || trailersRes.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب البيانات الأولية';
      message.error(errorMsg);
      console.error('Failed to fetch initial data:', error);
    } finally {
      setInitialDataLoading(false);
    }
  }, []);

  const refreshBranches = useCallback(async () => {
    try {
      const response = await branchAPI.getBranches();
      setBranches(response.data.results || response.data);
    } catch (error) {
      console.error('Failed to refresh branch custody balances:', error);
    }
  }, []);

  const refreshAssignOptions = useCallback(async () => {
    try {
      const [driversRes, trailersRes] = await Promise.all([
        authAPI.getDrivers(),
        vehicleAPI.getAvailableTrailers(),
      ]);
      setAvailableDrivers(driversRes.data.results || driversRes.data);
      setAvailableTrailers(trailersRes.data.results || trailersRes.data);
    } catch (error) {
      console.error('Error refreshing assign options:', error);
    }
  }, []);

  const assignDriverOptions = useMemo(() => {
    const merged = [...availableDrivers];
    const ids = new Set(merged.map((driver) => Number(driver.user?.id)));
    const selectedDriverId = Number(selectedJourney?.driver || 0);
    const selectedAssistantId = Number(selectedJourney?.assistant_driver || 0);

    if (selectedJourney?.driver && !ids.has(selectedDriverId)) {
      merged.push({
        id: selectedDriverId,
        user: { id: selectedDriverId, username: selectedJourney.driver_name || `Driver ${selectedDriverId}` },
        status: 'assigned',
      });
    }

    if (selectedJourney?.assistant_driver && !ids.has(selectedAssistantId)) {
      merged.push({
        id: selectedAssistantId,
        user: { id: selectedAssistantId, username: selectedJourney.assistant_driver_name || `Assistant ${selectedAssistantId}` },
        status: 'assigned',
      });
    }

    return merged;
  }, [availableDrivers, selectedJourney]);

  const assignTrailerOptions = useMemo(() => {
    const merged = [...availableTrailers];
    const ids = new Set(merged.map((trailer) => Number(trailer.id)));
    const selectedTrailerId = Number(selectedJourney?.trailer || 0);

    if (selectedJourney?.trailer && !ids.has(selectedTrailerId)) {
      merged.push({
        id: selectedTrailerId,
        plate_number: `مقطورة ${selectedTrailerId}`,
        trailer_type: 'مخصصة',
      });
    }

    return merged;
  }, [availableTrailers, selectedJourney]);

  useEffect(() => {
    if (assignModalVisible) {
      refreshAssignOptions();
    }
  }, [assignModalVisible, refreshAssignOptions]);

  // Load data on component mount and when active tab changes
  useEffect(() => {
    fetchJourneys();
  }, [activeTab, fetchJourneys]);

  // Load initial data once on mount
  useEffect(() => {
    fetchInitialData();
  }, []);

  // Reset end form when modal opens
  useEffect(() => {
    if (endJourneyModalVisible) {
      endForm.resetFields();
      setVehicleStatusEnd(null);
    }
  }, [endJourneyModalVisible, endForm]);

  // Reload vehicles when modal opens
  useEffect(() => {
    if (modalVisible) {
      // Reload available vehicles when modal is about to show
      vehicleAPI.getAvailableVehicles()
        .then(response => {
          setAvailableVehicles(response.data.results || response.data);
          console.log('✅ تم تحميل المركبات المتاحة:', response.data.results || response.data);
        })
        .catch(error => {
          console.error('Error loading vehicles:', error);
          message.warning('فشل في تحديث قائمة المركبات');
        });
    }
  }, [modalVisible]);

  // Handle company change and fetch routes
  const handleCompanyChange = useCallback(async (companyId) => {
    setSelectedCompany(companyId);
    setStartRouteSelected(false);
    form.setFieldsValue({ route: undefined, from_location: '', to_location: '', distance_km: '', salary: '', nollon: 0 });
    if (companyId) {
      try {
        const response = await companyAPI.getRoutes(companyId);
        const routesData = Array.isArray(response.data) ? response.data : (response.data.results || response.data);
        setRoutes(routesData);
        console.log('Routes loaded:', routesData);
      } catch (error) {
        const errorMsg = error.response?.data?.detail || 'فشل في جلب الخطوط';
        message.error(errorMsg);
        console.error('Failed to fetch routes:', error);
        setRoutes([]);
      }
    } else {
      setRoutes([]);
    }
  }, [form]);

  const handleStartRouteChange = useCallback((routeId) => {
    if (routeId && routes.length > 0) {
      const selectedRoute = routes.find(r => Number(r.id) === Number(routeId));
      if (selectedRoute) {
        const salaryMap = {
          ton: selectedRoute.salary_per_ton,
          pallet_24: selectedRoute.salary_24_pallet,
          pallet_26: selectedRoute.salary_26_pallet,
          pallet_28: selectedRoute.salary_28_pallet,
        };
        form.setFieldsValue({
          from_location: selectedRoute.from_location,
          to_location: selectedRoute.to_location,
          distance_km: selectedRoute.distance_km,
          salary: salaryMap[salaryType] ?? selectedRoute.salary_per_ton ?? selectedRoute.fixed_salary,
          nollon: selectedRoute.nollon || 0,
        });
        setStartRouteSelected(true);
        return;
      }
    }
    setStartRouteSelected(false);
    form.setFieldsValue({ from_location: '', to_location: '', distance_km: '', salary: '', nollon: 0 });
  }, [form, routes, salaryType]);

  const handleStartSalaryTypeChange = useCallback((value) => {
    const routeId = form.getFieldValue('route');
    const selectedRoute = routes.find((route) => Number(route.id) === Number(routeId));
    if (!selectedRoute) return;
    const salaryMap = {
      ton: selectedRoute.salary_per_ton,
      pallet_24: selectedRoute.salary_24_pallet,
      pallet_26: selectedRoute.salary_26_pallet,
      pallet_28: selectedRoute.salary_28_pallet,
    };
    form.setFieldsValue({ salary: salaryMap[value] ?? selectedRoute.salary_per_ton ?? selectedRoute.fixed_salary });
  }, [form, routes]);

  const handleStartJourney = useCallback(async (values) => {
    try {
      // Prepare data for submission
      const submitData = {
        driver: values.driver,
        vehicle: values.vehicle,
        branch: values.branch,
        company: values.trip_type === 'company' ? values.company : null,
        route: values.trip_type === 'company' ? values.route : null,
        start_date: values.start_date ? values.start_date.format('YYYY-MM-DD') : null,
        from_location: values.from_location || null,
        to_location: values.to_location || null,
        cargo_type: values.trip_type === 'private' ? values.cargo_type : '',
        loading_location: values.trip_type === 'private' ? values.loading_location : '',
        distance_km: values.distance_km ? Number(values.distance_km) : null,
        trailer: values.trailer,
        advance: values.advance ? Number(values.advance) : null,
        trip_type: values.trip_type,
        salary_type: values.salary_type || 'ton',
        nollon: values.nollon ? Number(values.nollon) : 0,
      };

      const response = await journeyAPI.startJourney(submitData);
      setStartedJourney(response.data);
      message.success('تم بدء الجولة بنجاح ✅');
      setModalVisible(false);
      form.resetFields();
      setSelectedCompany(null);
      setRoutes([]);
      setStartStep(0);
      refreshBranches();
      fetchJourneys();
    } catch (error) {
      console.error('Error starting journey:', error);
      
      // Extract error message from various formats
      let errorMessage = 'فشل في بدء الجولة';
      const data = error.response?.data;
      
      if (data) {
        // Try to get error from different response formats
        if (data.error) {
          errorMessage = String(data.error)
            .replace(/^\[ErrorDetail\(string='/, '')
            .replace(/', code='[^']*'\)\]$/, '');
        } else if (data.detail) {
          errorMessage = data.detail;
        } else if (data.non_field_errors && Array.isArray(data.non_field_errors)) {
          errorMessage = data.non_field_errors[0];
        } else if (typeof data === 'object') {
          // Try to find any error-like field
          for (const key in data) {
            if (Array.isArray(data[key]) && data[key].length > 0) {
              errorMessage = data[key][0];
              break;
            } else if (typeof data[key] === 'string') {
              errorMessage = data[key];
              break;
            }
          }
        }
      }
      
      message.error(errorMessage);
    }
  }, [form, fetchJourneys, refreshBranches]);

  const submitStartJourney = useCallback(async () => {
    try {
      await form.validateFields(startStep === 3 ? ['nollon'] : []);
      await handleStartJourney(form.getFieldsValue(true));
    } catch (error) {
      // Keep validation feedback attached to the current Wizard step.
    }
  }, [form, handleStartJourney, startStep]);

const handleEndJourney = useCallback(async (values) => {
     if (!selectedJourney?.id) {
       message.error('لا توجد جولة محددة');
       return;
     }
     if (!areLegExpensesRecorded(selectedJourney.legs)) {
       message.error('سجّل المصروفات لكل الرحلات، بما فيها الرحلة الأساسية، قبل الإنهاء');
       return;
     }
     try {
         await journeyAPI.endJourney(selectedJourney.id, {
           ...values,
           close_date: values.close_date ? values.close_date.format('YYYY-MM-DD') : null,
         });
       message.success('تم إنهاء الجولة بنجاح');
       setDetailModalVisible(false);
       setSelectedJourney(null);
       endForm.resetFields();
       fetchJourneys();
     } catch (error) {
       console.error('Error ending journey:', error);
       const validationErrors = error.response?.data;
       const errorMsg = error.response?.data?.detail
         || (validationErrors && Object.entries(validationErrors)
           .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
           .join(' | '))
         || error.message
         || 'فشل في إنهاء الجولة';
       message.error(errorMsg);
     }
   }, [selectedJourney, endForm, fetchJourneys]);

  const openLegExpensesModal = (leg) => {
    setSelectedLegForExpenses(leg);
    legExpensesForm.setFieldsValue({
      amount: Number(leg.expenses || 0) - Number(leg.scale_expenses || 0),
      scale_expenses: Number(leg.scale_expenses || 0),
    });
    setLegExpensesModalVisible(true);
  };

  const handleRecordLegExpenses = async () => {
    if (!selectedJourney?.id || !selectedLegForExpenses) return;
    try {
      const values = await legExpensesForm.validateFields();
      setSavingLegExpenses(true);
      const response = await journeyAPI.recordLegExpenses(
        selectedJourney.id,
        selectedLegForExpenses.id,
        values
      );
      setSelectedJourney((currentJourney) => {
        if (!currentJourney) return currentJourney;
        const legs = currentJourney.legs.map((leg) =>
          leg.id === response.data.id ? response.data : leg
        );
        const totalExpenses = getLegExpensesTotal(legs);
        const totalCustody = Number(currentJourney.total_custody || 0);
        return {
          ...currentJourney,
          legs,
          total_expenses: totalExpenses,
          total_advance_remaining: Math.max(0, totalCustody - totalExpenses),
          custody_refund: Math.max(0, totalExpenses - totalCustody),
        };
      });
      setLegExpensesModalVisible(false);
      setSelectedLegForExpenses(null);
      message.success('تم تسجيل مصروفات الرحلة');
    } catch (error) {
      if (error.errorFields) return;
      console.error('Error recording leg expenses:', error);
      const responseData = error.response?.data;
      const errorMessage = responseData && typeof responseData === 'object'
        ? Object.values(responseData).flat().join('، ')
        : error.message;
      message.error(errorMessage || 'تعذر تسجيل مصروفات الرحلة');
    } finally {
      setSavingLegExpenses(false);
    }
  };

   const handleCloseJourney = useCallback(async (values) => {
     if (!selectedJourney?.id) {
       message.error('لا توجد جولة محددة');
       return;
     }
     try {
       await journeyAPI.closeJourney(selectedJourney.id, {
         ...values,
         close_date: values.close_date ? values.close_date.format('YYYY-MM-DD') : null,
       });
       message.success('تم إغلاق الجولة نهائياً');
       setDetailModalVisible(false);
       setSelectedJourney(null);
       closeForm.resetFields();
       fetchJourneys();
     } catch (error) {
       console.error('Error closing journey:', error);
       const errorMsg = error.response?.data?.detail || error.message || 'فشل في إغلاق الجولة';
       message.error(errorMsg);
     }
   }, [selectedJourney, closeForm, fetchJourneys]);

  const handleAssignResources = useCallback(async (values) => {
    if (!selectedJourney?.id) {
      message.error('لا توجد جولة محددة');
      return;
    }

    try {
      const submitData = {
        driver: values.driver,
        trailer: values.trailer || null,
      };
      await journeyAPI.assignResources(selectedJourney.id, submitData);
      message.success('تم تعيين الموارد بنجاح');
      setAssignModalVisible(false);
      assignForm.resetFields();
      fetchJourneys();
      if (selectedJourney) {
        const response = await journeyAPI.getJourney(selectedJourney.id);
        setSelectedJourney(response.data);
      }
    } catch (error) {
      console.error('Error assigning resources:', error);
      let errorMsg = error.response?.data?.detail || 'فشل في تعيين الموارد';
      if (error.response?.data) {
        const data = error.response.data;
        if (typeof data === 'object') {
          const firstError = Object.values(data).find((v) => Array.isArray(v) ? v[0] : typeof v === 'string' ? v : null);
          if (firstError) {
            errorMsg = Array.isArray(firstError) ? firstError[0] : firstError;
          }
        }
      }
      message.error(errorMsg);
    }
  }, [assignForm, fetchJourneys, selectedJourney]);

  const handleShowTripCardPreview = useCallback(async (journey) => {
    if (!journey?.id) {
      message.error('معرف الجولة مفقود');
      return;
    }
    try {
      const [journeyResponse, legsResponse] = await Promise.all([
        journeyAPI.getJourney(journey.id),
        journeyAPI.getLegs(journey.id),
      ]);
      setSelectedJourney(journeyResponse.data);
      setLegCompanies(legsResponse.data.companies || []);
      setLegRoutes(legsResponse.data.routes || []);
      setTripCardPreviewVisible(true);
    } catch (error) {
      console.error('Error loading journey card:', error);
      message.error(error.response?.data?.detail || 'تعذر تحميل بيانات كارت المشوار');
    }
  }, []);

  const handlePrintCard = useCallback(async () => {
    if (!selectedJourney?.id) {
      message.error('لا توجد جولة محددة');
      return;
    }
    try {
      setPrintCardLoading(true);
      await journeyAPI.printTripCard(selectedJourney.id);
      message.success('✅ تم طباعة كارت الرحلة بنجاح');
      setTripCardPreviewVisible(false);
      // Refresh journeys to update card status
      fetchJourneys();
    } catch (error) {
      console.error('Error printing card:', error);
      const errorMsg = error.response?.data?.detail || 'فشل في طباعة الكارت';
      message.error(errorMsg);
    } finally {
      setPrintCardLoading(false);
    }
  }, [selectedJourney, fetchJourneys]);

  const handleReturnCard = useCallback(async (journeyId) => {
    if (!journeyId) {
      message.error('معرف الجولة مفقود');
      return;
    }
    try {
      await journeyAPI.returnTripCard(journeyId, '');
      message.success('تم إرجاع كارت الرحلة بنجاح');
      fetchJourneys();
    } catch (error) {
      console.error('Error returning card:', error);
      const errorMsg = error.response?.data?.detail || 'فشل في إرجاع الكارت';
      message.error(errorMsg);
    }
  }, [fetchJourneys]);

  const handleAddAdvance = useCallback(async (values) => {
    if (!selectedJourney?.id) {
      message.error('لا توجد جولة محددة');
      return;
    }
    try {
      const payload = {
        driver: values.driver || selectedJourney.driver,
        amount: Number(values.amount || 0),
        reason: values.reason || '',
        given_at: values.given_at ? values.given_at.format('YYYY-MM-DDTHH:mm:ss') : moment().format('YYYY-MM-DDTHH:mm:ss'),
        branch: values.branch || null,
      };

      await journeyAPI.createAdvance(selectedJourney.id, payload);
      message.success('تم إضافة السلفة بنجاح ✅');
      advanceForm.resetFields();
      setAdvanceFormVisible(false);

      const response = await journeyAPI.getJourney(selectedJourney.id);
      setSelectedJourney(response.data);
      refreshBranches();
      fetchJourneys();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.response?.data?.error || 'فشل في إضافة السلفة';
      message.error(errorMsg);
    }
  }, [selectedJourney, advanceForm, fetchJourneys, refreshBranches]);

  const handleAddLeg = useCallback(async (values) => {
    if (!selectedJourney?.id) {
      message.error('لا توجد جولة محددة');
      return false;
    }
    try {
      const preparedData = {
        ...values,
        leg_date: values.leg_date ? values.leg_date.format('YYYY-MM-DD') : moment().format('YYYY-MM-DD'),
        distance_km: parseInt(values.distance_km) || 0,
        salary: parseFloat(values.salary) || 0,
        advance_amount: parseFloat(values.advance_amount) || 0,
        fuel_liters: parseFloat(values.fuel_liters) || 0,
      };
      delete preparedData.nollon;
      delete preparedData.expenses;
      delete preparedData.fuel_cost;

      if (preparedData.trip_type === 'private') {
        delete preparedData.company;
        delete preparedData.route;
      }

      await journeyAPI.createLeg(selectedJourney.id, preparedData);
      message.success('تم إضافة المشوار الفرعي بنجاح');
      legForm.resetFields();
      setShowAddLegForm(false);
      const response = await journeyAPI.getJourney(selectedJourney.id);
      setSelectedJourney(response.data);
      refreshBranches();
      if (reportModalVisible) {
        try {
          const totalsResp = await journeyAPI.getJourneyReport(selectedJourney.id);
          setJourneyTotals(totalsResp.data);
        } catch (e) {
          console.error('Failed to refresh journey totals', e);
        }
      }
      fetchJourneys();
      return true;
    } catch (error) {
      console.error('Error adding leg:', error);
      console.error('Error response:', error.response?.data);

      let errorMsg = 'تعذر إضافة المشوار الفرعي';
      if (error.response?.data) {
        const errorData = error.response.data;
        if (typeof errorData === 'string') {
          errorMsg = errorData;
        } else if (errorData.detail) {
          errorMsg = errorData.detail;
        } else if (errorData.non_field_errors) {
          errorMsg = Array.isArray(errorData.non_field_errors) 
            ? errorData.non_field_errors[0] 
            : errorData.non_field_errors;
        } else {
          const fieldErrors = Object.entries(errorData)
            .filter(([key, value]) => Array.isArray(value) || typeof value === 'string')
            .map(([key, value]) => `${key}: ${Array.isArray(value) ? value[0] : value}`)
            .join(', ');
          if (fieldErrors) {
            errorMsg = fieldErrors;
          }
        }
      }
      message.error(errorMsg);
      return false;
    }
  }, [selectedJourney, legForm, fetchJourneys, refreshBranches]);

  const openLegCorrection = (leg) => {
    setSelectedLegForCorrection(leg);
    legCorrectionForm.setFieldsValue({
      leg_date: leg.leg_date ? moment(leg.leg_date) : null,
      start_date: leg.start_date ? moment(leg.start_date) : null,
      from_location: leg.from_location,
      to_location: leg.to_location,
      branch: leg.branch,
      distance_km: leg.distance_km,
      salary: leg.salary,
      nollon: leg.nollon,
      advance_amount: leg.advance_amount,
      expenses: leg.expenses,
      reason: '',
    });
    setLegCorrectionModalVisible(true);
  };

  const handleLegCorrection = async (values) => {
    if (!selectedJourney?.id || !selectedLegForCorrection?.id) return;
    try {
      const payload = {
        ...values,
        leg_date: values.leg_date ? values.leg_date.format('YYYY-MM-DD') : undefined,
        start_date: values.start_date ? values.start_date.toISOString() : undefined,
      };
      await journeyAPI.correctLeg(selectedJourney.id, selectedLegForCorrection.id, payload);
      message.success('تم التصحيح المحاسبي وتحديث العهدة والمصروفات');
      setLegCorrectionModalVisible(false);
      legCorrectionForm.resetFields();
      const response = await journeyAPI.getJourney(selectedJourney.id);
      setSelectedJourney(response.data);
      refreshBranches();
      fetchJourneys();
    } catch (error) {
      message.error(error.response?.data?.detail || error.response?.data?.reason?.[0] || 'تعذر تصحيح الرحلة الفرعية');
    }
  };

  const handleOpenAddLegForm = async () => {
    try {
      const legsResponse = await journeyAPI.getLegs(selectedJourney.id);
      if (legsResponse.data.companies) {
        setLegCompanies(legsResponse.data.companies || []);
        setLegRoutes(legsResponse.data.routes || []);
      } else {
        setLegCompanies([]);
        setLegRoutes([]);
      }
      legForm.resetFields();
      setShowAddLegForm(true);
    } catch (error) {
      console.error('Error loading companies and routes:', error);
      message.error('تعذر تحميل الشركات وخطوط السير');
    }
  };

  const showJourneyDetails = useCallback(async (journey) => {
    if (!journey?.id) {
      message.error('معرف الجولة مفقود');
      return;
    }
    try {
      const response = await journeyAPI.getJourney(journey.id);
      setSelectedJourney(response.data);
      setDetailModalVisible(true);
      const [settlementResponse, overviewResponse] = await Promise.all([
        journeyAPI.getSettlement(journey.id),
        reportAPI.getEntityOverview('journey', journey.id),
      ]);
      setSettlement(settlementResponse.data);
      setCustodyOverview(overviewResponse.data.custody_settlement || null);
      
      // Load companies and routes for leg form
      const legsResponse = await journeyAPI.getLegs(journey.id);
      if (legsResponse.data.companies) {
        setLegCompanies(legsResponse.data.companies || []);
        setLegRoutes(legsResponse.data.routes || []);
      } else {
        setLegCompanies([]);
        setLegRoutes([]);
      }
      
      // Pre-fill end form with calculated salary
      endForm.setFieldsValue({
        final_salary: response.data.calculated_final_salary,
      });
    } catch (error) {
      console.error('Error fetching journey details:', error);
      const errorMsg = error.response?.data?.detail || 'فشل في جلب تفاصيل الجولة';
      message.error(errorMsg);
    }
  }, [endForm]);

  const loadMaintenanceData = useCallback(async (vehicleId) => {
    if (!vehicleId) {
      setMaintenanceHistory([]);
      setSpareParts([]);
      setWarehouses([]);
      return;
    }

    try {
      const [historyRes, sparePartsRes, warehousesRes] = await Promise.all([
        maintenanceAPI.getVehicleHistory(vehicleId),
        sparePartsAPI.getSpareParts(),
        sparePartsAPI.getWarehouses(),
      ]);
      setMaintenanceHistory(historyRes.data.maintenance_records || []);
      setSpareParts(sparePartsRes.data.results || sparePartsRes.data);
      setWarehouses(warehousesRes.data.results || warehousesRes.data);
    } catch (error) {
      console.error('Error loading maintenance data:', error);
      message.warning('فشل في تحميل بيانات الصيانة وقطع الغيار');
      setMaintenanceHistory([]);
      setSpareParts([]);
      setWarehouses([]);
    }
  }, []);

  const loadMaintenanceUsage = useCallback(async (maintenanceId) => {
    if (!maintenanceId) {
      setMaintenanceUsages([]);
      return;
    }

    try {
      const response = await sparePartsAPI.getMaintenanceUsage({ maintenance_id: maintenanceId });
      setMaintenanceUsages(response.data.results || response.data);
    } catch (error) {
      console.error('Error loading maintenance usage:', error);
      message.warning('فشل في تحميل استخدام قطع الغيار للصيانة');
      setMaintenanceUsages([]);
    }
  }, []);

  useEffect(() => {
    if (selectedJourney?.vehicle) {
      loadMaintenanceData(selectedJourney.vehicle);
    } else {
      setMaintenanceHistory([]);
      setMaintenanceUsages([]);
    }
  }, [selectedJourney, loadMaintenanceData]);

  const handleOpenUsageModal = useCallback(async (maintenance) => {
    if (!maintenance?.id) {
      message.error('معرف الصيانة مفقود');
      return;
    }
    setSelectedMaintenance(maintenance);
    setUsageModalVisible(true);
    usageForm.resetFields();
    await loadMaintenanceUsage(maintenance.id);
  }, [loadMaintenanceUsage, usageForm]);

  const handleCreateMaintenanceUsage = useCallback(async () => {
    if (!selectedMaintenance?.id) {
      message.error('يرجى اختيار سجل الصيانة أولاً');
      return;
    }

    try {
      const values = await usageForm.validateFields();
      const totalCost = Number(values.quantity_used) * Number(values.unit_cost);

      await sparePartsAPI.createMaintenanceUsage({
        maintenance: selectedMaintenance.id,
        spare_part: values.spare_part,
        warehouse: values.warehouse,
        quantity_used: values.quantity_used,
        unit_cost: values.unit_cost,
        total_cost: totalCost,
      });

      message.success('تم تسجيل استخدام قطعة الغيار بنجاح');
      setUsageModalVisible(false);
      usageForm.resetFields();
      await loadMaintenanceUsage(selectedMaintenance.id);
      await loadMaintenanceData(selectedJourney?.vehicle);
    } catch (error) {
      console.error('Error saving maintenance usage:', error);
      const errorMsg = error.response?.data?.detail || 'فشل في تسجيل استخدام قطع الغيار';
      message.error(errorMsg);
    }
  }, [selectedJourney, selectedMaintenance, usageForm, loadMaintenanceUsage, loadMaintenanceData]);

  const handleShowReport = useCallback(async (journey) => {
    if (!journey?.id) {
      message.error('معرف الجولة مفقود');
      return;
    }
    try {
      setReportLoading(true);
      // Prefer the comprehensive report endpoint
      const response = await journeyAPI.getJourneyReport(journey.id);
      setJourneyTotals(response.data);
      setSelectedJourney(journey);
      setReportModalVisible(true);
    } catch (error) {
      console.error('Error fetching journey totals:', error);
      const errorMsg = error.response?.data?.detail || 'فشل في جلب تقرير الجولة';
      message.error(errorMsg);
    } finally {
      setReportLoading(false);
    }
  }, []);

  const handleEndJourneyWithReport = useCallback(async () => {
    if (!selectedJourney?.id) {
      message.error('لا توجد جولة محددة');
      return;
    }
    if (!areLegExpensesRecorded(journeyTotals?.legs || selectedJourney.legs)) {
      message.error('سجّل المصروفات لكل الرحلات، بما فيها الرحلة الأساسية، قبل الإنهاء');
      return;
    }
    try {
      const values = await endForm.validateFields();
      
      // Prepare data - ensure maintenance fields are empty strings if not in_maintenance
      const submitData = {
        driver_status: values.driver_status,
        vehicle_status: values.vehicle_status,
        close_date: values.close_date ? values.close_date.format('YYYY-MM-DD') : null,
        maintenance_notes: values.vehicle_status === 'in_maintenance' ? (values.maintenance_notes || '') : '',
        defect_type: values.vehicle_status === 'in_maintenance' ? (values.defect_type || '') : '',
        leave_end_date: values.leave_end_date || null
      };
      
      await journeyAPI.endJourney(selectedJourney.id, submitData);
      message.success('تم إنهاء الجولة بنجاح ✅');
      setReportModalVisible(false);
      setEndJourneyModalVisible(false);
      setSelectedJourney(null);
      setJourneyTotals(null);
      endForm.resetFields();
      setVehicleStatusEnd(null);
      fetchJourneys();
    } catch (error) {
      if (error.errorFields) return; // Form validation error
      console.error('Error ending journey:', error);
      
      // معالجة أفضل للأخطاء
      let errorMsg = 'فشل في إنهاء الجولة';
      
      if (error.response?.status === 401) {
        errorMsg = '⚠️ جلستك انتهت. يرجى تسجيل الدخول مجدداً';
      } else if (error.response?.data?.detail) {
        errorMsg = error.response.data.detail;
      } else if (error.response?.data?.maintenance_notes?.[0]) {
        errorMsg = error.response.data.maintenance_notes[0];
      } else if (error.response?.data) {
        // معالجة أي حقول خطأ أخرى
        const errorData = error.response.data;
        const firstError = Object.values(errorData).find(v => v);
        if (firstError && Array.isArray(firstError)) {
          errorMsg = firstError[0];
        } else if (typeof firstError === 'string') {
          errorMsg = firstError;
        }
      }
      
      message.error(errorMsg);
    }
  }, [selectedJourney, endForm, fetchJourneys]);

  const exportReportCSV = useCallback(() => {
    if (!journeyTotals) return;
    const rows = [];
    // Header
    rows.push(['Field', 'Value']);
    rows.push(['Journey Number', journeyTotals.journey_number]);
    rows.push(['Driver', journeyTotals.driver_name]);
    rows.push(['Vehicle', journeyTotals.vehicle_plate]);
    rows.push(['Status', journeyTotals.status]);
    rows.push(['Start Date', journeyTotals.start_date ? moment(journeyTotals.start_date).format('DD/MM/YYYY HH:mm') : '']);
    rows.push(['End Date', journeyTotals.end_date]);
    rows.push(['Total Distance', journeyTotals.total_distance]);
    rows.push(['Total Salaries', journeyTotals.total_salaries]);
    rows.push(['Total Nollon', journeyTotals.total_nollon]);
    rows.push(['Final Expenses', journeyTotals.final_expenses ?? journeyTotals.total_expenses]);
    rows.push(['Total Custody', journeyTotals.total_custody]);
    rows.push(['Total Advances', journeyTotals.total_advances]);
    rows.push(['Total Advance Remaining', journeyTotals.total_advance_remaining]);
    rows.push(['Night Allowance Total', journeyTotals.night_allowance_total]);
    rows.push(['Calculated Final Salary', journeyTotals.calculated_final_salary]);

    // Legs
    rows.push([]);
    rows.push(['Leg #', 'From', 'To', 'Distance', 'Salary', 'Nollon', 'Date']);
    (journeyTotals.legs || []).forEach((leg, idx) => {
      rows.push([idx + 1, leg.from_location, leg.to_location, leg.distance_km, leg.salary, leg.nollon, leg.leg_date || leg.start_date]);
    });

    // Convert to CSV
    const csvContent = rows.map(r => r.map(c => typeof c === 'string' ? `"${String(c).replace(/"/g, '""')}"` : (c === null || c === undefined ? '' : c)).join(',')).join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `${journeyTotals.journey_number || 'journey_report'}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  }, [journeyTotals]);

  const columns = [
    {
      title: 'رقم المشوار',
      dataIndex: 'journey_number',
      key: 'journey_number',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'السائق',
      dataIndex: 'driver_name',
      key: 'driver_name',
    },
    {
      title: 'رقم السيارة',
      key: 'vehicle',
      render: (_, record) => record.vehicle_info?.plate_number || '—',
    },
    {
      title: 'الفرع',
      dataIndex: 'branch_name',
      key: 'branch',
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      render: (status) => {
        const statusMap = {
          created: { color: 'blue', text: 'تم الإنشاء' },
          on_way: { color: 'orange', text: 'شغال' },
          completed: { color: 'green', text: 'مكتملة' },
          broken: { color: 'red', text: 'ملغاة' },
        };
        const statusInfo = statusMap[status] || { color: 'default', text: status };
        return <Tag color={statusInfo.color}>{statusInfo.text}</Tag>;
      },
    },
    {
      title: 'تاريخ البدء',
      dataIndex: 'start_date',
      key: 'start_date',
      render: (date) => date ? moment(date).format('DD/MM/YYYY HH:mm') : '—',
    },
    ...(activeTab === 'all' ? [{
      title: 'تاريخ النهاية',
      dataIndex: 'end_date',
      key: 'end_date',
      render: (date) => date ? moment(date).format('DD/MM/YYYY HH:mm') : '—',
    }] : []),
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, record) => (
        <Space>
          <Button
            type="link"
            icon={<EyeOutlined />}
            onClick={() => showJourneyDetails(record)}
          >
            عرض
          </Button>
          {record.status === 'created' && (
            <>
              <Button
                type="link"
                icon={<UsergroupAddOutlined />}
                onClick={() => {
                  setSelectedJourney(record);
                  assignForm.setFieldsValue({
                    driver: record.driver || undefined,
                    assistant_driver: record.assistant_driver || undefined,
                    trailer: record.trailer || undefined,
                  });
                  setAssignModalVisible(true);
                }}
              >
                تعيين الموارد
              </Button>
              <Button
                type="link"
                icon={<PrinterOutlined />}
                onClick={() => handlePrintCard(record.id)}
              >
                طباعة الكارت
              </Button>
              <Button
                type="link"
                icon={<CheckCircleOutlined />}
                onClick={() => showJourneyDetails(record)}
              >
                بدء الرحلة
              </Button>
            </>
          )}
          {record.status === 'on_way' && (
            <>
              <Button
                type="link"
                icon={<UsergroupAddOutlined />}
                onClick={() => {
                  setSelectedJourney(record);
                  assignForm.setFieldsValue({
                    driver: record.driver || undefined,
                    assistant_driver: record.assistant_driver || undefined,
                    trailer: record.trailer || undefined,
                  });
                  setAssignModalVisible(true);
                }}
              >
                تعديل التعيين
              </Button>
              <Button
                type="link"
                icon={<EyeOutlined />}
                onClick={() => handleShowReport(record)}
              >
                📊 التقرير
              </Button>
              <Button
                type="link"
                icon={<ReloadOutlined />}
                onClick={async () => {
                  // quick refresh of report if open for this journey
                  if (reportModalVisible && selectedJourney?.id === record.id) {
                    setReportLoading(true);
                    try {
                      const resp = await journeyAPI.getJourneyReport(record.id);
                      setJourneyTotals(resp.data);
                    } catch (e) {
                      console.error('Failed refreshing report', e);
                    } finally {
                      setReportLoading(false);
                    }
                  } else {
                    handleShowReport(record);
                  }
                }}
              >
                تحديث التقرير
              </Button>
              <Button
                type="link"
                icon={<CheckCircleOutlined />}
                onClick={() => {
                  setSelectedJourney(record);
                  handleShowReport(record);
                }}
              >
                ✅ إنهاء
              </Button>
              <Button
                type="link"
                icon={<CloseCircleOutlined />}
                danger
                onClick={() => showJourneyDetails(record)}
              >
                ❌ إغلاق
              </Button>
            </>
          )}
        </Space>
      ),
    },
  ];

  const filteredJourneys = useMemo(() => {
    const search = searchText.trim().toLowerCase();
    return journeys.filter((journey) => {
      const matchesSearch = !search || [
        journey.journey_number,
        journey.driver_name,
        journey.vehicle_info?.plate_number,
        journey.branch_name,
      ].some((value) => String(value || '').toLowerCase().includes(search));
      const matchesStatus = statusFilter === 'all' || journey.status === statusFilter;
      return matchesSearch && matchesStatus;
    });
  }, [journeys, searchText, statusFilter]);

  const journeyMetrics = useMemo(() => ({
    active: journeys.filter((journey) => journey.status === 'on_way').length,
    created: journeys.filter((journey) => journey.status === 'created').length,
    completed: journeys.filter((journey) => journey.status === 'completed').length,
    cancelled: journeys.filter((journey) => journey.status === 'broken').length,
  }), [journeys]);

  return (
    <div className="journeys-page">
      <div className="page-header">
        <h1>إدارة الرحلات</h1>
        <Space>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => {
              fetchInitialData();
              message.info('جاري تحديث قوائم السائقين والمركبات...');
            }}
            title="تحديث قوائم السائقين والمركبات المتاحة"
          >
            تحديث
          </Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              setStartStep(0);
              setModalVisible(true);
            }}
          >
            جولة جديدة
          </Button>
        </Space>
      </div>

      <Row gutter={[12, 12]} className="journeys-metrics">
        <Col xs={12} md={6}><Card><Statistic title="جولات نشطة" value={journeyMetrics.active} /></Card></Col>
        <Col xs={12} md={6}><Card><Statistic title="بانتظار البدء" value={journeyMetrics.created} /></Card></Col>
        <Col xs={12} md={6}><Card><Statistic title="جولات مكتملة" value={journeyMetrics.completed} /></Card></Col>
        <Col xs={12} md={6}><Card><Statistic title="جولات ملغاة" value={journeyMetrics.cancelled} /></Card></Col>
      </Row>

      <Card className="journeys-list-card">
        <Tabs
          activeKey={activeTab}
          onChange={setActiveTab}
          items={[
            { key: 'active', label: 'الرحلات النشطة' },
            { key: 'all', label: 'كل الرحلات' },
          ]}
        />

        <div className="journeys-filter-bar">
          <Input
            allowClear
            prefix="🔎"
            placeholder="ابحث برقم الجولة أو السائق أو المركبة أو الفرع"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
          />
          <Select value={statusFilter} onChange={setStatusFilter}>
            <Option value="all">كل الحالات</Option>
            <Option value="created">تم الإنشاء</Option>
            <Option value="on_way">شغال</Option>
            <Option value="completed">مكتملة</Option>
            <Option value="broken">ملغاة</Option>
          </Select>
          <Tag color="blue">{filteredJourneys.length} جولة</Tag>
        </div>

        <Table
          className="journeys-table"
          columns={columns}
          dataSource={filteredJourneys}
          loading={loading}
          rowKey="id"
          scroll={{ x: 900 }}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showQuickJumper: true,
            showTotal: (total) => `إجمالي ${total} جولة`,
          }}
        />
      </Card>

      {/* Start Journey Modal */}
      <Modal
        title="بدء جولة جديدة"
        open={modalVisible}
        onCancel={resetStartJourney}
        footer={null}
        width={700}
      >
        <Steps
          current={startStep}
          items={[
            { title: 'الفرع' },
            { title: 'السائق والسيارة' },
            { title: 'نوع الرحلة' },
            { title: 'المراجعة' },
          ]}
          style={{ marginBottom: 24 }}
        />
        <Form
          form={form}
          layout="vertical"
          onFinish={handleStartJourney}
        >
          {startStep === 0 && (
            <Form.Item
              name="branch"
              label="المكتب / الفرع"
              rules={[{ required: true, message: 'الرجاء اختيار المكتب' }]}
            >
              <Select placeholder="اختر المكتب">
                {branches.map(branch => (
                  <Option key={branch.id} value={Number(branch.id)}>
                    {branch.name} - المتبقي {branch.remaining_custody} ج.م
                  </Option>
                ))}
              </Select>
            </Form.Item>
          )}

          {/* Row 1: Driver, Vehicle and Start Date */}
          {startStep === 1 && <Row gutter={16}>
            <Col span={8}>
              <Form.Item
                name="driver"
                label="اسم السائق"
                rules={[{ required: true, message: 'الرجاء اختيار السائق' }]}
              >
                <Select 
                  placeholder={availableDrivers.length > 0 ? `اختر السائق (${availableDrivers.length} متاح)` : 'لا يوجد سائقون متاحون'}
                  notFoundContent={availableDrivers.length === 0 ? '❌ لا يوجد سائقون متاحون' : undefined}
                >
                  {availableDrivers.map(driver => (
                    <Option key={driver.id} value={Number(driver.user.id)}>
                      {`${[driver.user.first_name, driver.user.last_name].filter(Boolean).join(' ') || driver.user.username}${driver.status ? ` (${getDriverStatusText(driver.status)})` : ''}`}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item
                name="vehicle"
                label="رقم المركبة"
                rules={[{ required: true, message: 'الرجاء اختيار المركبة' }]}
              >
                <Select 
                  placeholder={availableVehicles.length > 0 ? `اختر المركبة (${availableVehicles.length} متاح)` : 'لا توجد مركبات متاحة'}
                  notFoundContent={availableVehicles.length === 0 ? '❌ لا توجد مركبات متاحة' : undefined}
                >
                  {availableVehicles.map(vehicle => (
                    <Option key={vehicle.id} value={Number(vehicle.id)}>
                      {vehicle.plate_number} {vehicle.status && `(${vehicle.status})`}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item
                name="start_date"
                label="تاريخ البدء"
                rules={[{ required: true, message: 'الرجاء اختيار تاريخ البدء' }]}
              >
                <DatePicker format="YYYY-MM-DD" placeholder="اختر التاريخ" />
              </Form.Item>
            </Col>
          </Row>}

          {/* Row 2: Branch and Trip Type */}
          {startStep === 2 && <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="trip_type"
                label="نوع الرحلة"
                initialValue="company"
                rules={[{ required: true, message: 'الرجاء اختيار نوع الرحلة' }]}
              >
                <Radio.Group onChange={(e) => {
                  const newTripType = e.target.value;
                  setTripType(newTripType);
                  form.setFieldsValue({trip_type: newTripType});
                }}>
                  <Radio value="company">شركة</Radio>
                  <Radio value="private">خاص</Radio>
                </Radio.Group>
              </Form.Item>
            </Col>
          </Row>}

          {/* Row 3: Company and Route (shown if trip_type === 'company') */}
          {startStep === 2 && tripType === 'company' && (
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="company"
                  label="الشركة"
                  rules={[{ required: true, message: 'الرجاء اختيار الشركة' }]}
                >
                  <Select placeholder="اختر الشركة" onChange={handleCompanyChange}>
                    {companies.map(company => (
                      <Option key={company.id} value={Number(company.id)}>
                        {company.name}
                      </Option>
                    ))}
                  </Select>
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="route"
                  label="خط السير"
                  rules={[{ required: true, message: 'الرجاء اختيار خط السير' }]}
                >
                  <Select placeholder="اختر خط السير" disabled={!selectedCompany} onChange={handleStartRouteChange}>
                    {routes.map(route => (
                      <Option key={route.id} value={Number(route.id)}>
                        {route.from_location} → {route.to_location}
                      </Option>
                    ))}
                  </Select>
                </Form.Item>
              </Col>
            </Row>
          )}

          {/* Row 4: Route details */}
          {startStep === 2 && tripType === 'company' && (
            <Row gutter={16}>
              <Col span={24}>
                <Form.Item
                  name="salary_type"
                  label="نوع المرتب"
                  initialValue="ton"
                  rules={[{ required: true, message: 'الرجاء اختيار نوع المرتب' }]}
                >
                  <Select onChange={handleStartSalaryTypeChange}>
                    <Option value="ton">حمولة بالطن</Option>
                    <Option value="pallet_24">بالتة 24</Option>
                    <Option value="pallet_26">بالتة 26</Option>
                    <Option value="pallet_28">بالتة 28</Option>
                  </Select>
                </Form.Item>
              </Col>
              <Col span={6}>
                <Form.Item
                  name="from_location"
                  label="من (نقطة البداية)"
                  rules={[{ required: true, message: 'الرجاء اختيار خط السير' }]}
                >
                  <Input placeholder="يتم تعبئته تلقائياً" readOnly={true} />
                </Form.Item>
              </Col>
              <Col span={6}>
                <Form.Item
                  name="to_location"
                  label="إلى (نقطة النهاية)"
                  rules={[{ required: true, message: 'الرجاء اختيار خط السير' }]}
                >
                  <Input placeholder="يتم تعبئته تلقائياً" readOnly={true} />
                </Form.Item>
              </Col>
              <Col span={6}>
                <Form.Item
                  name="distance_km"
                  label="المسافة (كم)"
                  rules={[{ required: true, message: 'الرجاء اختيار خط السير' }]}
                >
                  <Input type="number" placeholder="يتم تعبئته تلقائياً" readOnly={true} />
                </Form.Item>
              </Col>
              <Col span={6}>
                <Form.Item name="salary" label="الراتب الثابت (ج.م)">
                  <Input type="number" placeholder="يتم تعبئته تلقائياً" readOnly />
                </Form.Item>
              </Col>
            </Row>
          )}

          {startStep === 2 && tripType === 'private' && (
            <Row gutter={16}>
              <Col span={24}>
                <Form.Item
                  name="salary_type"
                  label="نوع المرتب"
                  initialValue="ton"
                  rules={[{ required: true, message: 'الرجاء اختيار نوع المرتب' }]}
                >
                  <Select>
                    <Option value="ton">حمولة بالطن</Option>
                    <Option value="pallet_24">بالتة 24</Option>
                    <Option value="pallet_26">بالتة 26</Option>
                    <Option value="pallet_28">بالتة 28</Option>
                  </Select>
                </Form.Item>
              </Col>
              <Col span={8}>
                <Form.Item
                  name="from_location"
                  label="من"
                  rules={[{ required: true, message: 'الرجاء إدخال نقطة البداية' }]}
                >
                  <Input placeholder="نقطة البداية" />
                </Form.Item>
              </Col>
              <Col span={8}>
                <Form.Item
                  name="to_location"
                  label="إلى"
                  rules={[{ required: true, message: 'الرجاء إدخال نقطة النهاية' }]}
                >
                  <Input placeholder="نقطة النهاية" />
                </Form.Item>
              </Col>
              <Col span={8}>
                <Form.Item
                  name="distance_km"
                  label="المسافة (كم)"
                  rules={[{ required: true, message: 'الرجاء إدخال المسافة' }]}
                >
                  <Input type="number" min={1} placeholder="المسافة" />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="salary"
                  label="أجر السائق"
                  rules={[{ required: true, message: 'الرجاء إدخال أجر السائق' }]}
                >
                  <Input type="number" min={0} addonAfter="ج.م" placeholder="أجر السائق" />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="nollon" label="النولون" initialValue={0}>
                  <Input type="number" min={0} addonAfter="ج.م" placeholder="0" />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="cargo_type"
                  label="نوع الحمولة"
                  rules={[{ required: true, message: 'اختر نوع الحمولة' }]}
                >
                  <Select placeholder="اختر نوع الحمولة">
                    <Option value="ton">طن</Option>
                    <Option value="pallet">بالة</Option>
                  </Select>
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="loading_location"
                  label="مكان التحميل"
                  rules={[{ required: true, message: 'أدخل مكان التحميل' }]}
                >
                  <Input placeholder="مكان تحميل البضاعة" />
                </Form.Item>
              </Col>
            </Row>
          )}

          {startStep === 3 && (
            <>
              <Alert
                type="info"
                showIcon
                message="مراجعة الجولة"
                description="راجع بيانات المشوار قبل بدايته. ستتغير حالة السائق والمركبة تلقائيًا إلى في مشوار."
                style={{ marginBottom: 16 }}
              />
              <Descriptions bordered column={1} size="small" style={{ marginBottom: 16 }}>
                <Descriptions.Item label="الفرع">
                  {branches.find((branch) => Number(branch.id) === Number(form.getFieldValue('branch')))?.name || 'غير محدد'}
                </Descriptions.Item>
                <Descriptions.Item label="السائق">
                  {availableDrivers.find((driver) => Number(driver.user?.id) === Number(form.getFieldValue('driver')))?.user?.username || 'غير محدد'}
                </Descriptions.Item>
                <Descriptions.Item label="السيارة">
                  {availableVehicles.find((vehicle) => Number(vehicle.id) === Number(form.getFieldValue('vehicle')))?.plate_number || 'غير محددة'}
                </Descriptions.Item>
                <Descriptions.Item label="نوع الرحلة">
                  {form.getFieldValue('trip_type') === 'private' ? 'رحلة خاصة' : 'رحلة شركة'}
                </Descriptions.Item>
                <Descriptions.Item label="العهدة المسلمة">
                  <strong>{Number(form.getFieldValue('advance') || 0).toLocaleString()} ج.م</strong>
                </Descriptions.Item>
              </Descriptions>
              {Number(form.getFieldValue('advance') || 0) > 0 && (
                <Alert
                  type="warning"
                  showIcon
                  message="سيتم تسجيل العهدة على حساب السائق"
                  description="العهدة ليست مصروفًا، وسيتم مراجعة المتبقي منها عند عودة السائق."
                  style={{ marginBottom: 16 }}
                />
              )}
            </>
          )}

          {/* Row 5: Garage fare */}
          {startStep === 3 && <Row gutter={16}>
            <Col span={8}>
              <Form.Item
                name="nollon"
                label="النولون (للجراج)"
                initialValue={0}
                rules={[{ required: true, message: 'الرجاء إدخال النولون' }]}
              >
                <Input
                  type="number"
                  addonAfter="ج.م"
                  placeholder="0"
                  readOnly={tripType === 'company' && startRouteSelected}
                />
              </Form.Item>
            </Col>
          </Row>}

          {/* Row 7: Advance and Trailer */}
          {startStep === 3 && <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="advance"
                label="العهدة"
                initialValue={0}
              >
                <Input type="number" addonAfter="ج.م" placeholder="0" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="trailer"
                label="المقطورة (اختياري)"
              >
                <Select placeholder="اختر مقطورة (اختياري)" allowClear>
                  {availableTrailers.map(trailer => (
                    <Option key={trailer.id} value={Number(trailer.id)}>
                      {trailer.plate_number} - {trailer.trailer_type}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
          </Row>}

          <Form.Item>
            <Space>
              {startStep > 0 && (
                <Button onClick={() => setStartStep((step) => step - 1)}>
                  السابق
                </Button>
              )}
              {startStep < 3 ? (
                <Button type="primary" onClick={goToNextStartStep}>
                  التالي
                </Button>
              ) : (
                <Button type="primary" onClick={submitStartJourney}>
                  بدء الجولة
                </Button>
              )}
              <Button onClick={resetStartJourney}>إلغاء</Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="تم إنشاء الجولة بنجاح"
        open={Boolean(startedJourney)}
        footer={null}
        onCancel={() => setStartedJourney(null)}
      >
        {startedJourney && (
          <div style={{ textAlign: 'center' }}>
            <CheckCircleOutlined style={{ color: '#389e0d', fontSize: 48, marginBottom: 16 }} />
            <h2 style={{ marginBottom: 8 }}>{startedJourney.journey_number}</h2>
            <p>{startedJourney.driver_name || 'السائق'} • {startedJourney.vehicle_info?.plate_number || 'السيارة'}</p>
            <p>{startedJourney.branch_name || 'الفرع'}</p>
            <Space wrap style={{ justifyContent: 'center', marginTop: 16 }}>
              <Button
                type="primary"
                onClick={() => {
                  setSelectedJourney(startedJourney);
                  setDetailModalVisible(true);
                  setStartedJourney(null);
                }}
              >
                فتح الجولة
              </Button>
              <Button
                icon={<PrinterOutlined />}
                onClick={async () => {
                  try {
                    await journeyAPI.printTripCard(startedJourney.id);
                    message.success('تم تجهيز كارت الجولة للطباعة');
                  } catch (error) {
                    message.error(error.response?.data?.error || 'فشل في طباعة الكارت');
                  }
                }}
              >
                طباعة الكارت
              </Button>
              <Button onClick={() => setStartedJourney(null)}>العودة للقائمة</Button>
            </Space>
          </div>
        )}
      </Modal>

      {/* Assign Journey Resources Modal */}
      <Modal
        title="تعيين موارد الجولة"
        open={assignModalVisible}
        onCancel={() => {
          setAssignModalVisible(false);
          assignForm.resetFields();
          setSelectedJourney(null);
        }}
        footer={null}
        width={600}
      >
        <Form form={assignForm} layout="vertical" onFinish={handleAssignResources}>
          <Form.Item
            name="driver"
            label="السائق الرئيسي"
            rules={[{ required: true, message: 'الرجاء اختيار السائق الرئيسي' }]}
          >
            <Select
              placeholder={assignDriverOptions.length > 0 ? `اختر السائق الرئيسي (${assignDriverOptions.length} متاح)` : 'لا يوجد سائقون متاحون'}
              notFoundContent={assignDriverOptions.length === 0 ? '❌ لا يوجد سائقون متاحون' : undefined}
            >
              {assignDriverOptions.map(driver => (
                <Option key={driver.id} value={Number(driver.user.id)}>
                  {`${[driver.user.first_name, driver.user.last_name].filter(Boolean).join(' ') || driver.user.username}${driver.status ? ` (${getDriverStatusText(driver.status)})` : ''}`}
                </Option>
              ))}
            </Select>
          </Form.Item>

          {/* تعديل: حقل السائق المساعد مُعطل هنا لأن التغيير عبر الواجهة غير مسموح بالخادم */}

          <Form.Item
            name="trailer"
            label="المقطورة"
          >
            <Select
              placeholder={assignTrailerOptions.length > 0 ? `اختر المقطورة (${assignTrailerOptions.length} متاحة)` : 'لا توجد مقطورات متاحة'}
              allowClear
              notFoundContent={assignTrailerOptions.length === 0 ? '❌ لا توجد مقطورات متاحة' : undefined}
            >
              {assignTrailerOptions.map(trailer => (
                <Option key={trailer.id} value={Number(trailer.id)}>
                  {trailer.plate_number} - {trailer.trailer_type}
                </Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                حفظ التعيين
              </Button>
              <Button onClick={() => {
                setAssignModalVisible(false);
                assignForm.resetFields();
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      {/* Journey Details Modal */}
      <Modal
        title={`تفاصيل الجولة ${selectedJourney?.journey_number}`}
        open={detailModalVisible}
        onCancel={() => {
          setDetailModalVisible(false);
          setSelectedJourney(null);
          endForm.resetFields();
        }}
        footer={null}
        width={800}
      >
        {selectedJourney && (
          <Tabs defaultActiveKey="info">
            <TabPane tab="معلومات أساسية" key="info">
              <Descriptions bordered column={2}>
                <Descriptions.Item label="رقم المشوار">
                  {selectedJourney.journey_number}
                </Descriptions.Item>
                <Descriptions.Item label="السائق">
                  {selectedJourney.driver_name}
                </Descriptions.Item>
                <Descriptions.Item label="المركبة">
                  {selectedJourney.vehicle_info?.plate_number}
                </Descriptions.Item>
                <Descriptions.Item label="الفرع">
                  {selectedJourney.branch_name}
                </Descriptions.Item>
                <Descriptions.Item label="الحالة">
                  <Tag color={selectedJourney.status === 'completed' ? 'green' : 'orange'}>
                    {selectedJourney.status === 'completed' ? 'مكتملة' : 'نشطة'}
                  </Tag>
                </Descriptions.Item>
                <Descriptions.Item label="تاريخ البدء">
                  {moment(selectedJourney.start_date).format('DD/MM/YYYY HH:mm')}
                </Descriptions.Item>
                {selectedJourney.total_advances > 0 && (
                  <Descriptions.Item label="السلف المنفصلة">
                    {selectedJourney.total_advances} ج.م
                  </Descriptions.Item>
                )}
                {selectedJourney.custody_refund > 0 && (
                  <Descriptions.Item label="فرق العهدة لصالح السائق">
                    {selectedJourney.custody_refund} ج.م
                  </Descriptions.Item>
                )}
              </Descriptions>

              <Row gutter={16} style={{ marginTop: 16 }}>
                <Col span={6}>
                  <Statistic title="المسافة الإجمالية" value={selectedJourney.total_distance} suffix="كم" />
                </Col>
                <Col span={6}>
                  <Statistic title="تكلفة الوقود" value={selectedJourney.total_fuel_cost} suffix="ج.م" />
                </Col>
                <Col span={6}>
                  <Statistic title="إجمالي الرواتب" value={selectedJourney.total_salaries} suffix="ج.م" />
                </Col>
                <Col span={6}>
                  <Statistic title="العهدة الكلية" value={selectedJourney.total_custody ?? selectedJourney.total_advances} suffix="ج.م" />
                </Col>
              </Row>
              {selectedJourney.status === 'on_way' && (
                <div style={{ marginTop: 24 }}>
                  <h4>إنهاء الجولة</h4>
                  <Form form={endForm} layout="vertical" onFinish={handleEndJourney}>
                    <Alert
                      type={areLegExpensesRecorded(selectedJourney.legs) ? 'success' : 'warning'}
                      showIcon
                      style={{ marginBottom: 16 }}
                      message={`إجمالي المصروفات المسجلة: ${getLegExpensesTotal(selectedJourney.legs).toFixed(2)} ج.م`}
                      description={areLegExpensesRecorded(selectedJourney.legs)
                        ? 'تم تسجيل المصروفات لكل الرحلات.'
                        : 'سجّل المصروفات من صف كل رحلة، بما فيها الرحلة الأساسية. يمكن تسجيل صفر عند عدم وجود مصروفات.'}
                    />
                    <Row gutter={16}>
                      <Col span={8}>
                        <Form.Item
                          name="close_date"
                          label="تاريخ الإنهاء"
                          rules={[{ required: true, message: 'تاريخ الإنهاء مطلوب' }]}
                        >
                          <DatePicker format="YYYY-MM-DD" style={{ width: '100%' }} />
                        </Form.Item>
                      </Col>
                      <Col span={12}>
                        <Form.Item
                          name="driver_status"
                          label="حالة السائق"
                          rules={[{ required: true, message: 'الرجاء اختيار حالة السائق' }]}
                        >
                          <Select>
                            <Option value="available">متاح</Option>
                            <Option value="leave">إجازة</Option>
                            <Option value="sick_leave">إجازة مرضية</Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={12}>
                        <Form.Item
                          name="vehicle_status"
                          label="حالة المركبة"
                          rules={[{ required: true, message: 'الرجاء اختيار حالة المركبة' }]}
                        >
                          <Select onChange={(value) => setVehicleStatusEnd(value)}>
                            <Option value="in_garage">في الجراج</Option>
                            <Option value="in_maintenance">في الصيانة</Option>
                          </Select>
                        </Form.Item>
                      </Col>
                    </Row>
                    
                    {vehicleStatusEnd === 'in_maintenance' && (
                      <Alert
                        message="🔧 عند اختيار 'في الصيانة' يجب عليك:
                        1. اختيار نوع العطل
                        2. إدخال وصف تفصيلي للصيانة المطلوبة"
                        type="warning"
                        showIcon
                        style={{ marginBottom: 16 }}
                      />
                    )}
                    
                    {vehicleStatusEnd === 'in_maintenance' && (
                      <>
                        <Row gutter={16}>
                          <Col span={12}>
                            <Form.Item
                              name="defect_type"
                              label="نوع العطل"
                              rules={vehicleStatusEnd === 'in_maintenance' ? [
                                { required: true, message: 'نوع العطل مطلوب عند اختيار الصيانة' }
                              ] : []}
                            >
                              <Select placeholder="اختر نوع العطل">
                                <Option value="engine">🚙 محرك</Option>
                                <Option value="transmission">⚙️ ناقل حركة</Option>
                                <Option value="suspension">🔧 تعليق</Option>
                                <Option value="brakes">🛑 فرامل</Option>
                                <Option value="electrical">⚡ كهربائي</Option>
                                <Option value="tires">🛞 إطارات</Option>
                                <Option value="other">📋 أخرى</Option>
                              </Select>
                            </Form.Item>
                          </Col>
                          <Col span={12}>
                            <Form.Item
                              name="maintenance_notes"
                              label="وصف الصيانة المطلوبة"
                              rules={vehicleStatusEnd === 'in_maintenance' ? [
                                { required: true, message: 'وصف الصيانة مطلوب عند اختيار الصيانة' },
                                { min: 10, message: 'يجب أن يكون الوصف 10 أحرف على الأقل' }
                              ] : []}
                            >
                              <Input.TextArea 
                                rows={3}
                                placeholder="أدخل وصفاً تفصيلياً للمشاكل والصيانة المطلوبة"
                              />
                            </Form.Item>
                          </Col>
                        </Row>
                      </>
                    )}
                    
                    <Form.Item>
                      <Space>
                        <Button
                          type="primary"
                          htmlType="submit"
                          icon={<CheckCircleOutlined />}
                          disabled={!areLegExpensesRecorded(selectedJourney.legs)}
                        >
                          إنهاء الجولة
                        </Button>
                        <Button 
                          onClick={() => handleShowTripCardPreview(selectedJourney)} 
                          icon={<PrinterOutlined />}
                          style={{ backgroundColor: '#1890ff', color: 'white', borderColor: '#1890ff' }}
                        >
                          🎟️ معاينة و طباعة الكارت
                        </Button>
                        <Button onClick={() => handleReturnCard(selectedJourney.id)}>
                          إرجاع الكارت
                        </Button>
                      </Space>
                    </Form.Item>
                  </Form>
                </div>
              )}
            </TabPane>
            <TabPane tab="الماليات" key="finance">
              <Alert
                type="info"
                showIcon
                message="الفصل المالي للجولة"
                description="أجر السائق والعهدة والسولار أموال مختلفة. السولار تكلفة تشغيل للجراج ولا يخصم من أجر السائق."
                style={{ marginBottom: 16 }}
              />
              <Card
                title="⛽ معاملات السولار"
                size="small"
                extra={selectedJourney.status === 'on_way' && (
                  <Button type="primary" onClick={toggleFuelForm}>
                    {fuelFormVisible ? 'إلغاء' : 'إضافة سولار'}
                  </Button>
                )}
                style={{ marginBottom: 16 }}
              >
                {fuelFormVisible && (
                  <Form form={fuelForm} layout="vertical" onFinish={handleAddFuelTransaction} style={{ marginBottom: 16 }}>
                    <Row gutter={16}>
                      <Col span={8}>
                        <Form.Item name="leg" label="المشوار الفرعي (اختياري)">
                          <Select allowClear placeholder="اختر الرحلة">
                            {(selectedJourney.legs || []).map((leg) => (
                              <Option key={leg.id} value={leg.id}>#{leg.sequence_number} {leg.from_location} → {leg.to_location}</Option>
                            ))}
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={8}>
                        <Form.Item
                          name="station"
                          label="محطة الوقود"
                          rules={[{ required: true, message: 'اختر محطة وقود مسجلة' }]}
                        >
                          <Select
                            showSearch
                            optionFilterProp="label"
                            placeholder="اختر محطة الوقود"
                            loading={fuelStationsLoading}
                            disabled={fuelStations.length === 0}
                            options={fuelStations.map((station) => ({
                              value: station.id,
                              label: station.name,
                            }))}
                            notFoundContent="لا توجد محطات وقود نشطة مسجلة"
                          />
                        </Form.Item>
                      </Col>
                      <Col span={8}>
                        <Form.Item name="invoice_number" label="رقم الفاتورة">
                          <Input placeholder="رقم الفاتورة" />
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="liters" label="اللترات" rules={[{ required: true, message: 'أدخل كمية اللترات' }]}>
                          <Input type="number" min={0.01} step="0.01" />
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="total" label="التكلفة الإجمالية (ج.م)" rules={[{ required: true, message: 'أدخل التكلفة الإجمالية للسولار' }]}>
                          <Input type="number" min={0.01} step="0.01" />
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="payment_method" label="طريقة الدفع" initialValue="cash">
                          <Select>
                            <Option value="cash">نقدي</Option>
                            <Option value="bank_transfer">تحويل بنكي</Option>
                            <Option value="credit">آجل</Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="funding_source" label="مصدر المبلغ المدفوع" initialValue="company">
                          <Select>
                            <Option value="company">الشركة</Option>
                            <Option value="driver_custody">عهدة السائق</Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="amount_paid_at_purchase" label="المدفوع عند الشراء (ج.م)">
                          <InputNumber min={0} step={0.01} precision={2} style={{ width: '100%' }} placeholder="اتركه فارغًا لدفع الإجمالي" />
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="payment_date" label="تاريخ شراء السولار" initialValue={moment()}>
                          <DatePicker style={{ width: '100%' }} format="YYYY-MM-DD" />
                        </Form.Item>
                      </Col>
                    </Row>
                    <Form.Item name="notes" label="ملاحظات">
                      <Input.TextArea rows={2} placeholder="ملاحظات الفاتورة أو المحطة" />
                    </Form.Item>
                    <Button type="primary" htmlType="submit">حفظ معاملة السولار</Button>
                  </Form>
                )}
                <Table
                  size="small"
                  pagination={false}
                  rowKey="id"
                  locale={{ emptyText: 'لا توجد حركات سولار مسجلة' }}
                  dataSource={selectedJourney.fuel_transactions || []}
                  columns={[
                    { title: 'المحطة', dataIndex: 'station_name', key: 'station_name', render: (value) => value || 'غير محددة' },
                    { title: 'اللترات', dataIndex: 'liters', key: 'liters' },
                    { title: 'الإجمالي', dataIndex: 'total', key: 'total', render: (value) => `${value} ج.م` },
                    { title: 'المدفوع', dataIndex: 'amount_paid_at_purchase', key: 'amount_paid_at_purchase', render: (value) => `${value || 0} ج.م` },
                    { title: 'مصدر الدفع', dataIndex: 'funding_source_display', key: 'funding_source_display' },
                    { title: 'المتبقي', dataIndex: 'amount_due', key: 'amount_due', render: (value) => `${value || 0} ج.م` },
                    { title: 'طريقة الدفع', dataIndex: 'payment_method_display', key: 'payment_method_display' },
                    { title: 'الفاتورة', dataIndex: 'invoice_number', key: 'invoice_number', render: (value) => value || '-' },
                  ]}
                />
              </Card>
              <Card title="👨‍✈️ مستحقات السائق" size="small" style={{ marginBottom: 16 }}>
                <Row gutter={16}>
                  <Col span={8}><Statistic title="أجور الرحلات" value={selectedJourney.total_salaries || 0} suffix="ج.م" /></Col>
                  <Col span={8}><Statistic title="أجور الليالي" value={selectedJourney.night_allowance_total || 0} suffix="ج.م" /></Col>
                  <Col span={8}><Statistic title="إجمالي المستحقات" value={(Number(selectedJourney.total_salaries) || 0) + (Number(selectedJourney.night_allowance_total) || 0)} suffix="ج.م" /></Col>
                </Row>
              </Card>
              <Card title="💰 عهدة الجولة" size="small" style={{ marginBottom: 16 }}>
                <Row gutter={16}>
                  <Col span={8}><Statistic title="إجمالي العهدة" value={selectedJourney.total_custody ?? 0} suffix="ج.م" /></Col>
                  <Col span={8}><Statistic title="المصروفات النهائية" value={selectedJourney.total_expenses || 0} suffix="ج.م" /></Col>
                  <Col span={8}><Statistic title="المتبقي من العهدة بعد المصروفات" value={selectedJourney.total_advance_remaining || 0} suffix="ج.م" /></Col>
                </Row>
              </Card>
              <Card title="⛽ تشغيل الجراج" size="small" style={{ marginBottom: 16 }}>
                <Row gutter={16}>
                  <Col span={8}><Statistic title="تكلفة السولار" value={selectedJourney.total_fuel_cost || 0} suffix="ج.م" /></Col>
                  <Col span={8}><Statistic title="السلف" value={selectedJourney.total_advances || 0} suffix="ج.م" /></Col>
                  <Col span={8}><Statistic title="النولون للجراج" value={selectedJourney.total_nollon || 0} suffix="ج.م" /></Col>
                </Row>
              </Card>
              <Card title="نتيجة التسوية الحالية" size="small">
                <Statistic
                  title="المبلغ المحسوب للسائق"
                  value={selectedJourney.calculated_final_salary || 0}
                  suffix="ج.م"
                  valueStyle={{ color: Number(selectedJourney.calculated_final_salary) >= 0 ? '#389e0d' : '#cf1322' }}
                />
                <Alert
                  type="warning"
                  showIcon
                  message="اعتماد التسوية"
                  description="هذه نتيجة حسابية للعرض. اعتماد التسوية وترحيل أي رصيد يحتاجان إلى حركة مالية معتمدة في المرحلة المالية التالية."
                  style={{ marginTop: 16 }}
                />
                <Descriptions bordered column={2} style={{ marginTop: 16 }}>
                  <Descriptions.Item label="حالة التسوية">{settlement?.status_display || 'مسودة'}</Descriptions.Item>
                  <Descriptions.Item label="نتيجة السائق">
                    {settlement?.driver_result === 'driver_debit' ? 'السائق عليه' : settlement?.driver_result === 'balanced' ? 'متعادلة' : 'السائق له'}
                  </Descriptions.Item>
                  <Descriptions.Item label="للسائق">{settlement?.driver_due || 0} ج.م</Descriptions.Item>
                  <Descriptions.Item label="عليه / مرحل">{settlement?.driver_debit || 0} ج.م</Descriptions.Item>
                  <Descriptions.Item label="تاريخ التسوية">
                    {settlement?.approved_at
                      ? moment(settlement.approved_at).format('YYYY-MM-DD HH:mm')
                      : settlement?.created_at
                        ? moment(settlement.created_at).format('YYYY-MM-DD HH:mm')
                        : 'لم تتم التسوية بعد'}
                  </Descriptions.Item>
                </Descriptions>
                {settlement?.status === 'draft' && user?.role === 'manager' && (
                  <Button
                    type="primary"
                    icon={<CheckCircleOutlined />}
                    style={{ marginTop: 16 }}
                    onClick={async () => {
                      try {
                        const response = await journeyAPI.approveSettlement(selectedJourney.id);
                        setSettlement(response.data);
                        message.success('تم اعتماد تسوية السائق');
                      } catch (error) {
                        message.error(error.response?.data?.error || 'فشل في اعتماد التسوية');
                      }
                    }}
                  >
                    اعتماد تسوية السائق
                  </Button>
                )}
              </Card>
              {custodyOverview && (
                <Card title="سلسلة إثبات التسوية" size="small" style={{ marginTop: 16 }}>
                  <Descriptions bordered column={2}>
                    <Descriptions.Item label="حالة الجولة">
                      {custodyOverview.journey_status}
                    </Descriptions.Item>
                    <Descriptions.Item label="الإيصال">
                      {custodyOverview.receipt?.document_number || 'لم يُنشأ بعد'}
                    </Descriptions.Item>
                    <Descriptions.Item label="حدث التسوية">
                      {custodyOverview.event ? 'مسجل' : 'غير مسجل'}
                    </Descriptions.Item>
                    <Descriptions.Item label="التدقيق">
                      {custodyOverview.audit?.length ? `${custodyOverview.audit.length} سجل` : 'لا يوجد'}
                    </Descriptions.Item>
                  </Descriptions>
                </Card>
              )}
            </TabPane>
            <TabPane tab="المستندات" key="documents">
              <Card title="🎟️ كارت الجولة" size="small">
                <Descriptions bordered column={1}>
                  <Descriptions.Item label="حالة الطباعة">
                    {selectedJourney.trip_card?.is_printed ? 'تمت الطباعة' : 'لم تتم الطباعة'}
                  </Descriptions.Item>
                  <Descriptions.Item label="حالة الإرجاع">
                    {selectedJourney.trip_card?.is_returned ? 'تم إرجاع الكارت' : 'لم يُرجع الكارت'}
                  </Descriptions.Item>
                </Descriptions>
                <Space style={{ marginTop: 16 }}>
                  <Button icon={<PrinterOutlined />} onClick={() => handleShowTripCardPreview(selectedJourney)}>
                    معاينة وطباعة الكارت
                  </Button>
                  <Button onClick={() => handleReturnCard(selectedJourney.id)}>
                    تسجيل إرجاع الكارت
                  </Button>
                </Space>
              </Card>
            </TabPane>
            <TabPane tab="الرحلات" key="legs">
              <div style={{ marginBottom: 16 }}>
                <Space wrap>
                  <h3 style={{ margin: 0 }}>المشاوير الفرعية</h3>
                  {selectedJourney.status === 'on_way' && (
                    <Button 
                      type="primary" 
                      size="large"
                      icon={<PlusOutlined />}
                      onClick={handleOpenAddLegForm}
                      style={{ 
                        backgroundColor: '#52c41a',
                        borderColor: '#52c41a',
                        fontWeight: 'bold'
                      }}
                    >
                      + إضافة مشوار فرعي
                    </Button>
                  )}
                  {selectedJourney.status !== 'on_way' && (
                    <Tag color="red">المشوار مقفول - مش هتقدر تضيف مشاوير جديدة</Tag>
                  )}
                </Space>
              </div>
              
              {showAddLegForm && selectedJourney.status === 'on_way' && (
                <Card 
                  title="🛣️ إضافة مشوار فرعي جديد" 
                  size="small" 
                  style={{ 
                    marginBottom: 16,
                    backgroundColor: '#f0f5ff',
                    border: '2px solid #1890ff'
                  }}
                  extra={
                    <Button 
                      type="text"
                      onClick={() => {
                        setShowAddLegForm(false);
                        legForm.resetFields();
                      }}
                    >
                      ✕
                    </Button>
                  }
                >
                  <JourneyLegForm
                    key={`${selectedJourney.id}-${selectedJourney.legs?.length || 0}`}
                    form={legForm}
                    journey={selectedJourney}
                    branches={branches}
                    companies={legCompanies}
                    routes={legRoutes}
                    onFinish={handleAddLeg}
                    onCancel={() => {
                      setShowAddLegForm(false);
                      legForm.resetFields();
                    }}
                  />
                </Card>
              )}
              
              <Table
                dataSource={selectedJourney.legs}
                rowKey="id"
                pagination={false}
                size="small"
                sticky={{ offsetHeader: 0 }}
                columns={[
                  { 
                    title: '#', 
                    dataIndex: 'sequence_number',
                    width: 50,
                    render: (val) => <strong>{val}</strong>
                  },
                  {
                    title: 'تاريخ الرحلة',
                    dataIndex: 'leg_date',
                    width: 120,
                    render: (date) => date ? moment(date).format('DD/MM/YYYY') : '—',
                  },
                  { 
                    title: 'من', 
                    dataIndex: 'from_location',
                    render: (val) => <span style={{ fontWeight: 'bold' }}>{val}</span>
                  },
                  { 
                    title: 'إلى', 
                    dataIndex: 'to_location',
                    render: (val) => <span style={{ fontWeight: 'bold' }}>{val}</span>
                  },
                  { 
                    title: 'المسافة', 
                    dataIndex: 'distance_km', 
                    render: (val) => <span style={{ color: '#1890ff', fontWeight: 'bold' }}>{val} كم</span>,
                    width: 100
                  },
                  { 
                    title: 'الراتب', 
                    dataIndex: 'salary', 
                    render: (val) => <span style={{ color: '#52c41a', fontWeight: 'bold' }}>{val} ج.م</span>,
                    width: 100
                  },
                  { 
                    title: 'النولون', 
                    dataIndex: 'nollon', 
                    render: (val) => <span style={{ color: '#722ed1', fontWeight: 'bold' }}>{val || 0} ج.م</span>,
                    width: 100
                  },
                  { 
                    title: 'العهدة', 
                    dataIndex: 'advance_amount', 
                    render: (val) => <span style={{ color: '#f5222d', fontWeight: 'bold' }}>{val || 0} ج.م</span>,
                    width: 90
                  },
                  { 
                    title: 'المصروفات', 
                    dataIndex: 'expenses', 
                    render: (val, record) => (
                      <Space direction="vertical" size={4}>
                        <span style={{ color: '#fa8c16', fontWeight: 'bold' }}>
                          {(Number(val || 0) - Number(record.scale_expenses || 0)).toFixed(2)} ج.م
                        </span>
                        <Tag color={record.expenses_recorded ? 'green' : 'red'}>
                          {record.expenses_recorded ? 'تم التسجيل' : 'لم تسجل'}
                        </Tag>
                      </Space>
                    ),
                    width: 100
                  },
                  {
                    title: 'مصاريف الميزان',
                    dataIndex: 'scale_expenses',
                    render: (value) => `${Number(value || 0).toFixed(2)} ج.م`,
                    width: 130,
                  },
                  {
                    title: 'إجراء المصروفات',
                    key: 'expenses_action',
                    width: 150,
                    render: (_, record) => selectedJourney.status === 'on_way' ? (
                      <Button
                        size="small"
                        type={record.expenses_recorded ? 'default' : 'primary'}
                        icon={record.expenses_recorded ? <CheckCircleOutlined /> : <PlusOutlined />}
                        onClick={() => openLegExpensesModal(record)}
                      >
                        {record.expenses_recorded ? 'تعديل المصروفات' : 'تسجيل المصروفات'}
                      </Button>
                    ) : '—',
                  },
                  {
                    title: 'تصحيح المدير',
                    key: 'manager_correction',
                    width: 150,
                    render: (_, record) => (user?.role === 'manager' || user?.is_staff) ? (
                      <Button size="small" type="primary" danger onClick={() => openLegCorrection(record)}>
                        تصحيح محاسبي
                      </Button>
                    ) : '—',
                  },
                  {
                    title: 'النوع', 
                    dataIndex: 'trip_type', 
                    render: (val) => (
                      <Tag color={val === 'company' ? 'blue' : 'orange'}>
                        {val === 'company' ? '🏢 شركة' : '🚗 خاص'}
                      </Tag>
                    ),
                    width: 100
                  },
                ]}
                scroll={{ x: 'max-content', y: 420 }}
              />
            </TabPane>
            <TabPane tab="الصيانة" key="maintenance">
              <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h3 style={{ margin: 0 }}>سجل صيانة المركبة</h3>
                  <p style={{ margin: 0, color: '#666' }}>عرض الصيانة المرتبطة بالمركبة الحالية وأوامر استخدام قطع الغيار.</p>
                </div>
                <Button
                  type="primary"
                  onClick={() => loadMaintenanceData(selectedJourney.vehicle)}
                  icon={<ReloadOutlined />}
                >
                  تحديث بيانات الصيانة
                </Button>
              </div>
              {maintenanceHistory.length === 0 ? (
                <Alert
                  type="info"
                  showIcon
                  message="لا توجد سجلات صيانة لهذا المركبة بعد"
                  style={{ marginBottom: 16 }}
                />
              ) : (
                <Table
                  dataSource={maintenanceHistory}
                  rowKey="id"
                  pagination={false}
                  size="small"
                  columns={[
                    { title: '#', dataIndex: 'id', width: 60 },
                    { title: 'التاريخ', dataIndex: 'performed_at', render: (date) => date ? moment(date).format('YYYY-MM-DD') : 'غير معروف' },
                    { title: 'نوع الصيانة', dataIndex: 'maintenance_type' },
                    { title: 'الوصف', dataIndex: 'notes', ellipsis: true },
                    { title: 'الحالة', dataIndex: 'status', render: (status) => (
                      <Tag color={status === 'completed' ? 'green' : 'orange'}>
                        {status === 'completed' ? 'مكتملة' : 'قيد المعالجة'}
                      </Tag>
                    )},
                    {
                      title: 'الإجراءات',
                      key: 'actions',
                      render: (_, record) => (
                        <Button
                          type="primary"
                          size="small"
                          onClick={() => handleOpenUsageModal(record)}
                        >
                          استخدام قطع الغيار
                        </Button>
                      ),
                    },
                  ]}
                  scroll={{ x: 'max-content' }}
                />
              )}
            </TabPane>
            <TabPane tab="السلف" key="advances">
              <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h3 style={{ margin: 0 }}>سجل السلف</h3>
                  <p style={{ margin: 0, color: '#666' }}>إضافة سلفة جديدة مع التاريخ والمبلغ والفرع.</p>
                </div>
                <Button type="primary" icon={<PlusOutlined />} onClick={() => setAdvanceFormVisible(true)}>
                  إضافة سلفة
                </Button>
              </div>

              {advanceFormVisible && (
                <Card size="small" style={{ marginBottom: 16 }}>
                  <Form form={advanceForm} layout="vertical" onFinish={handleAddAdvance}>
                    <Row gutter={16}>
                      <Col span={6}>
                        <Form.Item name="driver" label="السائق" initialValue={selectedJourney?.driver || undefined}>
                          <Select placeholder="اختر السائق" allowClear>
                            {availableDrivers.map((driver) => (
                              <Option key={driver.id} value={driver.id}>{driver.user?.username || driver.username || driver.name}</Option>
                            ))}
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="amount" label="المبلغ (ج.م)" rules={[{ required: true, message: 'أدخل المبلغ' }]}>
                          <Input type="number" placeholder="مثال: 500" />
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="given_at" label="تاريخ التسليم" initialValue={moment()}>
                          <DatePicker showTime format="YYYY-MM-DD HH:mm" style={{ width: '100%' }} />
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item name="branch" label="الفرع">
                          <Select placeholder="اختر الفرع" allowClear>
                            {branches.map((branch) => (
                              <Option key={branch.id} value={branch.id}>
                                {branch.name} - المتبقي {branch.remaining_custody} ج.م
                              </Option>
                            ))}
                          </Select>
                        </Form.Item>
                      </Col>
                    </Row>
                    <Form.Item name="reason" label="السبب" rules={[{ required: true, message: 'أدخل سبب السلفة' }]}>
                      <Input.TextArea rows={3} placeholder="اكتب سبب السلفة" />
                    </Form.Item>
                    <Space>
                      <Button type="primary" htmlType="submit">حفظ السلفة</Button>
                      <Button onClick={() => { setAdvanceFormVisible(false); advanceForm.resetFields(); }}>إلغاء</Button>
                    </Space>
                  </Form>
                </Card>
              )}

              <Table
                dataSource={selectedJourney.advances}
                rowKey="id"
                pagination={false}
                size="small"
                columns={[
                  { title: 'المبلغ', dataIndex: 'amount', render: (val) => `${val} ج.م` },
                  { title: 'السبب', dataIndex: 'reason' },
                  { title: 'الفرع', dataIndex: 'branch_name', render: (val) => val || '—' },
                  { title: 'تم الخصم', dataIndex: 'is_deducted', render: (val) => val ? 'نعم' : 'لا' },
                  { title: 'تاريخ التسليم', dataIndex: 'given_at', render: (val) => moment(val).format('YYYY-MM-DD HH:mm') },
                ]}
              />
            </TabPane>
             {selectedJourney.status === 'on_way' && (
               <TabPane tab="🚫 إلغاء الجولة" key="close">
                 <div style={{ marginTop: 16 }}>
                   <Alert
                     message="تحذير"
                     description="سيتم إلغاء هذه الجولة نهائياً ولا يمكن التراجع عن هذا الإجراء. استخدم زر 'إنهاء الجولة' عند عودة السائق لإتمام الجولة بشكل طبيعي وتسجيلها كمكتملة."
                     type="error"
                     showIcon
                     style={{ marginBottom: 16 }}
                   />
                   <Form form={closeForm} layout="vertical" onFinish={handleCloseJourney}>
                     <Row gutter={16}>
                      <Col span={8}>
                        <Form.Item
                          name="close_date"
                          label="تاريخ الإغلاق"
                          rules={[{ required: true, message: 'اختر تاريخ الإغلاق' }]}
                        >
                          <DatePicker format="YYYY-MM-DD" style={{ width: '100%' }} />
                        </Form.Item>
                      </Col>
                             <Col span={12}>
                         <Form.Item
                           name="driver_status"
                           label="حالة السائق"
                           rules={[{ required: true, message: 'الرجاء اختيار حالة السائق' }]}
                         >
                           <Select>
                             <Option value="available">متاح</Option>
                             <Option value="leave">إجازة</Option>
                             <Option value="sick_leave">إجازة مرضية</Option>
                           </Select>
                         </Form.Item>
                       </Col>
                       <Col span={12}>
                         <Form.Item
                           name="vehicle_status"
                           label="حالة المركبة"
                           rules={[{ required: true, message: 'الرجاء اختيار حالة المركبة' }]}
                         >
                           <Select onChange={(value) => setVehicleStatusClose(value)}>
                             <Option value="in_garage">في الجراج</Option>
                             <Option value="in_maintenance">في الصيانة</Option>
                           </Select>
                         </Form.Item>
                       </Col>
                     </Row>
                     
                     {vehicleStatusClose === 'in_maintenance' && (
                       <Alert
                         message="🔧 عند اختيار 'في الصيانة' يجب عليك:
                         1. اختيار نوع العطل
                         2. إدخال وصف تفصيلي للصيانة المطلوبة"
                         type="warning"
                         showIcon
                         style={{ marginBottom: 16 }}
                       />
                     )}
                     
                     {vehicleStatusClose === 'in_maintenance' && (
                       <>
                         <Row gutter={16}>
                          <Col span={8}>
                            <Form.Item
                              name="close_date"
                              label="تاريخ الإغلاق"
                              rules={[{ required: true, message: 'اختر تاريخ الإغلاق' }]}
                            >
                              <DatePicker format="YYYY-MM-DD" style={{ width: '100%' }} />
                            </Form.Item>
                          </Col>
                           <Col span={12}>
                             <Form.Item
                               name="defect_type"
                               label="نوع العطل"
                               rules={vehicleStatusClose === 'in_maintenance' ? [
                                 { required: true, message: 'نوع العطل مطلوب عند اختيار الصيانة' }
                               ] : []}
                             >
                               <Select placeholder="اختر نوع العطل">
                                 <Option value="engine">🚙 محرك</Option>
                                 <Option value="transmission">⚙️ ناقل حركة</Option>
                                 <Option value="suspension">🔧 تعليق</Option>
                                 <Option value="brakes">🛑 فرامل</Option>
                                 <Option value="electrical">⚡ كهربائي</Option>
                                 <Option value="tires">🛞 إطارات</Option>
                                 <Option value="other">📋 أخرى</Option>
                               </Select>
                             </Form.Item>
                           </Col>
                           <Col span={12}>
                             <Form.Item
                               name="maintenance_notes"
                               label="وصف الصيانة المطلوبة"
                               rules={vehicleStatusClose === 'in_maintenance' ? [
                                 { required: true, message: 'وصف الصيانة مطلوب عند اختيار الصيانة' },
                                 { min: 10, message: 'يجب أن يكون الوصف 10 أحرف على الأقل' }
                               ] : []}
                             >
                               <Input.TextArea 
                                 rows={3}
                                 placeholder="أدخل وصفاً تفصيلياً للمشاكل والصيانة المطلوبة"
                               />
                             </Form.Item>
                           </Col>
                         </Row>
                       </>
                     )}
                     
                     <Row gutter={16}>
                       <Col span={24}>
                         <Form.Item name="close_reason" label="سبب الإغلاق">
                           <Input.TextArea rows={3} placeholder="أدخل سبب إغلاق الجولة" />
                         </Form.Item>
                       </Col>
                     </Row>
                     <Form.Item>
                       <Space>
                         <Button
                           type="primary"
                           danger
                           htmlType="submit"
                           icon={<CloseCircleOutlined />}
                           size="large"
                         >
                           تأكيد الإغلاق النهائي
                         </Button>
                         <Button
                           onClick={() => {
                             closeForm.resetFields();
                           }}
                         >
                           إعادة تعيين
                         </Button>
                       </Space>
                     </Form.Item>
                   </Form>
                 </div>
               </TabPane>
             )}
           </Tabs>
        )}
      </Modal>

      {/* Journey Report Modal - Show Totals */}
      <Modal
        title={`📊 تقرير الجولة ${journeyTotals?.journey_number || ''}`}
        open={reportModalVisible}
        onCancel={() => {
          setReportModalVisible(false);
          setJourneyTotals(null);
        }}
        width={1000}
        footer={[
          <Button key="close" onClick={() => {
            setReportModalVisible(false);
            setJourneyTotals(null);
          }}>
            إغلاق
          </Button>,
            <Button key="export" onClick={exportReportCSV} disabled={!journeyTotals}>
              ⤓ تصدير CSV
            </Button>,
            <Button 
              key="end" 
              type="primary"
              disabled={!areLegExpensesRecorded(journeyTotals?.legs)}
              onClick={() => {
                setEndJourneyModalVisible(true);
              }}
            >
              ✅ إنهاء الجولة
            </Button>
        ]}
      >
        {reportLoading ? (
          <Spin />
        ) : journeyTotals ? (
          <div style={{ textAlign: 'right' }}>
            <Alert
              type={areLegExpensesRecorded(journeyTotals.legs) ? 'success' : 'warning'}
              showIcon
              style={{ marginBottom: 16 }}
              message={`إجمالي المصروفات المسجلة: ${getLegExpensesTotal(journeyTotals.legs).toFixed(2)} ج.م`}
              description={areLegExpensesRecorded(journeyTotals.legs)
                ? 'تم تسجيل المصروفات لكل الرحلات.'
                : 'لا يمكن إنهاء الرحلة حتى تسجيل المصروفات لكل صف، بما فيها الرحلة الأساسية.'}
            />
            {/* Summary Cards */}
            <Row gutter={16} style={{ marginBottom: 20 }}>
              <Col span={12}>
                <Statistic 
                  title="السائق" 
                  value={journeyTotals.driver_name}
                />
              </Col>
              <Col span={12}>
                <Statistic 
                  title="المركبة" 
                  value={journeyTotals.vehicle_plate}
                />
              </Col>
            </Row>

            {/* Totals Cards */}
            <Card title="الإجماليات" style={{ marginBottom: 20 }}>
              <Row gutter={16}>
                <Col span={8}>
                  <Statistic 
                    title="إجمالي المسافة (كم)" 
                    value={journeyTotals.total_distance}
                    suffix="km"
                  />
                </Col>
                <Col span={8}>
                  <Statistic 
                    title="إجمالي الرواتب" 
                    value={journeyTotals.total_salaries}
                    prefix="ج.م "
                  />
                </Col>
                <Col span={8}>
                  <Statistic 
                    title="إجمالي المصروفات" 
                    value={journeyTotals.total_expenses}
                    prefix="ج.م "
                  />
                </Col>
              </Row>
              <Row gutter={16} style={{ marginTop: 16 }}>
                <Col span={8}>
                  <Statistic 
                    title="إجمالي السولار" 
                    value={journeyTotals.total_fuel_cost}
                    prefix="ج.م "
                  />
                </Col>
                <Col span={8}>
                  <Statistic 
                    title="إجمالي العهدة" 
                    value={journeyTotals.total_custody ?? journeyTotals.total_advance_remaining}
                    prefix="ج.م "
                  />
                </Col>
                <Col span={8}>
                  <Statistic 
                    title="المتبقي من العهدة بعد المصروفات" 
                    value={journeyTotals.total_advance_remaining}
                    prefix="ج.م "
                  />
                </Col>
                <Col span={8}>
                  <Statistic 
                    title="النولون (للجراج)" 
                    value={journeyTotals.total_nollon}
                    prefix="ج.م "
                  />
                </Col>
              </Row>
              <Row gutter={16} style={{ marginTop: 16 }}>
                <Col span={12}>
                  <Statistic 
                    title="عدد الليالي" 
                    value={journeyTotals.nights_count}
                    suffix=" ليلة"
                  />
                </Col>
                <Col span={12}>
                  <Statistic 
                    title="بدل الليل الإجمالي" 
                    value={journeyTotals.night_allowance_total}
                    prefix="ج.م "
                  />
                </Col>
              </Row>
            </Card>

            {/* Final Salary */}
            <Alert 
              message={`الراتب النهائي للسائق: ج.م ${journeyTotals.calculated_final_salary}`}
              type="success"
              showIcon
              style={{ marginBottom: 20, fontSize: 16, fontWeight: 'bold' }}
            />

            {/* Legs Details Table */}
            <Card title="تفاصيل المشاوير الفرعية">
              <Table
                dataSource={journeyTotals.legs || []}
                columns={[
                  {
                    title: 'التاريخ',
                    dataIndex: 'leg_date',
                    key: 'leg_date',
                    render: (date) => moment(date).format('YYYY-MM-DD')
                  },
                  {
                    title: 'من',
                    dataIndex: 'from_location',
                    key: 'from_location'
                  },
                  {
                    title: 'إلى',
                    dataIndex: 'to_location',
                    key: 'to_location'
                  },
                  {
                    title: 'المسافة (كم)',
                    dataIndex: 'distance_km',
                    key: 'distance_km'
                  },
                  {
                    title: 'الراتب',
                    dataIndex: 'salary',
                    key: 'salary',
                    render: (salary) => `ج.م ${salary}`
                  },
                  {
                    title: 'النولون',
                    dataIndex: 'nollon',
                    key: 'nollon',
                    render: (nollon) => `ج.م ${nollon || 0}`
                  },
                  {
                    title: 'العهدة',
                    dataIndex: 'advance_amount',
                    key: 'advance_amount',
                    render: (advanceAmount) => `ج.م ${advanceAmount || 0}`
                  },
                  {
                    title: 'المصروفات',
                    dataIndex: 'expenses',
                    key: 'expenses',
                    render: (expenses) => `ج.م ${expenses || 0}`
                  },
                  {
                    title: 'بيان المصروفات',
                    key: 'expense_statement',
                    render: (_, leg) => `${leg.from_location || ''} → ${leg.to_location || ''} / ${leg.leg_date || ''}`,
                  },
                ]}
                pagination={false}
                rowKey="id"
                sticky={{ offsetHeader: 0 }}
                scroll={{ x: 'max-content', y: 420 }}
              />
            </Card>
          </div>
        ) : null}
      </Modal>

      <Modal
        title="تصحيح محاسبي للرحلة الفرعية"
        open={legCorrectionModalVisible}
        onCancel={() => {
          setLegCorrectionModalVisible(false);
          setSelectedLegForCorrection(null);
          legCorrectionForm.resetFields();
        }}
        onOk={() => legCorrectionForm.submit()}
        okText="اعتماد التصحيح"
        cancelText="إلغاء"
        width={620}
      >
        <Alert
          type="warning"
          showIcon
          message="التصحيح يعيد حساب العهدة والمصروفات ويُسجل سبب التعديل في سجل التدقيق."
          style={{ marginBottom: 16 }}
        />
        <Form form={legCorrectionForm} layout="vertical" onFinish={handleLegCorrection}>
          <Form.Item name="reason" label="سبب التصحيح" rules={[{ required: true, message: 'أدخل سبب التصحيح' }]}>
            <Input.TextArea rows={3} placeholder="اشرح سبب التصحيح المحاسبي" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}><Form.Item name="leg_date" label="تاريخ الرحلة"><DatePicker style={{ width: '100%' }} format="YYYY-MM-DD" /></Form.Item></Col>
            <Col span={12}><Form.Item name="start_date" label="بداية الرحلة"><DatePicker showTime style={{ width: '100%' }} format="YYYY-MM-DD HH:mm" /></Form.Item></Col>
            <Col span={12}><Form.Item name="from_location" label="من"><Input /></Form.Item></Col>
            <Col span={12}><Form.Item name="to_location" label="إلى"><Input /></Form.Item></Col>
            <Col span={12}><Form.Item name="branch" label="الفرع"><Select options={branches.map((branch) => ({ value: branch.id, label: branch.name }))} /></Form.Item></Col>
            <Col span={12}><Form.Item name="distance_km" label="المسافة"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item></Col>
            <Col span={12}><Form.Item name="salary" label="الأجرة"><InputNumber min={0} precision={2} style={{ width: '100%' }} /></Form.Item></Col>
            <Col span={12}><Form.Item name="nollon" label="النولون"><InputNumber min={0} precision={2} style={{ width: '100%' }} /></Form.Item></Col>
            <Col span={12}><Form.Item name="advance_amount" label="العهدة"><InputNumber min={0} precision={2} style={{ width: '100%' }} /></Form.Item></Col>
            <Col span={24}><Form.Item name="expenses" label="المصروفات"><InputNumber min={0} precision={2} style={{ width: '100%' }} /></Form.Item></Col>
          </Row>
        </Form>
      </Modal>

      <Modal
        title={`تسجيل مصروفات الرحلة رقم ${selectedLegForExpenses?.sequence_number || ''}`}
        open={legExpensesModalVisible}
        onCancel={() => {
          setLegExpensesModalVisible(false);
          setSelectedLegForExpenses(null);
          legExpensesForm.resetFields();
        }}
        onOk={handleRecordLegExpenses}
        confirmLoading={savingLegExpenses}
        okText="حفظ المصروفات"
        cancelText="إلغاء"
      >
        <Form form={legExpensesForm} layout="vertical">
          <Alert
            type="info"
            showIcon
            style={{ marginBottom: 16 }}
            message="يمكن تسجيل 0.00 إذا لم توجد مصروفات. التسجيل الصريح مطلوب للسماح بإنهاء الرحلة."
          />
          <Form.Item
            name="amount"
            label="مصروفات تانية (من غير الميزان) (ج.م)"
            rules={[{ required: true, message: 'أدخل قيمة المصروفات، ويمكن أن تكون صفراً' }]}
          >
            <InputNumber min={0} precision={2} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item
            name="scale_expenses"
            label="مصاريف الميزان (ج.م)"
            rules={[{ required: true, message: 'أدخل مصاريف الميزان، أو صفر إذا لم توجد مصاريف' }]}
          >
            <InputNumber min={0} precision={2} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      {/* End Journey Modal */}
      <Modal
        title="✅ إنهاء الجولة"
        open={endJourneyModalVisible}
        onCancel={() => setEndJourneyModalVisible(false)}
        footer={[
          <Button 
            key="back" 
            onClick={() => setEndJourneyModalVisible(false)}
          >
            إلغاء
          </Button>,
          <Button 
            key="submit" 
            type="primary"
            loading={loading}
            disabled={!areLegExpensesRecorded(journeyTotals?.legs || selectedJourney?.legs)}
            onClick={handleEndJourneyWithReport}
          >
            إنهاء الجولة ✅
          </Button>
        ]}
      >
        <Form
          form={endForm}
          layout="vertical"
        >
          <Alert
            type={areLegExpensesRecorded(journeyTotals?.legs || selectedJourney?.legs) ? 'success' : 'warning'}
            showIcon
            style={{ marginBottom: 16 }}
            message={`إجمالي المصروفات المسجلة: ${getLegExpensesTotal(journeyTotals?.legs || selectedJourney?.legs).toFixed(2)} ج.م`}
            description="يُحتسب الإجمالي تلقائياً من مصروفات الرحلات. لا حاجة لإدخاله مرة أخرى."
          />
            <Form.Item
            name="close_date"
            label="تاريخ الإنهاء"
            rules={[{ required: true, message: 'تاريخ الإنهاء مطلوب' }]}
          >
            <DatePicker format="YYYY-MM-DD" style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item
            name="driver_status"
            label="حالة السائق"
            rules={[{ required: true, message: 'حالة السائق مطلوبة' }]}
          >
            <Select placeholder="اختر حالة السائق">
              <Option value="available">متاح ✅</Option>
              <Option value="leave">إجازة 🏖️</Option>
              <Option value="sick_leave">إجازة مرضية 🏥</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="vehicle_status"
            label="حالة المركبة"
            rules={[{ required: true, message: 'حالة المركبة مطلوبة' }]}
          >
            <Select 
              placeholder="اختر حالة المركبة"
              onChange={setVehicleStatusEnd}
            >
              <Option value="in_garage">في الجراج ✅</Option>
              <Option value="in_maintenance">في الصيانة 🔧</Option>
            </Select>
          </Form.Item>

          {vehicleStatusEnd === 'in_maintenance' && (
            <>
              <Form.Item
                name="defect_type"
                label="نوع العطل"
                rules={[{ required: true, message: 'نوع العطل مطلوب' }]}
              >
                <Select placeholder="اختر نوع العطل">
                  <Option value="engine">محرك 🚙</Option>
                  <Option value="transmission">ناقل حركة ⚙️</Option>
                  <Option value="suspension">تعليق 🔧</Option>
                  <Option value="brakes">فرامل 🛑</Option>
                  <Option value="electrical">كهربائي ⚡</Option>
                  <Option value="tires">إطارات 🛞</Option>
                  <Option value="other">أخرى 📋</Option>
                </Select>
              </Form.Item>

              <Form.Item
                name="maintenance_notes"
                label="وصف الصيانة"
                rules={[{ required: true, message: 'الوصف مطلوب' }]}
              >
                <Input.TextArea 
                  rows={3}
                  placeholder="أدخل وصفاً تفصيلياً"
                />
              </Form.Item>
            </>
          )}
        </Form>
      </Modal>

      {/* Usage Modal for Spare Parts on Maintenance */}
      <Modal
        title={`استخدام قطع الغيار للصيانة ${selectedMaintenance ? `#${selectedMaintenance.id}` : ''}`}
        open={usageModalVisible}
        onCancel={() => {
          setUsageModalVisible(false);
          setSelectedMaintenance(null);
          setMaintenanceUsages([]);
          usageForm.resetFields();
        }}
        width={700}
        footer={[
          <Button
            key="cancel"
            onClick={() => {
              setUsageModalVisible(false);
              setSelectedMaintenance(null);
              setMaintenanceUsages([]);
              usageForm.resetFields();
            }}
          >
            إلغاء
          </Button>,
          <Button
            key="save"
            type="primary"
            onClick={handleCreateMaintenanceUsage}
          >
            حفظ الاستخدام
          </Button>
        ]}
      >
        <Form
          form={usageForm}
          layout="vertical"
          onFinish={handleCreateMaintenanceUsage}
        >
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="spare_part"
                label="قطعة الغيار"
                rules={[{ required: true, message: 'اختر قطعة الغيار' }]}
              >
                <Select placeholder="اختر قطعة الغيار">
                  {spareParts.map(part => (
                    <Option key={part.id} value={part.id}>
                      {part.code} - {part.name}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="warehouse"
                label="المخزن"
                rules={[{ required: true, message: 'اختر المخزن' }]}
              >
                <Select placeholder="اختر المخزن">
                  {warehouses.map(warehouse => (
                    <Option key={warehouse.id} value={warehouse.id}>
                      {warehouse.name}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="quantity_used"
                label="الكمية المستخدمة"
                rules={[{ required: true, message: 'أدخل الكمية المستخدمة' }]}
              >
                <Input type="number" min={1} placeholder="الكمية" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="unit_cost"
                label="تكلفة الوحدة"
                rules={[{ required: true, message: 'أدخل تكلفة الوحدة' }]}
              >
                <Input type="number" min={0} step="0.01" placeholder="ج.م" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="التكلفة الإجمالية">
            <Input
              value={(() => {
                const qty = usageForm.getFieldValue('quantity_used') || 0;
                const unit = usageForm.getFieldValue('unit_cost') || 0;
                return (qty * unit).toFixed(2);
              })()}
              disabled
            />
          </Form.Item>
        </Form>

        <Card title="سجلات استخدام قطع الغيار" style={{ marginTop: 16 }}>
          {maintenanceUsages.length === 0 ? (
            <Alert type="info" showIcon message="لا توجد استخدامات مسجلة بعد لهذه الصيانة" />
          ) : (
            <Table
              dataSource={maintenanceUsages}
              rowKey="id"
              pagination={false}
              size="small"
              columns={[
                { title: 'القطعة', dataIndex: 'spare_part_name' },
                { title: 'المخزن', dataIndex: 'warehouse_name' },
                { title: 'الكمية', dataIndex: 'quantity_used' },
                { title: 'تكلفة الوحدة', dataIndex: 'unit_cost', render: (val) => `ج.م ${val}` },
                { title: 'الإجمالي', dataIndex: 'total_cost', render: (val) => `ج.م ${val}` },
                { title: 'تاريخ الاستخدام', dataIndex: 'usage_date', render: (val) => moment(val).format('YYYY-MM-DD HH:mm') },
              ]}
            />
          )}
        </Card>
      </Modal>

      {/* Trip Card Preview Modal */}
      <TripCardPreview
        open={tripCardPreviewVisible}
        journey={selectedJourney}
        onPrint={handlePrintCard}
        onCancel={() => setTripCardPreviewVisible(false)}
        loading={printCardLoading}
        onAddLeg={handleAddLeg}
        legCompanies={legCompanies}
        legRoutes={legRoutes}
        branches={branches}
      />
    </div>
  );
};

export default Journeys;
