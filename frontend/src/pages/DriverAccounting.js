import React, { useState, useEffect, useCallback } from 'react';
import Modal from '../components/AppModal';
import {
  Button,
  Space,
  Form,
  Input,
  Card,
  message,
  Statistic,
  Row,
  Col,
  DatePicker,
  Select,
  Tag,
  Descriptions,
  InputNumber,
  Spin,
  Alert,
  Empty,
  Tooltip,
  Table,
  Drawer,
} from 'antd';
import {
  EyeOutlined,
  CheckOutlined,
  DownloadOutlined,
} from '@ant-design/icons';
import { accountingAPI } from '../services/api';
import moment from 'moment';
import { downloadExport } from '../services/api';

const DriverAccounting = ({ user }) => {
  const [accounting, setAccounting] = useState([]);
  const [loading, setLoading] = useState(false);
  const [detailModalVisible, setDetailModalVisible] = useState(false);
  const [deductionsModalVisible, setDeductionsModalVisible] = useState(false);
  const [selectedAccounting, setSelectedAccounting] = useState(null);
  const [historyModalVisible, setHistoryModalVisible] = useState(false);
  const [driverHistory, setDriverHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyStatus, setHistoryStatus] = useState('all');
  const [selectedHistoryRecord, setSelectedHistoryRecord] = useState(null);
  const [detailForm] = Form.useForm();
  const [deductionsForm] = Form.useForm();
  const [selectedMonth, setSelectedMonth] = useState(moment());

  const getSelectedMonthValue = (fallback = moment()) => (
    selectedMonth && typeof selectedMonth.format === 'function' ? selectedMonth : fallback
  );
  const [selectedDriverId, setSelectedDriverId] = useState('all');

  const filteredAccounting = accounting.filter((record) => {
    return selectedDriverId === 'all' || String(record.driver) === selectedDriverId;
  });
  const uniqueDrivers = Array.from(
    new Map(accounting.map((record) => [String(record.driver), record])).values()
  );

  const isPaidRecord = (record) => record?.is_paid === true || record?.is_paid === 1 || record?.is_paid === 'true';

  const formatCurrency = (value) => {
    const numericValue = Number(value || 0);
    return numericValue.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  };

  const legDetailsColumns = [
    { title: 'رقم المشوار', dataIndex: 'sequence_number', key: 'sequence_number', width: 90, render: (value) => `#${value}` },
    { title: 'التاريخ', dataIndex: 'leg_date', key: 'leg_date', width: 120, render: (value) => value ? moment(value).format('DD/MM/YYYY') : '—' },
    { title: 'من', dataIndex: 'from_location', key: 'from_location', width: 140 },
    { title: 'إلى', dataIndex: 'to_location', key: 'to_location', width: 140 },
    { title: 'الفرع', dataIndex: 'branch_name', key: 'branch_name', width: 120 },
    { title: 'المسافة', dataIndex: 'distance_km', key: 'distance_km', width: 90, render: (value) => `${value || 0} كم` },
    { title: 'الراتب', dataIndex: 'salary', key: 'salary', width: 110, render: (value) => `ج.م ${formatCurrency(value)}` },
    { title: 'النولون', dataIndex: 'nollon', key: 'nollon', width: 110, render: (value) => `ج.م ${formatCurrency(value)}` },
    { title: 'العهدة', dataIndex: 'advance_amount', key: 'advance_amount', width: 110, render: (value) => `ج.م ${formatCurrency(value)}` },
    { title: 'المصروفات', dataIndex: 'expenses', key: 'expenses', width: 110, render: (value) => `ج.م ${formatCurrency(value)}` },
    { title: 'السولار', dataIndex: 'fuel_cost', key: 'fuel_cost', width: 110, render: (value) => `ج.م ${formatCurrency(value)}` },
  ];

  const journeyTableColumns = [
    {
      title: 'الرحلة',
      dataIndex: 'journey_number',
      key: 'journey_number',
      width: 120,
    },
    {
      title: 'بداية الرحلة',
      dataIndex: 'start_date',
      key: 'start_date',
      width: 150,
      render: (value) => value ? moment(value).format('DD/MM/YYYY HH:mm') : '—',
    },
    {
      title: 'نهاية الرحلة',
      dataIndex: 'end_date',
      key: 'end_date',
      width: 150,
      render: (value) => value ? moment(value).format('DD/MM/YYYY HH:mm') : '—',
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      width: 100,
    },
    {
      title: 'الفرع',
      dataIndex: 'branch_name',
      key: 'branch_name',
      width: 130,
    },
    {
      title: 'المسافة',
      dataIndex: 'total_distance',
      key: 'total_distance',
      width: 90,
      render: (value) => `${value || 0} كم`,
    },
    {
      title: 'الراتب',
      dataIndex: 'total_salary',
      key: 'total_salary',
      width: 110,
      render: (value) => `ج.م ${formatCurrency(value)}`,
    },
    {
      title: 'المصروفات',
      dataIndex: 'total_expenses',
      key: 'total_expenses',
      width: 110,
      render: (value) => `ج.م ${formatCurrency(value)}`,
    },
    {
      title: 'تكلفة السولار',
      dataIndex: 'total_fuel_cost',
      key: 'total_fuel_cost',
      width: 130,
      render: (value) => `ج.م ${formatCurrency(value)}`,
    },
    {
      title: 'العهدة',
      dataIndex: 'total_custody',
      key: 'total_custody',
      width: 110,
      render: (value) => `ج.م ${formatCurrency(value)}`,
    },
  ];

  // Fetch accounting list
  const fetchAccounting = useCallback(async () => {
    setLoading(true);
    try {
      const monthStr = getSelectedMonthValue().format('YYYY-MM');
      const response = await accountingAPI.getAccountingList(monthStr);
      setAccounting(response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في جلب بيانات المحاسبة';
      message.error(errorMsg);
      console.error('Error fetching accounting:', error);
    } finally {
      setLoading(false);
    }
  }, [selectedMonth]);

  useEffect(() => {
    fetchAccounting();
  }, [selectedMonth, fetchAccounting]);

  const handleShowDetail = useCallback(async (accountingRecord) => {
    if (!accountingRecord?.id) {
      message.error('معرف السجل مفقود');
      return;
    }
    try {
      const monthStr = getSelectedMonthValue().format('YYYY-MM');
      await accountingAPI.getAccountingDetail(accountingRecord.driver, monthStr).then(response => {
        setSelectedAccounting(response.data);
        setDetailModalVisible(true);
        
        detailForm.setFieldsValue({
          final_salary: response.data.calculated_final_salary || response.data.final_salary,
        });
      });
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في جلب التفاصيل';
      message.error(errorMsg);
    }
  }, [selectedMonth, detailForm]);

  const handleShowHistory = useCallback(async (driverId, driverName) => {
    if (!driverId) {
      message.error('معرف السائق مفقود');
      return;
    }
    setHistoryLoading(true);
    try {
      const response = await accountingAPI.getAccountingHistory(driverId, historyStatus === 'all' ? '' : historyStatus);
      setDriverHistory(response.data);
      setHistoryModalVisible(true);
      setSelectedAccounting({ driver_username: driverName, driver: driverId });
      setSelectedHistoryRecord(null);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في جلب تاريخ المحاسبة';
      message.error(errorMsg);
    } finally {
      setHistoryLoading(false);
    }
  }, [historyStatus]);

  const handleOpenHistoryDetail = useCallback(async (historyRecord) => {
    if (!historyRecord?.id) {
      return;
    }
    try {
      const monthStr = `${historyRecord.year}-${String(historyRecord.month).padStart(2, '0')}`;
      const response = await accountingAPI.getAccountingDetail(historyRecord.driver, monthStr);
      setSelectedHistoryRecord(historyRecord);
      setSelectedAccounting(response.data);
      setDetailModalVisible(true);
      setHistoryModalVisible(false);
      detailForm.setFieldsValue({
        final_salary: response.data.calculated_final_salary || response.data.final_salary,
      });
    } catch (error) {
      message.error('فشل في فتح تفاصيل الشهر');
    }
  }, [detailForm]);

  const handleMarkPaid = useCallback(async () => {
    if (!selectedAccounting?.id) {
      message.error('لا يوجد سجل محدد');
      return;
    }
    try {
      const paymentNotes = await Modal.confirm({
        title: 'تأكيد الدفع',
        content: 'هل أنت متأكد من دفع هذا الراتب؟',
        okText: 'نعم',
        cancelText: 'إلغاء',
      });
      
      await accountingAPI.markAccountingPaid(selectedAccounting.id, {
        payment_notes: paymentNotes || '',
      });
      
      message.success('تم تعليم السجل كمدفوع ✅');
      setDetailModalVisible(false);
      fetchAccounting();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في تحديث الدفع';
      message.error(errorMsg);
    }
  }, [selectedAccounting, fetchAccounting]);

  const handleUpdateDeductions = useCallback(async (values) => {
    const currentAccounting = selectedAccounting;
    if (!currentAccounting?.id) {
      message.error('لا يوجد سجل محدد');
      return;
    }
    const hasDeduction = Number(values.deduction_amount || 0) > 0;
    if (!hasDeduction) {
      message.warning('أدخل خصمًا أو فرق تصحيح قبل التأكيد');
      return;
    }
    if (isPaidRecord(currentAccounting)) {
      let approved = false;
      try {
        await new Promise((resolve, reject) => {
          Modal.confirm({
            title: 'تعديل سجل مدفوع',
            content: 'سيتم إنشاء تصحيح مالي مسجل على شهر التسوية دون حذف الدفع السابق. هل تريد الاعتماد؟',
            okText: 'اعتماد التصحيح',
            cancelText: 'إلغاء',
            onOk: resolve,
            onCancel: reject,
          });
        });
        approved = true;
      } catch {
        approved = false;
      }
      if (!approved) return;
    }
    try {
      const targetMonth = values.target_month
        ? (typeof values.target_month.format === 'function'
          ? values.target_month.format('YYYY-MM')
          : String(values.target_month))
        : getSelectedMonthValue().format('YYYY-MM');
      await accountingAPI.updateAccountingDeductions(currentAccounting.id, {
        additional_deductions: values.deduction_type === 'correction' ? 0 : values.deduction_amount,
        deduction_reason: values.deduction_reason,
        total_advances_given: values.deduction_type === 'advance' ? values.deduction_amount : currentAccounting.total_advances_given,
        correction_delta: values.deduction_type === 'correction' ? values.deduction_amount : 0,
        correction_reason: values.deduction_type === 'correction' ? values.deduction_reason : '',
        target_month: targetMonth,
      });
      message.success('تم تحديث الخصومات بنجاح ✅');
      setDeductionsModalVisible(false);
      setSelectedAccounting((current) => current?.id === currentAccounting.id ? { ...current, ...values } : current);
      fetchAccounting();
      setDetailModalVisible(false);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في تحديث الخصومات';
      message.error(errorMsg);
    }
  }, [selectedAccounting, fetchAccounting]);

  return (
    <div>
      <div className="page-header finance-page-header">
        <h1>محاسبة السائقين</h1>
        <Space>
          <Select
            showSearch
            optionFilterProp="label"
            value={selectedDriverId}
            onChange={setSelectedDriverId}
            placeholder="اختر سائقاً"
            aria-label="اختر سائقاً من سائقين الجراج"
            style={{ width: 260 }}
            options={[
              { value: 'all', label: 'كل السائقين' },
              ...uniqueDrivers.map((record) => ({
                value: String(record.driver),
                label: record.driver_name
                  ? `${record.driver_name} (${record.driver_username})`
                  : record.driver_username,
              })),
            ]}
          />
          <DatePicker
            picker="month"
            value={selectedMonth}
            onChange={(value) => setSelectedMonth(value || moment())}
            format="YYYY-MM"
          />
          <Button 
            icon={<DownloadOutlined />}
            onClick={async () => {
              if (!filteredAccounting.length) {
                message.info('لا توجد بيانات محاسبية للتصدير');
                return;
              }
              const headers = ['السائق', 'الرحلات', 'عهدة الشهر', 'المصروفات', 'باقي العهدة', 'السلف', 'المخالفات', 'الخصومات', 'إجمالي المستحق', 'النهائي', 'الحالة'];
              const rows = filteredAccounting.map((record) => ({
                'السائق': record.driver_name || record.driver_username,
                'الرحلات': record.total_journeys,
                'عهدة الشهر': record.total_advance,
                'المصروفات': record.total_expenses,
                'باقي العهدة': record.remaining_custody,
                'السلف': record.total_advances_given,
                'المخالفات': record.traffic_deductions,
                'الخصومات': record.additional_deductions,
                'إجمالي المستحق': record.total_due,
                'النهائي': record.final_salary,
                'الحالة': isPaidRecord(record) ? 'مدفوع' : 'معلق',
              }));
              try {
                await downloadExport('/reports/export/', 'xlsx', `محاسبة_السائقين_${getSelectedMonthValue().format('YYYY-MM')}`, { title: 'محاسبة السائقين', headers, rows });
                message.success('تم تصدير كشف المحاسبة');
              } catch (error) {
                message.error(error.response?.data?.detail || 'تعذر تصدير كشف المحاسبة');
              }
            }}
          >
            تصدير Excel
          </Button>
        </Space>
      </div>

      {/* Summary Statistics */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} lg={6}><Card size="small"><Statistic title="السائقون المحتسبون" value={filteredAccounting.length} /></Card></Col>
        <Col xs={24} sm={12} lg={6}><Card size="small"><Statistic title="السجلات المدفوعة" value={filteredAccounting.filter(isPaidRecord).length} valueStyle={{ color: '#389e0d' }} /></Card></Col>
        <Col xs={24} sm={12} lg={6}><Card size="small"><Statistic title="السجلات المعلقة" value={filteredAccounting.filter((record) => !isPaidRecord(record)).length} valueStyle={{ color: '#d97706' }} /></Card></Col>
        <Col xs={24} sm={12} lg={6}><Card size="small"><Statistic title="إجمالي المستحقات النهائية" value={filteredAccounting.reduce((sum, a) => sum + (parseFloat(a.final_salary) || 0), 0)} precision={2} suffix="ج.م" /></Card></Col>
      </Row>

      {/* Monthly Accounting Report */}
      {loading ? (
        <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
      ) : (
        <Card
          title={`كشف محاسبة السائقين - ${getSelectedMonthValue().format('YYYY-MM')}`}
          extra={<span>{filteredAccounting.length} سائق</span>}
          style={{ marginBottom: 24 }}
        >
          {filteredAccounting.length === 0 ? (
            <Empty description={accounting.length ? 'لا يوجد سائق بهذا الشهر' : 'لا توجد بيانات محاسبية'} />
          ) : (
            <Table
              size="middle"
              rowKey="id"
              dataSource={filteredAccounting}
              pagination={{ pageSize: 12, showSizeChanger: false }}
              sticky={{ offsetHeader: 0 }}
              scroll={{ x: 1500, y: 520 }}
              columns={[
                { title: 'السائق', dataIndex: 'driver_username', key: 'driver', width: 150, render: (value, record) => <strong>{record.driver_name || value}</strong> },
                { title: 'الرحلات', dataIndex: 'total_journeys', key: 'journeys', width: 90, align: 'center' },
                { title: 'عهدة الشهر', dataIndex: 'total_advance', key: 'custody', width: 130, align: 'left', render: (value) => `ج.م ${formatCurrency(value)}` },
                { title: 'المصروفات', dataIndex: 'total_expenses', key: 'expenses', width: 130, align: 'left', render: (value) => `ج.م ${formatCurrency(value)}` },
                { title: 'باقي العهدة', dataIndex: 'remaining_custody', key: 'remaining', width: 130, align: 'left', render: (value) => `ج.م ${formatCurrency(value)}` },
                { title: 'السلف', dataIndex: 'total_advances_given', key: 'advances', width: 120, align: 'left', render: (value) => `ج.م ${formatCurrency(value)}` },
                { title: 'مخالفات السائق', dataIndex: 'traffic_deductions', key: 'traffic_deductions', width: 140, align: 'left', render: (value) => <span style={{ color: '#dc2626' }}>ج.م {formatCurrency(value)}</span> },
                { title: 'الخصومات', dataIndex: 'additional_deductions', key: 'deductions', width: 120, align: 'left', render: (value) => `ج.م ${formatCurrency(value)}` },
                { title: 'فرق التصحيح', dataIndex: 'correction_delta', key: 'correction_delta', width: 130, align: 'left', render: (value) => {
                  const correction = Number(value || 0);
                  return (
                    <span style={{ color: correction > 0 ? '#389e0d' : correction < 0 ? '#cf1322' : '#8c8c8c' }}>
                      {correction > 0 ? `-ج.م ${formatCurrency(correction)} عليه` : correction < 0 ? `+ج.م ${formatCurrency(Math.abs(correction))} له` : 'ج.م 0.00'}
                    </span>
                  );
                } },
                { title: 'ترحيل الشهر', key: 'carry', width: 150, render: (_, record) => `${record.custody_carry_direction || 'لا يوجد'}: ج.م ${formatCurrency(record.carry_balance)}` },
                { title: 'إجمالي المستحق', dataIndex: 'total_due', key: 'due', width: 150, align: 'left', render: (value) => <strong style={{ color: '#b45309' }}>ج.م {formatCurrency(value)}</strong> },
                { title: 'النهائي', dataIndex: 'final_salary', key: 'final', width: 150, align: 'left', render: (value) => <strong style={{ color: '#166534', fontSize: 14 }}>ج.م {formatCurrency(value)}</strong> },
                { title: 'الحالة', dataIndex: 'is_paid', key: 'status', width: 110, render: (_, record) => <Tag color={isPaidRecord(record) ? 'green' : 'gold'}>{isPaidRecord(record) ? 'مدفوع' : 'معلق'}</Tag> },
                {
                  title: 'الإجراءات', key: 'actions', width: 220, fixed: 'right',
                  render: (_, record) => (
                    <Space>
                      <Tooltip title="عرض كشف الشهر"><Button icon={<EyeOutlined />} size="small" type="primary" onClick={() => handleShowDetail(record)}>كشف</Button></Tooltip>
                      <Button size="small" onClick={() => handleShowHistory(record.driver, record.driver_username)}>السجل</Button>
                      {!isPaidRecord(record) && <Button size="small" danger onClick={() => { setSelectedAccounting(record); handleMarkPaid(); }}>دفع</Button>}
                    </Space>
                  ),
                },
              ]}
              summary={() => (
                <Table.Summary fixed>
                  <Table.Summary.Row>
                    <Table.Summary.Cell index={0}><strong>إجمالي التقرير</strong></Table.Summary.Cell>
                    <Table.Summary.Cell index={1}>{filteredAccounting.reduce((sum, record) => sum + Number(record.total_journeys || 0), 0)}</Table.Summary.Cell>
                    <Table.Summary.Cell index={2}><strong>{formatCurrency(filteredAccounting.reduce((sum, record) => sum + Number(record.total_advance || 0), 0))}</strong></Table.Summary.Cell>
                    <Table.Summary.Cell index={3}><strong>{formatCurrency(filteredAccounting.reduce((sum, record) => sum + Number(record.total_expenses || 0), 0))}</strong></Table.Summary.Cell>
                    <Table.Summary.Cell index={8}><strong>{formatCurrency(filteredAccounting.reduce((sum, record) => sum + Number(record.total_due || 0), 0))}</strong></Table.Summary.Cell>
                    <Table.Summary.Cell index={9}><strong>{formatCurrency(filteredAccounting.reduce((sum, record) => sum + Number(record.final_salary || 0), 0))}</strong></Table.Summary.Cell>
                  </Table.Summary.Row>
                </Table.Summary>
              )}
            />
          )}
        </Card>
      )}

      {/* Legacy card presentation - retained only for data safety; hidden in professional report layout */}
      <div style={{ display: 'none' }}>
      {loading ? (
        <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
      ) : filteredAccounting.length === 0 ? (
        <Empty description={accounting.length ? 'لا يوجد سائق بهذا الاسم' : 'لا توجد بيانات محاسبية'} />
      ) : (
        <Row gutter={[16, 16]}>
          {filteredAccounting.map((record) => (
            <Col key={record.id} xs={24} sm={12} md={8} lg={6}>
              <Card
                hoverable
                style={{
                  borderRadius: '12px',
                  boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
                  transition: 'all 0.3s',
                  height: '100%',
                  display: 'flex',
                  flexDirection: 'column',
                  borderTop: record.is_paid ? '4px solid #52c41a' : '4px solid #faad14',
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.boxShadow = '0 8px 16px rgba(0,0,0,0.2)';
                  e.currentTarget.style.transform = 'translateY(-4px)';
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.boxShadow = '0 2px 8px rgba(0,0,0,0.1)';
                  e.currentTarget.style.transform = 'translateY(0)';
                }}
              >
                <div style={{ textAlign: 'center', marginBottom: 12 }}>
                  <div style={{ fontSize: '48px', marginBottom: 8 }}>💼</div>
                  <h3 style={{ margin: '0 0 8px 0', fontSize: '18px', fontWeight: 'bold' }}>
                    {record.driver_username}
                  </h3>
                  <Tag color={record.is_paid ? 'success' : 'warning'} style={{ marginBottom: 12 }}>
                    {record.is_paid ? '✅ مدفوع' : '⏳ قيد الانتظار'}
                  </Tag>
                </div>

                <div style={{ flex: 1 }}>
                  <div style={{ marginBottom: 8, fontSize: '13px', background: '#f5f5f5', padding: '8px', borderRadius: '4px' }}>
                    <strong>الراتب النهائي:</strong>
                    <div style={{ fontSize: '16px', color: record.is_paid ? '#52c41a' : '#faad14', fontWeight: 'bold' }}>
                      ج.م {formatCurrency(record.final_salary)}
                    </div>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#666' }}>
                    🛣️ الرحلات: <strong>{record.total_journeys}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#666' }}>
                    📏 المسافة: <strong>{record.total_distance} كم</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#666' }}>
                    💵 الرواتب: <strong>ج.م {formatCurrency(record.total_salary)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#666' }}>
                    🌙 بدل الليل: <strong>ج.م {formatCurrency(record.total_night_allowance)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#389e0d' }}>
                    النولون / فرق المصروفات: <strong>ج.م {formatCurrency((Number(record.total_nollon || 0) + Number(record.custody_refund || 0)).toFixed(2))}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#d9534f' }}>
                    ❌ المصروفات: <strong>ج.م {formatCurrency(record.total_expenses)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#1677a8' }}>
                    ⛽ تكلفة السولار (تشغيل الجراج): <strong>ج.م {formatCurrency(record.total_fuel_cost)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#fa8c16' }}>
                    🧾 إجمالي العهدة: <strong>ج.م {formatCurrency(record.total_available_custody)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#fa8c16' }}>
                    🧾 باقي العهدة بعد المصروفات: <strong>ج.م {formatCurrency(record.remaining_custody)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#722ed1' }}>
                    الترحيل: <strong>{record.custody_carry_direction || 'لا يوجد ترحيل'} ج.م {formatCurrency(record.custody_carry_amount)}</strong>
                  </div>

                  <div style={{ marginBottom: 6, fontSize: '12px', color: '#cf1322' }}>
                    إجمالي المستحق: <strong>ج.م {formatCurrency(record.total_due)}</strong>
                  </div>

                  <div style={{ marginBottom: 12, fontSize: '12px', color: '#cf1322' }}>
                    💸 خصم السلف المنفصلة: <strong>ج.م {formatCurrency(record.total_advances_given)}</strong>
                  </div>
                </div>

                <Space style={{ marginTop: 12 }}>
                  <Tooltip title="عرض تفاصيل الشهر الحالي">
                    <Button
                      type="primary"
                      size="small"
                      icon={<EyeOutlined />}
                      onClick={() => handleShowDetail(record)}
                    >
                      عرض
                    </Button>
                  </Tooltip>
                  <Tooltip title="عرض محاسبات السائق السابقة والمعلقة والمدفوعة">
                    <Button
                      size="small"
                      onClick={() => handleShowHistory(record.driver, record.driver_username)}
                    >
                      محاسبات السائق
                    </Button>
                  </Tooltip>
                  {!record.is_paid && (
                    <Tooltip title="تأكيد الدفع">
                      <Button
                        type="primary"
                        danger
                        size="small"
                        icon={<CheckOutlined />}
                        onClick={() => {
                          setSelectedAccounting(record);
                          handleMarkPaid();
                        }}
                      >
                        دفع
                      </Button>
                    </Tooltip>
                  )}
                </Space>
              </Card>
            </Col>
          ))}
        </Row>
      )}
      </div>

      {/* Detail Drawer */}
      <Drawer
        title={`كشف محاسبة ${selectedAccounting?.driver_username || ''}`}
        open={detailModalVisible}
        zIndex={1000}
        onClose={() => {
          setDetailModalVisible(false);
          setSelectedAccounting(null);
        }}
        width={820}
        placement="right"
        destroyOnHidden
        footer={[
          <Button key="close" onClick={() => setDetailModalVisible(false)}>
            إغلاق
          </Button>,
          <Button
              key="deductions" 
              type="primary"
              onClick={() => {
                if (!selectedAccounting?.id) {
                  message.error('لا يوجد سجل محدد');
                  return;
                }
                deductionsForm.setFieldsValue({
                    target_driver: selectedAccounting?.driver,
                    target_month: getSelectedMonthValue(),
                    deduction_type: selectedAccounting?.traffic_deductions > 0
                      ? 'traffic'
                      : selectedAccounting?.total_advances_given > 0
                        ? 'advance'
                        : selectedAccounting?.correction_delta
                          ? 'correction'
                          : 'additional',
                    deduction_amount: selectedAccounting?.traffic_deductions > 0
                      ? selectedAccounting.traffic_deductions
                      : selectedAccounting?.total_advances_given > 0
                        ? selectedAccounting.total_advances_given
                        : selectedAccounting?.correction_delta
                          ? Math.abs(selectedAccounting.correction_delta)
                          : selectedAccounting?.additional_deductions || 0,
                    deduction_reason: selectedAccounting?.deduction_reason || '',
                });
                setDeductionsModalVisible(true);
              }}
            >
              ✏️ تعديل الخصومات
          </Button>,
          !selectedAccounting?.is_paid && (
            <Button 
              key="pay" 
              type="primary"
              danger
              onClick={handleMarkPaid}
            >
              💰 تأكيد الدفع
            </Button>
          ),
        ]}
      >
        {selectedAccounting ? (
          <div style={{ textAlign: 'right' }}>
            {(() => {
              const incomeAmount = parseFloat(selectedAccounting.total_salary || 0)
                + parseFloat(selectedAccounting.total_night_allowance || 0)
                + parseFloat(selectedAccounting.total_nollon || 0)
                + parseFloat(selectedAccounting.custody_refund || 0);
              const custodyAmount = parseFloat(selectedAccounting.remaining_custody || 0);
              const separateAdvanceAmount = parseFloat(selectedAccounting.total_advances_given || 0);
              const trafficDeductionsAmount = parseFloat(selectedAccounting.traffic_deductions || 0);
              const additionalDeductionsAmount = parseFloat(selectedAccounting.additional_deductions || 0);
              const correctionDeltaAmount = parseFloat(selectedAccounting.correction_delta || 0);
              const positiveCorrectionDeduction = correctionDeltaAmount > 0 ? correctionDeltaAmount : 0;
              const negativeCorrectionCredit = correctionDeltaAmount < 0 ? Math.abs(correctionDeltaAmount) : 0;
              const effectiveAdditionalDeductions = correctionDeltaAmount > 0 ? 0 : additionalDeductionsAmount;
              const deductionsAmount = custodyAmount + separateAdvanceAmount + trafficDeductionsAmount
                + effectiveAdditionalDeductions + positiveCorrectionDeduction - negativeCorrectionCredit;
              const finalAmount = selectedAccounting.final_salary != null
                ? parseFloat(selectedAccounting.final_salary)
                : Math.max(0, incomeAmount - deductionsAmount);
              const netDriverAmount = incomeAmount - deductionsAmount;
              const netDirection = netDriverAmount < 0
                ? 'عليه للسائق'
                : netDriverAmount > 0
                  ? 'له على الجراج'
                  : 'متوازن';

              return (
                <>
                  {/* Summary Cards */}
                  <Row gutter={16} style={{ marginBottom: 20 }}>
              <Col span={8}>
                <div style={{
                  border: '1px solid #d9d9d9',
                  borderRadius: 8,
                  padding: '16px 12px',
                  background: '#fafafa',
                  textAlign: 'center',
                }}>
                  <div style={{ fontSize: 12, color: '#8c8c8c', marginBottom: 4 }}>عدد الرحلات</div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: '#1677ff' }}>
                    {selectedAccounting.total_journeys || 0}
                  </div>
                </div>
              </Col>
              <Col span={8}>
                <Statistic 
                  title="إجمالي المسافة" 
                  value={selectedAccounting.total_distance}
                  suffix=" كم"
                />
              </Col>
              <Col span={8}>
                <Statistic 
                  title="عدد الليالي" 
                  value={selectedAccounting.total_night_allowance / selectedAccounting.night_allowance_rate || 0}
                  suffix=" ليلة"
                />
              </Col>
            </Row>

                  {/* Breakdown */}
                  <Card title="تفصيل المستحقات والخصومات" style={{ marginBottom: 20 }}>
                    <Row gutter={16}>
                      <Col span={12}>
                        <Card title="✅ المستحقات" type="inner">
                          <Descriptions column={1} bordered size="small">
                            <Descriptions.Item label="رواتب الرحلات">
                              ج.م {formatCurrency(selectedAccounting.total_salary)}
                            </Descriptions.Item>
                            <Descriptions.Item label="بدل الليل">
                              ج.م {formatCurrency(selectedAccounting.total_night_allowance)}
                            </Descriptions.Item>
                            <Descriptions.Item label="النولون">
                              ج.م {formatCurrency(selectedAccounting.total_nollon)}
                            </Descriptions.Item>
                            <Descriptions.Item label="فرق العهدة المسترد">
                              ج.م {formatCurrency(selectedAccounting.custody_refund)}
                            </Descriptions.Item>
                            <Descriptions.Item label="الإجمالي">
                              <strong>ج.م {formatCurrency(incomeAmount)}</strong>
                            </Descriptions.Item>
                          </Descriptions>
                        </Card>
                      </Col>
                      <Col span={12}>
                        <Card title="❌ الخصومات" type="inner">
                          <Descriptions column={1} bordered size="small">
                            <Descriptions.Item label="إجمالي العهدة">
                              ج.م {formatCurrency(selectedAccounting.total_available_custody)}
                            </Descriptions.Item>
                            <Descriptions.Item label="عهدة رحلات الشهر">
                              ج.م {formatCurrency(selectedAccounting.total_advance)}
                            </Descriptions.Item>
                              <Descriptions.Item label="إجمالي مصروفات الشهر">
                                <strong style={{ color: '#cf1322' }}>
                                  ج.م {formatCurrency(
                                    (selectedAccounting.journeys || []).reduce(
                                      (sum, journey) => sum + Number(journey.total_expenses || 0),
                                      0,
                                    ) || selectedAccounting.total_expenses
                                  )}
                                </strong>
                              </Descriptions.Item>
                            <Descriptions.Item label="العهدة (باقي بعد المصروفات)">
                              -ج.م {formatCurrency(selectedAccounting.remaining_custody)}
                            </Descriptions.Item>
                            <Descriptions.Item label="وقود مدفوع من العهدة">
                              ج.م {formatCurrency(selectedAccounting.total_fuel_paid_from_custody)}
                            </Descriptions.Item>
                            <Descriptions.Item label="السلف المنفصلة (تُخصم من المستحقات)">
                              -ج.م {formatCurrency(selectedAccounting.total_advances_given)}
                            </Descriptions.Item>
                                    <Descriptions.Item label="مخالفات مرورية على السائق">
                              -ج.م {formatCurrency(selectedAccounting.traffic_deductions)}
                            </Descriptions.Item>
                            <Descriptions.Item label="خصومات إضافية">
                                              -ج.م {formatCurrency(
                                                Number(selectedAccounting.correction_delta || 0) > 0
                                                  ? 0
                                                  : selectedAccounting.additional_deductions
                                              )}
                            </Descriptions.Item>
                            <Descriptions.Item label="فرق التصحيح المالي">
                              {Number(selectedAccounting.correction_delta || 0) > 0
                                ? `-ج.م ${formatCurrency(Math.abs(Number(selectedAccounting.correction_delta || 0)))} عليه للسائق`
                                : Number(selectedAccounting.correction_delta || 0) < 0
                                  ? `+ج.م ${formatCurrency(Math.abs(Number(selectedAccounting.correction_delta || 0)))} له على السائق`
                                  : 'ج.م 0.00'}
                            </Descriptions.Item>
                            {selectedAccounting.correction_reason && (
                              <Descriptions.Item label="سبب التصحيح">
                                {selectedAccounting.correction_reason}
                              </Descriptions.Item>
                            )}
                            <Descriptions.Item label="الإجمالي">
                              <strong>-ج.م {formatCurrency(selectedAccounting.total_due)}</strong>
                            </Descriptions.Item>
                          </Descriptions>
                        </Card>
                      </Col>
                    </Row>
                  </Card>

                  <Card title="⛽ تكلفة تشغيل الجراج" style={{ marginBottom: 20 }}>
                    <Statistic
                      title="إجمالي تكلفة السولار للرحلات"
                      value={Number(selectedAccounting.total_fuel_cost || 0)}
                      precision={2}
                      suffix="ج.م"
                    />
                    <Alert
                      message="تكلفة تشغيل على الجراج، ومش خصم من أجر السواق."
                      type="info"
                      showIcon
                      style={{ marginTop: 12 }}
                    />
                  </Card>

                  <Card title="المخالفات المرورية المحملة على السائق" style={{ marginBottom: 20 }}>
                    {selectedAccounting.traffic_entries?.length ? (
                      <Table
                        size="small"
                        rowKey="id"
                        pagination={false}
                        dataSource={selectedAccounting.traffic_entries}
                        columns={[
                          { title: 'رقم المخالفة', dataIndex: 'violation_number', key: 'violation_number' },
                          { title: 'التاريخ', dataIndex: 'violation_date', key: 'violation_date', render: (value) => value ? moment(value).format('DD/MM/YYYY') : '—' },
                          { title: 'البيان', dataIndex: 'description', key: 'description' },
                          { title: 'الحصة المحملة', dataIndex: 'amount', key: 'amount', render: (value) => `ج.م ${formatCurrency(value)}` },
                          { title: 'الحالة', dataIndex: 'status', key: 'status', render: (value) => <Tag color={value === 'open' ? 'gold' : 'green'}>{value === 'open' ? 'مفتوحة' : 'مسواة'}</Tag> },
                        ]}
                      />
                    ) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="لا توجد مخالفات مفتوحة للسائق في هذا الشهر" />}
                  </Card>

                  <Card title="ترحيل العهدة إلى نهاية الشهر" style={{ marginBottom: 20 }}>
                    <Descriptions column={2} bordered size="small">
                      <Descriptions.Item label="ترحيل من الشهور السابقة">
                        ج.م {formatCurrency(selectedAccounting.opening_custody_balance)}
                      </Descriptions.Item>
                      <Descriptions.Item label="الرصيد المرحل من الشهر السابق">
                        ج.م {formatCurrency(selectedAccounting.opening_carry_balance)}
                      </Descriptions.Item>
                      <Descriptions.Item label="عهدة الرحلات الحالية">
                        ج.م {formatCurrency(selectedAccounting.total_advance)}
                      </Descriptions.Item>
                      <Descriptions.Item label="حالة الترحيل">
                        {selectedAccounting.custody_carry_direction || 'لا يوجد ترحيل'}
                      </Descriptions.Item>
                      <Descriptions.Item label="قيمة الترحيل">
                        ج.م {formatCurrency(selectedAccounting.carry_balance)}
                      </Descriptions.Item>
                      <Descriptions.Item label="إجمالي العهدة المتاحة للشهر">
                        ج.م {formatCurrency(selectedAccounting.total_available_custody)}
                      </Descriptions.Item>
                    </Descriptions>
                  </Card>

                  <Card
                    title={`الرحلات المحتسبة في ${selectedAccounting.month_display}`}
                    style={{ marginBottom: 20 }}
                  >
                    {selectedAccounting.journeys?.length ? (
                      <Table
                        columns={journeyTableColumns}
                        dataSource={selectedAccounting.journeys}
                        rowKey="journey_number"
                        pagination={false}
                        size="small"
                        sticky={{ offsetHeader: 0 }}
                        scroll={{ x: 1050, y: 420 }}
                        expandable={{
                          expandedRowRender: (journey) => (
                            <Table
                              size="small"
                              rowKey="id"
                              pagination={false}
                              columns={legDetailsColumns}
                              dataSource={journey.legs || []}
                              sticky={{ offsetHeader: 0 }}
                              scroll={{ x: 1250, y: 300 }}
                            />
                          ),
                          rowExpandable: (journey) => Boolean(journey.legs?.length),
                          expandRowByClick: true,
                          expandedRowClassName: () => 'driver-accounting-expanded-row',
                        }}
                        summary={() => (
                          <Table.Summary.Row>
                            <Table.Summary.Cell index={0} colSpan={6}>
                              <strong>إجمالي الشهر</strong>
                            </Table.Summary.Cell>
                            <Table.Summary.Cell index={6}>
                              <strong>ج.م {formatCurrency(selectedAccounting.total_salary)}</strong>
                            </Table.Summary.Cell>
                            <Table.Summary.Cell index={7}>
                              <strong>ج.م {formatCurrency(
                                (selectedAccounting.journeys || []).reduce(
                                  (sum, journey) => sum + Number(journey.total_expenses || 0),
                                  0,
                                ) || selectedAccounting.total_expenses
                              )}</strong>
                            </Table.Summary.Cell>
                            <Table.Summary.Cell index={8}>
                              <strong>ج.م {formatCurrency(selectedAccounting.total_fuel_cost)}</strong>
                            </Table.Summary.Cell>
                            <Table.Summary.Cell index={9}>
                              <strong>ج.م {formatCurrency(selectedAccounting.total_advance)}</strong>
                            </Table.Summary.Cell>
                          </Table.Summary.Row>
                        )}
                      />
                    ) : (
                      <Empty description="لا توجد رحلات محتسبة لهذا السائق في هذا الشهر" />
                    )}
                  </Card>

                  {/* Final Result */}
                  <Card title="إجمالي المستحق النهائي" style={{ marginBottom: 20, borderTop: '4px solid #cf1322' }}>
                    <Statistic
                      title={netDirection}
                      value={Math.abs(netDriverAmount)}
                      precision={2}
                      suffix="ج.م"
                      valueStyle={{ color: netDirection === 'عليه للسائق' ? '#cf1322' : netDirection === 'له على الجراج' ? '#389e0d' : '#595959', fontWeight: 800 }}
                    />
                  </Card>

                  {/* Status */}
                  {selectedAccounting.is_paid && (
                    <Alert 
                      message={`تم الدفع بواسطة ${selectedAccounting.paid_by_name} في ${moment(selectedAccounting.paid_at).format('YYYY-MM-DD HH:mm')}`}
                      type="success"
                      showIcon
                      style={{ marginBottom: 20 }}
                    />
                  )}
                </>
              );
            })()}
          </div>
        ) : null}
        </Drawer>

      {/* Driver History Modal */}
      <Modal
        title={`📚 محاسبات ${selectedAccounting?.driver_username || ''}`}
        open={historyModalVisible}
        onCancel={() => {
          setHistoryModalVisible(false);
          setDriverHistory([]);
          setSelectedAccounting(null);
        }}
        width={900}
        footer={[
          <Button key="close" onClick={() => {
            setHistoryModalVisible(false);
            setDriverHistory([]);
            setSelectedAccounting(null);
          }}>
            إغلاق
          </Button>
        ]}
      >
        <div style={{ marginBottom: 16 }}>
          <Space>
            <Button type={historyStatus === 'all' ? 'primary' : 'default'} onClick={async () => {
              setHistoryStatus('all');
              if (selectedAccounting?.driver) {
                setHistoryLoading(true);
                const response = await accountingAPI.getAccountingHistory(selectedAccounting.driver, '');
                setDriverHistory(response.data);
                setHistoryLoading(false);
              }
            }}>الكل</Button>
            <Button type={historyStatus === 'pending' ? 'primary' : 'default'} onClick={async () => {
              setHistoryStatus('pending');
              if (selectedAccounting?.driver) {
                setHistoryLoading(true);
                const response = await accountingAPI.getAccountingHistory(selectedAccounting.driver, 'pending');
                setDriverHistory(response.data);
                setHistoryLoading(false);
              }
            }}>معلقة</Button>
            <Button type={historyStatus === 'paid' ? 'primary' : 'default'} onClick={async () => {
              setHistoryStatus('paid');
              if (selectedAccounting?.driver) {
                setHistoryLoading(true);
                const response = await accountingAPI.getAccountingHistory(selectedAccounting.driver, 'paid');
                setDriverHistory(response.data);
                setHistoryLoading(false);
              }
            }}>مدفوعة</Button>
          </Space>
        </div>
        {historyLoading ? (
          <Spin />
        ) : driverHistory.length === 0 ? (
          <Empty description="لا توجد محاسبات لهذا السائق" />
        ) : (
          <div style={{ display: 'grid', gap: 12 }}>
            {driverHistory.map((record) => (
              <Card
                key={record.id}
                hoverable
                onClick={() => handleOpenHistoryDetail(record)}
                style={{
                  borderRadius: 10,
                  border: record.is_paid ? '1px solid #52c41a' : '1px solid #faad14',
                  background: record.is_paid ? '#f6ffed' : '#fff7e6',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                  <div>
                    <div style={{ fontSize: 16, fontWeight: 700 }}>{record.month_display}</div>
                    <div style={{ color: '#666', marginTop: 4 }}>
                      الرحلات: {record.total_journeys} · المسافة: {record.total_distance} كم
                    </div>
                    <div style={{ color: '#666', marginTop: 2 }}>
                      الراتب النهائي: <strong>ج.م {formatCurrency(record.final_salary)}</strong>
                    </div>
                  </div>
                  <div style={{ textAlign: 'left' }}>
                    <Tag color={record.is_paid ? 'success' : 'warning'}>{record.is_paid ? 'مدفوعة' : 'معلقة'}</Tag>
                    <div style={{ color: '#888', fontSize: 12, marginTop: 6 }}>
                      اضغط لعرض التفاصيل
                    </div>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </Modal>

      {/* Deductions Modal */}
      <Modal
        title="✏️ تعديل الخصومات الإضافية"
        open={deductionsModalVisible}
        zIndex={2100}
        centered
        width={620}
        maskClosable={false}
        destroyOnHidden
        mask={{ style: { background: 'rgba(10, 25, 43, 0.48)' } }}
        onCancel={() => setDeductionsModalVisible(false)}
        footer={[
          <Button key="cancel" onClick={() => setDeductionsModalVisible(false)}>
            إلغاء
          </Button>,
          <Button 
            key="submit" 
            type="primary"
            onClick={() => deductionsForm.submit()}
          >
            حفظ التعديلات
          </Button>
        ]}
      >
        <Form
          form={deductionsForm}
          layout="vertical"
          onFinish={handleUpdateDeductions}
        >
          <Form.Item name="target_driver" label="السائق" initialValue={selectedAccounting?.driver}>
            <Select
              disabled
              options={uniqueDrivers.map((record) => ({
                value: record.driver,
                label: record.driver_name || record.driver_username,
              }))}
            />
          </Form.Item>
          <Form.Item name="target_month" label="الشهر المستهدف للخصم" initialValue={getSelectedMonthValue()}>
            <Select
              options={Array.from(
                new Map(
                  accounting
                    .filter((record) =>
                      !isPaidRecord(record)
                      && String(record.driver) === String(selectedAccounting?.driver)
                    )
                    .map((record) => [
                      `${record.year}-${String(record.month).padStart(2, '0')}`,
                      {
                        value: `${record.year}-${String(record.month).padStart(2, '0')}`,
                        label: record.month_display,
                      },
                    ])
                ).values()
              )}
            />
          </Form.Item>
          <Form.Item name="deduction_type" label="نوع الخصم" initialValue="additional" rules={[{ required: true }]}>
            <Select options={[
              { value: 'additional', label: 'خصم إضافي / غرامة / تأمين' },
              { value: 'traffic', label: 'مخالفة مرورية' },
              { value: 'advance', label: 'سلفة منفصلة' },
              { value: 'correction', label: 'تصحيح فرق شهر سابق' },
            ]} />
          </Form.Item>
          <Form.Item name="deduction_amount" label="قيمة الخصم" rules={[{ required: true, message: 'أدخل قيمة الخصم' }]}>
            <InputNumber
              min={0}
              step={0.01}
              precision={2}
              style={{ width: '100%' }}
            />
          </Form.Item>
          <Form.Item name="deduction_reason" label="سبب الخصم" rules={[{ required: true, message: 'اشرح سبب الخصم' }]}>
            <Input.TextArea rows={3} placeholder="اختر الخصم وأدخل سبب ترحيله للشهر المستهدف" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default DriverAccounting;
