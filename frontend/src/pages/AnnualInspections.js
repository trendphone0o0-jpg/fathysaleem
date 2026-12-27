import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Modal from '../components/AppModal';
import { Alert, Badge, Button, Card, Checkbox, Col, Empty, Form, Input, Radio, Row, Select, Spin, Statistic, Table, Tabs, Tag, message } from 'antd';
import { CheckCircleOutlined, EditOutlined, ExclamationCircleOutlined, FileTextOutlined, ReloadOutlined, ToolOutlined } from '@ant-design/icons';
import api, { fetchAllPages, maintenanceAPI } from '../services/api';
import dayjs from 'dayjs';

const resultLabels = { passed: 'ناجح', failed: 'راسب', conditional: 'ناجح بشروط' };

const AnnualInspections = () => {
  const [inspections, setInspections] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [resultFilter, setResultFilter] = useState('all');
  const [monthlyPlans, setMonthlyPlans] = useState([]);
  const [monthlyRecords, setMonthlyRecords] = useState([]);
  const [checklistOptions, setChecklistOptions] = useState([]);
  const [monthlyLoading, setMonthlyLoading] = useState(false);
  const [planModalOpen, setPlanModalOpen] = useState(false);
  const [inspectionModalOpen, setInspectionModalOpen] = useState(false);
  const [selectedPlan, setSelectedPlan] = useState(null);
  const [planForm] = Form.useForm();
  const [inspectionForm] = Form.useForm();

  const loadMonthlyInspections = useCallback(async () => {
    setMonthlyLoading(true);
    try {
      const [plans, records, checklist] = await Promise.all([
        fetchAllPages((params) => maintenanceAPI.getMonthlyInspectionPlans(params)),
        fetchAllPages((params) => maintenanceAPI.getMonthlyInspections(params)),
        maintenanceAPI.getMonthlyInspectionChecklist(),
      ]);
      setMonthlyPlans(plans);
      setMonthlyRecords(records);
      setChecklistOptions(checklist.data);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل الفحوص الشهرية');
    } finally {
      setMonthlyLoading(false);
    }
  }, []);

  const loadInspections = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get('/maintenance/inspections/');
      setInspections(response.data.results || response.data || []);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل سجلات الفحص السنوي');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadInspections(); }, [loadInspections]);
  useEffect(() => { loadMonthlyInspections(); }, [loadMonthlyInspections]);

  const counts = useMemo(() => ({
    total: inspections.length,
    passed: inspections.filter((item) => item.result === 'passed').length,
    failed: inspections.filter((item) => item.result === 'failed').length,
    expiring: inspections.filter((item) => item.expiry_date && dayjs(item.expiry_date).diff(dayjs(), 'day') <= 30 && dayjs(item.expiry_date).diff(dayjs(), 'day') >= 0).length,
  }), [inspections]);

  const filteredInspections = inspections.filter((inspection) => {
    const search = searchText.trim().toLowerCase();
    const matchesSearch = !search || [inspection.inspection_number, inspection.vehicle_plate, inspection.inspection_center].some((value) => String(value || '').toLowerCase().includes(search));
    return matchesSearch && (resultFilter === 'all' || inspection.result === resultFilter);
  });

  const columns = [
    { title: 'رقم الفحص', dataIndex: 'inspection_number', key: 'number', render: (value) => <strong>{value || '—'}</strong> },
    { title: 'المركبة', dataIndex: 'vehicle_plate', key: 'vehicle' },
    { title: 'نوع الفحص', dataIndex: 'inspection_type', key: 'type', render: (value) => value || 'سنوي' },
    { title: 'تاريخ الفحص', dataIndex: 'inspection_date', key: 'date', render: (value) => value ? dayjs(value).format('YYYY-MM-DD') : '—' },
    { title: 'تاريخ الانتهاء', dataIndex: 'expiry_date', key: 'expiry', render: (value) => value ? dayjs(value).format('YYYY-MM-DD') : '—' },
    { title: 'النتيجة', dataIndex: 'result', key: 'result', render: (value) => <Tag color={value === 'passed' ? 'green' : value === 'failed' ? 'red' : 'orange'}>{resultLabels[value] || value || 'غير محددة'}</Tag> },
    { title: 'المركز', dataIndex: 'inspection_center', key: 'center', render: (value) => value || '—' },
  ];

  const today = dayjs().format('YYYY-MM-DD');
  const duePlans = monthlyPlans.filter((plan) => plan.is_active && plan.next_due_date <= today);

  const openPlanEditor = (plan) => {
    setSelectedPlan(plan);
    planForm.setFieldsValue({
      selection_mode: plan.selection_mode,
      selected_items: plan.selection_mode === 'all' ? [] : plan.selected_items,
    });
    setPlanModalOpen(true);
  };

  const savePlan = async (values) => {
    try {
      await maintenanceAPI.updateMonthlyInspectionPlan(selectedPlan.id, {
        vehicle: selectedPlan.vehicle,
        selection_mode: values.selection_mode,
        selected_items: values.selection_mode === 'all' ? [] : values.selected_items,
        next_due_date: selectedPlan.next_due_date,
        is_active: selectedPlan.is_active,
      });
      message.success('تم تحديث خطة الفحص الشهري');
      setPlanModalOpen(false);
      await loadMonthlyInspections();
    } catch (error) {
      message.error(error.response?.data?.selected_items?.[0] || error.response?.data?.detail || 'تعذر حفظ خطة الفحص');
    }
  };

  const openInspection = (plan) => {
    setSelectedPlan(plan);
    inspectionForm.setFieldsValue({
      results: plan.checklist.map(({ key }) => ({ item: key, result: 'passed' })),
      notes: '',
    });
    setInspectionModalOpen(true);
  };

  const saveInspection = async (values) => {
    try {
      await maintenanceAPI.createMonthlyInspection({
        plan_id: selectedPlan.id,
        results: values.results,
        notes: values.notes || '',
      });
      message.success('تم تسجيل الفحص الشهري وتحديد موعد الفحص القادم');
      setInspectionModalOpen(false);
      await loadMonthlyInspections();
    } catch (error) {
      const data = error.response?.data;
      message.error(data?.plan_id?.[0] || data?.results?.[0] || data?.detail || 'تعذر تسجيل الفحص');
    }
  };

  const planColumns = [
    { title: 'المركبة', dataIndex: 'vehicle_plate', key: 'vehicle' },
    {
      title: 'بنود الفحص',
      dataIndex: 'checklist',
      key: 'checklist',
      render: (items = []) => items.map(({ label }) => label).join('، '),
    },
    {
      title: 'موعد الفحص القادم',
      dataIndex: 'next_due_date',
      key: 'next_due_date',
      render: (value, plan) => <Tag color={plan.is_active && value <= today ? 'red' : 'blue'}>{dayjs(value).format('YYYY-MM-DD')}</Tag>,
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, plan) => (
        <>
          <Button size="small" icon={<EditOutlined />} onClick={() => openPlanEditor(plan)}>تحديد البنود</Button>
          {plan.is_active && plan.next_due_date <= today && (
            <Button size="small" type="primary" icon={<CheckCircleOutlined />} onClick={() => openInspection(plan)} style={{ marginInlineStart: 8 }}>
              تسجيل الفحص
            </Button>
          )}
        </>
      ),
    },
  ];

  const monthlyRecordColumns = [
    { title: 'المركبة', dataIndex: 'vehicle_plate', key: 'vehicle' },
    { title: 'تاريخ الفحص', dataIndex: 'inspection_date', key: 'date', render: (value) => dayjs(value).format('YYYY-MM-DD') },
    { title: 'المسؤول عن الفحص', dataIndex: 'inspector_name', key: 'inspector' },
    {
      title: 'النتائج',
      dataIndex: 'results',
      key: 'results',
      render: (results = []) => results.map((item) => (
        <Tag key={item.item} color={item.result === 'passed' ? 'green' : item.result === 'needs_attention' ? 'red' : 'default'}>
          {item.label}: {item.result === 'passed' ? 'سليم' : item.result === 'needs_attention' ? 'يحتاج صيانة' : 'لا ينطبق'}
        </Tag>
      )),
    },
    { title: 'ملاحظات', dataIndex: 'notes', key: 'notes', render: (value) => value || '—' },
  ];

  return (
    <div dir="rtl" style={{ padding: 20 }}>
      <div className="page-header" style={{ marginBottom: 20 }}><div><h1 style={{ marginBottom: 4 }}>فحوص المركبات</h1><span style={{ color: '#64748b' }}>الفحص الشهري الدوري والفحص السنوي وتواريخ الصلاحية</span></div><Button icon={<ReloadOutlined />} onClick={() => { loadInspections(); loadMonthlyInspections(); }}>تحديث</Button></div>
      <Tabs items={[
        {
          key: 'monthly',
          label: <>الفحص الشهري <Badge count={duePlans.length} offset={[8, -2]} /></>,
          children: (
            <>
              {duePlans.length > 0 && (
                <Alert
                  type="warning"
                  showIcon
                  message={`يوجد ${duePlans.length} مركبة مستحقة للفحص الشهري`}
                  description="تظهر هذه المركبات أيضًا في مركز التنبيهات إلى حين تسجيل الفحص."
                  style={{ marginBottom: 16 }}
                />
              )}
              <Card title={<><ToolOutlined /> خطط الفحص الدوري</>} style={{ marginBottom: 20 }}>
                <Spin spinning={monthlyLoading}>
                  {monthlyPlans.length
                    ? <Table columns={planColumns} dataSource={monthlyPlans} rowKey="id" pagination={{ pageSize: 10 }} scroll={{ x: 900 }} />
                    : <Empty description="لا توجد خطط فحص للمركبات" />}
                </Spin>
              </Card>
              <Card title="سجل الفحوص الشهرية">
                <Spin spinning={monthlyLoading}>
                  {monthlyRecords.length
                    ? <Table columns={monthlyRecordColumns} dataSource={monthlyRecords} rowKey="id" pagination={{ pageSize: 10 }} scroll={{ x: 1000 }} />
                    : <Empty description="لم يتم تسجيل فحوص شهرية بعد" />}
                </Spin>
              </Card>
            </>
          ),
        },
        {
          key: 'annual',
          label: 'الفحص السنوي',
          children: (
            <>
      <Row gutter={[16, 16]} style={{ marginBottom: 20 }}><Col xs={24} sm={6}><Card><Statistic title="إجمالي الفحوص" value={counts.total} prefix={<FileTextOutlined />} /></Card></Col><Col xs={24} sm={6}><Card><Statistic title="ناجح" value={counts.passed} valueStyle={{ color: '#389e0d' }} prefix={<CheckCircleOutlined />} /></Card></Col><Col xs={24} sm={6}><Card><Statistic title="راسب" value={counts.failed} valueStyle={{ color: '#cf1322' }} prefix={<ExclamationCircleOutlined />} /></Card></Col><Col xs={24} sm={6}><Card><Statistic title="ينتهي قريبًا" value={counts.expiring} valueStyle={{ color: '#d46b08' }} /></Card></Col></Row>
      {counts.failed > 0 && <Alert type="error" showIcon message={`يوجد ${counts.failed} فحص راسب`} description="راجع حالة المركبات قبل إتاحتها للتشغيل." style={{ marginBottom: 20 }} />}
      <Card><Row gutter={[12, 12]} style={{ marginBottom: 16 }}><Col xs={24} md={16}><Input allowClear prefix="🔎" placeholder="ابحث برقم الفحص أو السيارة أو المركز" value={searchText} onChange={(event) => setSearchText(event.target.value)} /></Col><Col xs={24} md={8}><Select value={resultFilter} onChange={setResultFilter} style={{ width: '100%' }} options={[{ value: 'all', label: 'كل النتائج' }, { value: 'passed', label: 'ناجح' }, { value: 'conditional', label: 'ناجح بشروط' }, { value: 'failed', label: 'راسب' }]} /></Col></Row><Spin spinning={loading}>{filteredInspections.length ? <Table columns={columns} dataSource={filteredInspections} rowKey="id" pagination={{ pageSize: 15 }} scroll={{ x: 1000 }} /> : <Empty description="لا توجد سجلات فحص مطابقة" />}</Spin></Card>
            </>
          ),
        },
      ]} />

      <Modal
        title={`خطة الفحص الشهري - ${selectedPlan?.vehicle_plate || ''}`}
        open={planModalOpen}
        onCancel={() => setPlanModalOpen(false)}
        onOk={() => planForm.submit()}
        width={700}
      >
        <Form form={planForm} layout="vertical" onFinish={savePlan}>
          <Form.Item label="البنود المطلوب فحصها" name="selection_mode" rules={[{ required: true }]}>
            <Radio.Group>
              <Radio value="all">فحص جميع البنود</Radio>
              <Radio value="selected">اختيار بنود محددة فقط</Radio>
            </Radio.Group>
          </Form.Item>
          <Form.Item noStyle shouldUpdate={(previous, current) => previous.selection_mode !== current.selection_mode}>
            {({ getFieldValue }) => getFieldValue('selection_mode') === 'selected' && (
              <Form.Item name="selected_items" rules={[{ required: true, type: 'array', min: 1, message: 'حدد بند فحص واحداً على الأقل' }]}>
                <Checkbox.Group style={{ display: 'grid', gap: 8 }}>
                  {checklistOptions.map(({ key, label }) => <Checkbox key={key} value={key}>{label}</Checkbox>)}
                </Checkbox.Group>
              </Form.Item>
            )}
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`تسجيل الفحص الشهري - ${selectedPlan?.vehicle_plate || ''}`}
        open={inspectionModalOpen}
        onCancel={() => setInspectionModalOpen(false)}
        onOk={() => inspectionForm.submit()}
        width={750}
      >
        <Form form={inspectionForm} layout="vertical" onFinish={saveInspection}>
          {(selectedPlan?.checklist || []).map(({ key, label }, index) => (
            <Form.Item key={key} label={label} name={['results', index, 'result']} rules={[{ required: true }]}>
              <Select options={[
                { value: 'passed', label: 'سليم' },
                { value: 'needs_attention', label: 'يحتاج إلى صيانة' },
                { value: 'not_applicable', label: 'لا ينطبق' },
              ]} />
            </Form.Item>
          ))}
          {(selectedPlan?.checklist || []).map(({ key }, index) => (
            <Form.Item key={`${key}-item`} name={['results', index, 'item']} hidden><Input /></Form.Item>
          ))}
          <Form.Item label="ملاحظات" name="notes"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AnnualInspections;
