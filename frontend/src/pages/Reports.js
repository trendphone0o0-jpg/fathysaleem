import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Card,
  Row,
  Col,
  DatePicker,
  Button,
  Table,
  Statistic,
  Select,
  Spin,
  Space,
  Empty,
  message,
} from 'antd';
import { branchAPI, downloadExport, reportAPI } from '../services/api';
import moment from 'moment';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
} from 'recharts';

const { RangePicker } = DatePicker;
const { Option } = Select;

const Reports = ({ user }) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedReport = ['summary', 'drivers', 'vehicles', 'route_fuel', 'vehicle_cost', 'financial', 'branch_custody'].includes(searchParams.get('type'))
    ? searchParams.get('type')
    : 'summary';
  const [loading, setLoading] = useState(false);
  const [dateRange, setDateRange] = useState([
    moment().startOf('month'),
    moment().endOf('month'),
  ]);
  const [journeySummary, setJourneySummary] = useState(null);
  const [driverPerformance, setDriverPerformance] = useState([]);
  const [vehicleUsage, setVehicleUsage] = useState([]);
  const [routeFuelEfficiency, setRouteFuelEfficiency] = useState([]);
  const [vehicleMaintenanceCosts, setVehicleMaintenanceCosts] = useState([]);
  const [financialData, setFinancialData] = useState(null);
  const [branchCustodyData, setBranchCustodyData] = useState(null);
  const [branches, setBranches] = useState([]);
  const [branchFilter, setBranchFilter] = useState('all');
  const [activeReport, setActiveReport] = useState(requestedReport);

  useEffect(() => {
    setActiveReport(requestedReport);
  }, [requestedReport]);

  useEffect(() => {
    fetchReports();
  }, [dateRange, activeReport, branchFilter]);

  useEffect(() => {
    if (activeReport !== 'branch_custody' || branches.length) return;
    branchAPI.getBranches()
      .then((response) => setBranches(response.data.results || response.data))
      .catch((error) => {
        console.error('Failed to fetch branches for custody report:', error);
        message.error(error.response?.data?.detail || 'تعذر تحميل قائمة الفروع');
      });
  }, [activeReport, branches.length]);

  const handleReportChange = (report) => {
    setSearchParams({ type: report });
  };

  const fetchReports = async () => {
    setLoading(true);
    try {
      const params = {
        start_date: dateRange[0].format('YYYY-MM-DD'),
        end_date: dateRange[1].format('YYYY-MM-DD'),
      };
      if (activeReport === 'branch_custody' && branchFilter !== 'all') {
        params.branch_id = branchFilter;
      }

      switch (activeReport) {
        case 'summary':
          const summaryResponse = await reportAPI.getJourneySummary(params);
          setJourneySummary(summaryResponse.data);
          break;
        case 'drivers':
          const driverResponse = await reportAPI.getDriverPerformance(params);
          setDriverPerformance(driverResponse.data);
          break;
        case 'vehicles':
          const vehicleResponse = await reportAPI.getVehicleUsage(params);
          setVehicleUsage(vehicleResponse.data);
          break;
        case 'route_fuel':
          const routeFuelResponse = await reportAPI.getRouteFuelEfficiency(params);
          setRouteFuelEfficiency(routeFuelResponse.data);
          break;
        case 'vehicle_cost':
          const vehicleCostResponse = await reportAPI.getVehicleMaintenanceCosts(params);
          setVehicleMaintenanceCosts(vehicleCostResponse.data);
          break;
        case 'financial':
          const financialResponse = await reportAPI.getFinancial(params);
          setFinancialData(financialResponse.data);
          break;
        case 'branch_custody':
          const branchCustodyResponse = await reportAPI.getBranchCustody(params);
          setBranchCustodyData(branchCustodyResponse.data);
          break;
      }
    } catch (error) {
      console.error('Failed to fetch reports:', error);
      message.error(error.response?.data?.detail || error.message || 'تعذر تحميل التقرير');
    } finally {
      setLoading(false);
    }
  };

  const driverColumns = [
    {
      title: 'السائق',
      dataIndex: 'driver_name',
      key: 'driver_name',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'عدد الرحلات',
      dataIndex: 'total_journeys',
      key: 'total_journeys',
      sorter: (a, b) => a.total_journeys - b.total_journeys,
    },
    {
      title: 'المسافة الإجمالية (كم)',
      dataIndex: 'total_distance',
      key: 'total_distance',
      render: (distance) => distance.toLocaleString(),
      sorter: (a, b) => a.total_distance - b.total_distance,
    },
    {
      title: 'إجمالي الراتب (ج.م)',
      dataIndex: 'total_salary',
      key: 'total_salary',
      render: (salary) => salary.toLocaleString(),
      sorter: (a, b) => a.total_salary - b.total_salary,
    },
    {
      title: 'متوسط الراتب (ج.م)',
      dataIndex: 'average_salary_per_journey',
      key: 'average_salary_per_journey',
      render: (salary) => salary?.toLocaleString() || 0,
      sorter: (a, b) => a.average_salary_per_journey - b.average_salary_per_journey,
    },
  ];

  const vehicleColumns = [
    {
      title: 'المركبة',
      dataIndex: 'vehicle_plate',
      key: 'vehicle_plate',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'المصنع/الموديل',
      key: 'make_model',
      render: (_, record) => `${record.vehicle_make} ${record.vehicle_model}`,
    },
    {
      title: 'عدد الرحلات',
      dataIndex: 'total_journeys',
      key: 'total_journeys',
      sorter: (a, b) => a.total_journeys - b.total_journeys,
    },
    {
      title: 'المسافة الإجمالية (كم)',
      dataIndex: 'total_distance',
      key: 'total_distance',
      render: (distance) => distance.toLocaleString(),
      sorter: (a, b) => a.total_distance - b.total_distance,
    },
    {
      title: 'المسافة المقاسة (كم)',
      dataIndex: 'measured_distance',
      key: 'measured_distance',
      render: (distance) => Number(distance || 0).toLocaleString('ar-EG'),
      sorter: (a, b) => a.measured_distance - b.measured_distance,
    },
    {
      title: 'الوقود المسجل (لتر)',
      dataIndex: 'total_fuel_liters',
      key: 'total_fuel_liters',
      render: (liters) => Number(liters || 0).toLocaleString('ar-EG', { maximumFractionDigits: 2 }),
      sorter: (a, b) => a.total_fuel_liters - b.total_fuel_liters,
    },
    {
      title: 'كفاءة الوقود (كم/لتر)',
      dataIndex: 'fuel_efficiency',
      key: 'fuel_efficiency',
      render: (efficiency) => Number(efficiency || 0).toFixed(2),
      sorter: (a, b) => a.fuel_efficiency - b.fuel_efficiency,
    },
    {
      title: 'لتر/100 كم',
      dataIndex: 'fuel_liters_per_100km',
      key: 'fuel_liters_per_100km',
      render: (value) => Number(value || 0).toFixed(2),
      sorter: (a, b) => a.fuel_liters_per_100km - b.fuel_liters_per_100km,
    },
  ];

  const routeFuelColumns = [
    { title: 'الخط', dataIndex: 'route_name', key: 'route_name' },
    { title: 'الشركة', dataIndex: 'company_name', key: 'company_name' },
    { title: 'المركبة', dataIndex: 'vehicle_plate', key: 'vehicle_plate' },
    { title: 'السائق', dataIndex: 'driver_name', key: 'driver_name' },
    { title: 'الرحلات', dataIndex: 'journey_count', key: 'journey_count', sorter: (a, b) => a.journey_count - b.journey_count },
    { title: 'المشاوير المقاسة', dataIndex: 'leg_count', key: 'leg_count' },
    { title: 'المسافة (كم)', dataIndex: 'total_distance', key: 'total_distance', render: (value) => Number(value).toLocaleString('ar-EG') },
    { title: 'الوقود (لتر)', dataIndex: 'total_fuel_liters', key: 'total_fuel_liters', render: (value) => Number(value).toLocaleString('ar-EG', { maximumFractionDigits: 2 }) },
    { title: 'كم/لتر', dataIndex: 'km_per_liter', key: 'km_per_liter', render: (value) => Number(value).toFixed(2), sorter: (a, b) => a.km_per_liter - b.km_per_liter },
    { title: 'لتر/100 كم', dataIndex: 'liters_per_100km', key: 'liters_per_100km', render: (value) => Number(value).toFixed(2), sorter: (a, b) => a.liters_per_100km - b.liters_per_100km },
  ];

  const vehicleMaintenanceCostColumns = [
    { title: 'المركبة', dataIndex: 'vehicle_plate', key: 'vehicle_plate', render: (value) => <strong>{value}</strong> },
    { title: 'الماركة والموديل', key: 'vehicle', render: (_, record) => `${record.vehicle_make} ${record.vehicle_model}` },
    { title: 'الفرع', dataIndex: 'branch_name', key: 'branch' },
    { title: 'أوامر الصيانة', dataIndex: 'maintenance_count', key: 'count' },
    { title: 'قطع الغيار', dataIndex: 'parts_cost', key: 'parts_cost', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
    { title: 'العمالة', dataIndex: 'labor_cost', key: 'labor_cost', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
    { title: 'مصروفات أخرى', dataIndex: 'other_cost', key: 'other_cost', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
    {
      title: 'إجمالي الصيانة',
      dataIndex: 'total_maintenance_cost',
      key: 'total_maintenance_cost',
      render: (value) => <strong>{Number(value || 0).toLocaleString('ar-EG')} ج.م</strong>,
      sorter: (a, b) => Number(a.total_maintenance_cost) - Number(b.total_maintenance_cost),
    },
  ];

  const vehicleMaintenanceCostTotal = vehicleMaintenanceCosts.reduce(
    (total, item) => total + Number(item.total_maintenance_cost || 0),
    0,
  );

  const branchCustodyColumns = [
    {
      title: 'الفرع',
      dataIndex: 'branch_name',
      key: 'branch_name',
      render: (name, record) => `${name} (${record.branch_code})`,
    },
    {
      title: 'إضافات العهدة',
      dataIndex: 'additions',
      key: 'additions',
      render: (amount) => `${Number(amount).toLocaleString('ar-EG', { minimumFractionDigits: 2 })} ج.م`,
    },
    {
      title: 'السحب للسائقين/العمليات',
      dataIndex: 'withdrawals',
      key: 'withdrawals',
      render: (amount) => `${Number(amount).toLocaleString('ar-EG', { minimumFractionDigits: 2 })} ج.م`,
    },
    {
      title: 'الاسترجاعات',
      dataIndex: 'refunds',
      key: 'refunds',
      render: (amount) => `${Number(amount).toLocaleString('ar-EG', { minimumFractionDigits: 2 })} ج.م`,
    },
    {
      title: 'صافي التغيير',
      dataIndex: 'net_change',
      key: 'net_change',
      render: (amount) => `${Number(amount).toLocaleString('ar-EG', { minimumFractionDigits: 2 })} ج.م`,
    },
    {
      title: 'عدد الحركات',
      dataIndex: 'transaction_count',
      key: 'transaction_count',
    },
  ];

  const custodyTransactionsColumns = [
    {
      title: 'التاريخ والوقت',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date) => new Date(date).toLocaleString('ar-EG'),
    },
    { title: 'الفرع', dataIndex: 'branch_name', key: 'branch_name' },
    {
      title: 'نوع الحركة',
      dataIndex: 'transaction_type_display',
      key: 'transaction_type_display',
    },
    { title: 'السائق', dataIndex: 'driver_name', key: 'driver_name', render: (name) => name || '-' },
    {
      title: 'رقم الحركة/الجولة',
      dataIndex: 'journey_number',
      key: 'journey_number',
    },
    {
      title: 'المبلغ',
      dataIndex: 'amount',
      key: 'amount',
      render: (amount) => `${Number(amount).toLocaleString('ar-EG', { minimumFractionDigits: 2 })} ج.م`,
    },
    { title: 'البيان', dataIndex: 'notes', key: 'notes', render: (notes) => notes || '-' },
  ];

  const getExportPayload = () => {
    const labels = {
      summary: 'ملخص الرحلات',
      drivers: 'أداء السائقين',
      vehicles: 'استخدام المركبات',
      route_fuel: 'كفاءة الوقود',
      vehicle_cost: 'تكلفة صيانة المركبات',
      financial: 'التقرير المالي',
      branch_custody: 'عهد الفروع',
    };
    let data = [];
    if (activeReport === 'summary') data = journeySummary ? [journeySummary] : [];
    if (activeReport === 'drivers') data = driverPerformance;
    if (activeReport === 'vehicles') data = vehicleUsage;
    if (activeReport === 'route_fuel') data = routeFuelEfficiency;
    if (activeReport === 'vehicle_cost') data = vehicleMaintenanceCosts;
    if (activeReport === 'financial') data = financialData ? [financialData] : [];
    if (activeReport === 'branch_custody') data = branchCustodyData?.branches || branchCustodyData?.transactions || [];

    const headers = data.length
      ? [...new Set(data.flatMap((row) => typeof row === 'object' && row ? Object.keys(row) : []))]
      : ['لا توجد بيانات'];
    const rows = data.map((row) => typeof row === 'object' ? row : { data: row });
    return { title: labels[activeReport] || 'تقرير', headers, rows };
  };

  const handleReportExport = async (format) => {
    const payload = getExportPayload();
    if (!payload.rows.length) {
      message.info('لا توجد بيانات للتصدير');
      return;
    }
    try {
      await downloadExport('/reports/export/', format, payload.title, payload);
      message.success(`تم تصدير التقرير بصيغة ${format.toUpperCase()}`);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تصدير التقرير');
    }
  };

  return (
    <div className="finance-reports-page">
      <div className="page-header finance-page-header">
        <h1>التقارير والإحصائيات</h1>
        <Space>
          <RangePicker
            value={dateRange}
            onChange={setDateRange}
            format="YYYY-MM-DD"
          />
          <Select
            value={activeReport}
            onChange={handleReportChange}
            style={{ width: 200 }}
          >
            <Option value="summary">ملخص الرحلات</Option>
            <Option value="drivers">أداء السائقين</Option>
            <Option value="vehicles">استخدام المركبات</Option>
            <Option value="route_fuel">استهلاك الوقود حسب الخط</Option>
            <Option value="vehicle_cost">تكلفة صيانة المركبات</Option>
            <Option value="financial">تقرير مالي</Option>
            <Option value="branch_custody">حركة عهد الفروع</Option>
          </Select>
          <Button type="primary" onClick={fetchReports}>
            تحديث
          </Button>
          <Button onClick={() => handleReportExport('pdf')}>PDF</Button>
          <Button onClick={() => handleReportExport('xlsx')}>Excel</Button>
          <Button onClick={() => handleReportExport('csv')}>CSV</Button>
        </Space>
      </div>

      <Spin spinning={loading}>
        {activeReport === 'summary' && journeySummary && (
          <div>
            <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="إجمالي الرحلات"
                    value={journeySummary.total_journeys}
                    prefix={<span role="img" aria-label="document">📄</span>}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="الرحلات المكتملة"
                    value={journeySummary.completed_journeys}
                    prefix={<span role="img" aria-label="document">📄</span>}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="نسبة الإنجاز"
                    value={journeySummary.completion_rate}
                    precision={1}
                    suffix="%"
                    prefix={<span role="img" aria-label="document">📄</span>}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="متوسط المسافة"
                    value={journeySummary.average_distance_per_journey}
                    precision={0}
                    suffix="كم"
                    prefix={<span role="img" aria-label="car">🚗</span>}
                  />
                </Card>
              </Col>
            </Row>

            <Row gutter={[16, 16]}>
              <Col span={12}>
                <Card title="إحصائيات المسافة والتكاليف">
                  <Row gutter={16}>
                    <Col span={12}>
                      <Statistic
                        title="المسافة الإجمالية"
                        value={journeySummary.total_distance}
                        suffix="كم"
                      />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title="تكلفة الوقود"
                        value={journeySummary.total_fuel_cost}
                        suffix="ج.م"
                        prefix={<span role="img" aria-label="money">💰</span>}
                      />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title="إجمالي الرواتب"
                        value={journeySummary.total_salaries}
                        suffix="ج.م"
                        prefix={<span role="img" aria-label="money">💰</span>}
                      />
                    </Col>
                  </Row>
                </Card>
              </Col>
              <Col span={12}>
                <Card title="معدل الإنجاز">
                  <ResponsiveContainer width="100%" height={200}>
                    <PieChart>
                      <Pie
                        data={[
                          { name: 'مكتمل', value: journeySummary.completed_journeys },
                          { name: 'غير مكتمل', value: journeySummary.total_journeys - journeySummary.completed_journeys },
                        ]}
                        cx="50%"
                        cy="50%"
                        outerRadius={80}
                        fill="#8884d8"
                        dataKey="value"
                        label
                      >
                        <Cell fill="#52c41a" />
                        <Cell fill="#ff7875" />
                      </Pie>
                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </Card>
              </Col>
            </Row>
          </div>
        )}

        {activeReport === 'drivers' && (
          <Card title="أداء السائقين">
            <Table
              columns={driverColumns}
              dataSource={driverPerformance}
              rowKey="driver_name"
              pagination={{
                showSizeChanger: true,
                showQuickJumper: true,
                showTotal: (total) => `إجمالي ${total} سائق`,
              }}
            />
          </Card>
        )}

        {activeReport === 'vehicles' && (
          <Card title="استخدام المركبات">
            <Table
              columns={vehicleColumns}
              dataSource={vehicleUsage}
              rowKey="vehicle_plate"
              pagination={{
                showSizeChanger: true,
                showQuickJumper: true,
                showTotal: (total) => `إجمالي ${total} مركبة`,
              }}
            />
          </Card>
        )}

        {activeReport === 'route_fuel' && (
          <Card title="مقارنة استهلاك الوقود حسب الخط والمركبة والسائق">
            <Table
              columns={routeFuelColumns}
              dataSource={routeFuelEfficiency}
              rowKey={(record) => `${record.route_id}-${record.vehicle_id}-${record.driver_id}`}
              pagination={{ showSizeChanger: true }}
              scroll={{ x: 1200 }}
              locale={{ emptyText: 'لا توجد مشاوير مكتملة مسجل لها استهلاك فعلي للفترة المحددة' }}
            />
          </Card>
        )}

        {activeReport === 'vehicle_cost' && (
          <>
            <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
              <Col xs={24} sm={8}>
                <Card>
                  <Statistic title="إجمالي تكلفة الصيانة" value={vehicleMaintenanceCostTotal} precision={2} suffix="ج.م" />
                </Card>
              </Col>
              <Col xs={24} sm={8}>
                <Card>
                  <Statistic title="المركبات المشمولة" value={vehicleMaintenanceCosts.length} />
                </Card>
              </Col>
              <Col xs={24} sm={8}>
                <Card>
                  <Statistic
                    title="عدد سجلات الصيانة"
                    value={vehicleMaintenanceCosts.reduce((total, item) => total + Number(item.maintenance_count || 0), 0)}
                  />
                </Card>
              </Col>
            </Row>
            <Card title="تكلفة الصيانة حسب المركبة">
              <Table
                columns={vehicleMaintenanceCostColumns}
                dataSource={vehicleMaintenanceCosts}
                rowKey="vehicle_id"
                pagination={{ showSizeChanger: true, showTotal: (total) => `إجمالي ${total} مركبة` }}
                locale={{ emptyText: 'لا توجد بيانات صيانة للفترة المحددة' }}
                scroll={{ x: 1000 }}
              />
            </Card>
          </>
        )}

        {activeReport === 'financial' && financialData && (
          <div>
            <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="إجمالي الإيرادات"
                    value={financialData.total_income}
                    suffix="ج.م"
                    valueStyle={{ color: '#3f8600' }}
                    prefix={<span role="img" aria-label="money">💰</span>}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="إيراد الإيجارات"
                    value={financialData.rental_income || 0}
                    suffix="ج.م"
                    valueStyle={{ color: '#3f8600' }}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="تكلفة الصيانة"
                    value={financialData.maintenance_expenses || 0}
                    suffix="ج.م"
                    valueStyle={{ color: '#cf1322' }}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="إجمالي المصروفات"
                    value={financialData.total_expenses}
                    suffix="ج.م"
                    valueStyle={{ color: '#cf1322' }}
                    prefix={<span role="img" aria-label="money">💰</span>}
                  />
                </Card>
              </Col>
              <Col xs={24} sm={6}>
                <Card>
                  <Statistic
                    title="صافي الربح"
                    value={financialData.net_profit}
                    suffix="ج.م"
                    valueStyle={{ color: financialData.net_profit >= 0 ? '#3f8600' : '#cf1322' }}
                    prefix={<span role="img" aria-label="money">💰</span>}
                  />
                </Card>
              </Col>
            </Row>

            <Row gutter={[16, 16]}>
              <Col span={12}>
                <Card title="تحليل المصروفات">
                  <ResponsiveContainer width="100%" height={300}>
                    <BarChart data={Object.entries(financialData.expense_breakdown).map(([key, value]) => ({
                      name: {
                        fuel: 'الوقود',
                        salaries: 'الرواتب',
                        expenses: 'المصروفات',
                        advances: 'السلف',
                        night_allowance: 'بدل ليلي',
                        maintenance: 'الصيانة',
                        maintenance: 'الصيانة',
                      }[key] || key,
                      value,
                    }))}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="value" fill="#1890ff" />
                </BarChart>
                  </ResponsiveContainer>
                </Card>
              </Col>
              <Col span={12}>
                <Card title="مؤشرات مالية">
                  <Row gutter={16}>
                    <Col span={12}>
                      <Statistic
                        title="هامش الربح"
                        value={financialData.profit_margin}
                        precision={1}
                        suffix="%"
                        valueStyle={{ color: financialData.profit_margin >= 0 ? '#3f8600' : '#cf1322' }}
                      />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title="نسبة المصروفات"
                        value={(financialData.total_expenses / financialData.total_income * 100)}
                        precision={1}
                        suffix="%"
                        valueStyle={{ color: '#fa8c16' }}
                      />
                    </Col>
                  </Row>
                </Card>
              </Col>
            </Row>
          </div>
        )}

        {activeReport === 'branch_custody' && (
          <div>
            <Card style={{ marginBottom: 20 }}>
              <Space wrap>
                <strong>تصفية حسب الفرع:</strong>
                <Select
                  value={branchFilter}
                  onChange={setBranchFilter}
                  style={{ minWidth: 240 }}
                  options={[
                    { value: 'all', label: 'جميع الفروع' },
                    ...branches.map((branch) => ({
                      value: branch.id,
                      label: `${branch.name} (${branch.code})`,
                    })),
                  ]}
                />
              </Space>
            </Card>

            {branchCustodyData && (
              <>
                <Row gutter={[16, 16]} style={{ marginBottom: 20 }}>
                  <Col xs={24} sm={12} lg={6}>
                    <Card><Statistic title="إجمالي الإضافات" value={Number(branchCustodyData.summary.additions)} precision={2} suffix="ج.م" /></Card>
                  </Col>
                  <Col xs={24} sm={12} lg={6}>
                    <Card><Statistic title="إجمالي السحوبات" value={Number(branchCustodyData.summary.withdrawals)} precision={2} suffix="ج.م" /></Card>
                  </Col>
                  <Col xs={24} sm={12} lg={6}>
                    <Card><Statistic title="إجمالي الاسترجاعات" value={Number(branchCustodyData.summary.refunds)} precision={2} suffix="ج.م" /></Card>
                  </Col>
                  <Col xs={24} sm={12} lg={6}>
                    <Card><Statistic title="صافي التغيير" value={Number(branchCustodyData.summary.net_change)} precision={2} suffix="ج.م" /></Card>
                  </Col>
                </Row>

                <Card title="ملخص حركة عهدة كل فرع" style={{ marginBottom: 20 }}>
                  <Table
                    columns={branchCustodyColumns}
                    dataSource={branchCustodyData.branches}
                    rowKey="branch_id"
                    pagination={false}
                    scroll={{ x: 850 }}
                  />
                </Card>

                <Card title={`تفاصيل الحركات (${branchCustodyData.start_date} - ${branchCustodyData.end_date})`}>
                  {branchCustodyData.transactions.length ? (
                    <Table
                      columns={custodyTransactionsColumns}
                      dataSource={branchCustodyData.transactions}
                      rowKey="id"
                      pagination={{ pageSize: 20, showSizeChanger: true }}
                      scroll={{ x: 1100 }}
                    />
                  ) : (
                    <Empty description="لا توجد حركات عهدة خلال الفترة المحددة" />
                  )}
                </Card>
              </>
            )}
          </div>
        )}
      </Spin>
    </div>
  );
};

export default Reports;
