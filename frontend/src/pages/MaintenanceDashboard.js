import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Col, DatePicker, Form, Input, InputNumber, Modal, Radio, Row, Select, Space, Statistic, Table, Tabs, Tag, message } from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { maintenanceAPI, sparePartsAPI, vehicleAPI, fetchAllPages, downloadExport } from '../services/api';
import dayjs from 'dayjs';

const statusLabels = {
  pending: 'معلق', submitted: 'مقدم', approved: 'معتمد', in_progress: 'قيد التنفيذ',
  completed: 'مكتمل', closed: 'مغلق', cancelled: 'ملغى', draft: 'مسودة', waiting_parts: 'بانتظار القطع',
};

const MaintenanceDashboard = () => {
  const [records, setRecords] = useState([]);
  const [requests, setRequests] = useState([]);
  const [orders, setOrders] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [centers, setCenters] = useState([]);
  const [units, setUnits] = useState([]);
  const [repairOrders, setRepairOrders] = useState([]);
  const [removedParts, setRemovedParts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [requestVisible, setRequestVisible] = useState(false);
  const [repairVisible, setRepairVisible] = useState(false);
  const [completeRepairVisible, setCompleteRepairVisible] = useState(false);
  const [serviceCenterVisible, setServiceCenterVisible] = useState(false);
  const [externalWorkshopVisible, setExternalWorkshopVisible] = useState(false);
  const [serviceCenterForm] = Form.useForm();
  const [externalWorkshopForm] = Form.useForm();
  const [selectedRepairOrder, setSelectedRepairOrder] = useState(null);
  const [completeRepairForm] = Form.useForm();
  const [requestForm] = Form.useForm();
  const [repairForm] = Form.useForm();
  const [settlementVisible, setSettlementVisible] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [settlementForm] = Form.useForm();
  const [settlementUsage, setSettlementUsage] = useState([]);
  const [requestSearch, setRequestSearch] = useState('');
  const [requestStatus, setRequestStatus] = useState('all');
  const [orderStatus, setOrderStatus] = useState('all');
  const [orderDateRange, setOrderDateRange] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allRecords, allRequests, allOrders, allVehicles, allCenters, allUnits, allRepairs, allRemoved] = await Promise.all([
        fetchAllPages((params) => maintenanceAPI.getMaintenance(params)),
        fetchAllPages((params) => maintenanceAPI.getRequests(params)),
        fetchAllPages((params) => maintenanceAPI.getOrders(params)),
        fetchAllPages(vehicleAPI.getVehicles),
        fetchAllPages(maintenanceAPI.getServiceCenters),
        fetchAllPages(sparePartsAPI.getPartUnits),
        fetchAllPages(sparePartsAPI.getPartRepairOrders),
        fetchAllPages(sparePartsAPI.getRemovedParts),
      ]);
      setRecords(allRecords); setRequests(allRequests); setOrders(allOrders); setVehicles(allVehicles);
      setCenters(allCenters); setUnits(allUnits); setRepairOrders(allRepairs); setRemovedParts(allRemoved);
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل بيانات الصيانة'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const createRequest = async (values) => {
    try {
      const maintenanceResponse = await maintenanceAPI.createMaintenance({
        vehicle: values.vehicle,
        type: values.request_type === 'accident' ? 'repair' : values.request_type === 'inspection' ? 'inspection' : 'repair',
        description: values.issue_description
          ? `${values.issue_summary}\n${values.issue_description}`
          : values.issue_summary,
        start_date: values.start_date ? values.start_date.toISOString() : new Date().toISOString(),
        notes: values.issue_summary,
      });
      await maintenanceAPI.createRequest({
        vehicle: values.vehicle,
        request_type: values.request_type,
        issue_summary: values.issue_summary,
        issue_description: values.issue_description || '',
        priority: values.priority,
        maintenance: maintenanceResponse.data.id,
      });
      message.success('تم تسجيل طلب الصيانة');
      setRequestVisible(false); requestForm.resetFields(); load();
      const orderResponse = await maintenanceAPI.getOrders();
      const orderList = orderResponse.data.results || orderResponse.data || [];
      const latest = [...orderList]
        .sort((left, right) => new Date(right.created_at) - new Date(left.created_at))[0];
      if (latest) await printMaintenanceOrder(latest, 'pdf');
    } catch (error) {
      const data = error.response?.data || {};
      const fieldMessage = Object.values(data).flat().filter(Boolean)[0];
      message.error(fieldMessage || error.response?.data?.detail || 'تعذر إنشاء الطلب');
    }
  };

  const createRepair = async (values) => {
    try {
      await sparePartsAPI.createPartRepairOrder({
        units: values.units,
        maintenance: values.maintenance || undefined,
        location: values.location,
        service_center: values.location === 'service_center' ? values.service_center : undefined,
        external_workshop: values.location === 'external_workshop' ? values.external_workshop : '',
        notes: values.notes,
      });
      message.success('تم إرسال القطع لأمر صيانة');
      setRepairVisible(false); repairForm.resetFields(); load();
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر إنشاء أمر إصلاح القطع'); }
  };

  const saveServiceCenter = async (values) => {
    try {
      await maintenanceAPI.createServiceCenter(values);
      message.success('تمت إضافة مركز الخدمة');
      setServiceCenterVisible(false);
      serviceCenterForm.resetFields();
      await load();
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر إضافة مركز الخدمة');
    }
  };

  const saveExternalWorkshop = async (values) => {
    try {
      await maintenanceAPI.createServiceCenter({
        name: values.name,
        contact_person: values.contact_person,
        phone: values.phone,
        specialization: values.specialization || 'general',
        location: values.location || '',
        hourly_rate: Number(values.hourly_rate || 0),
        is_approved: true,
        notes: values.notes || '',
      });
      message.success('تمت إضافة الورشة الخارجية');
      setExternalWorkshopVisible(false);
      externalWorkshopForm.resetFields();
      await load();
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر إضافة الورشة الخارجية');
    }
  };

  const openCompleteRepair = (order) => {
    setSelectedRepairOrder(order);
    completeRepairForm.resetFields();
    completeRepairForm.setFieldsValue({
      repair_cost: order.repair_cost || 0,
      destination: 'recycled_stock',
    });
    setCompleteRepairVisible(true);
  };

  const completeRepair = async (values) => {
    if (!selectedRepairOrder) return;
    try {
      await sparePartsAPI.completePartRepairOrder(selectedRepairOrder.id, values);
      message.success('تم إكمال أمر إصلاح القطع وتسجيل المصير النهائي');
      setCompleteRepairVisible(false);
      setSelectedRepairOrder(null);
      completeRepairForm.resetFields();
      await load();
    } catch (error) {
      const data = error.response?.data || {};
      message.error(data.detail || data.destination?.[0] || 'تعذر إكمال أمر إصلاح القطع');
    }
  };

  const activeRecords = records.filter((item) => ['pending', 'in_progress'].includes(item.status)).length;
  const maintenanceUnits = units.filter((item) => item.status === 'maintenance');
  const filteredOrders = useMemo(() => orders.filter((order) => {
    const matchesStatus = orderStatus === 'all' || order.status === orderStatus;
    const matchesDate = !orderDateRange
      || (!orderDateRange[0] && !orderDateRange[1])
      || (!orderDateRange[0] || order.created_at?.slice(0, 10) >= orderDateRange[0].format('YYYY-MM-DD'))
      && (!orderDateRange[1] || order.created_at?.slice(0, 10) <= orderDateRange[1].format('YYYY-MM-DD'));
    return matchesStatus && matchesDate;
  }), [orders, orderStatus, orderDateRange]);
  const printMaintenanceOrder = async (order, format = 'pdf') => {
    const headers = ['رقم الأمر', 'المركبة', 'العنوان', 'الحالة', 'التكلفة التقديرية', 'تاريخ الإنشاء'];
    const rows = [{
      'رقم الأمر': order.order_number,
      'المركبة': order.vehicle_plate,
      'العنوان': order.title,
      'الحالة': statusLabels[order.status] || order.status,
      'التكلفة التقديرية': `${Number(order.estimated_cost || 0).toLocaleString('ar-EG')} ج.م`,
      'تاريخ الإنشاء': order.created_at ? order.created_at.slice(0, 10) : '',
    }];
    try {
      await downloadExport('/reports/export/', format, `امر_صيانة_${order.order_number}`, {
        title: `أمر صيانة ${order.order_number}`,
        headers,
        rows,
      });
      message.success('تم إنشاء وتنزيل أمر الصيانة');
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر طباعة أمر الصيانة');
    }
  };

  const openMaintenanceSettlement = async (order) => {
    setSelectedOrder(order);
    setSettlementUsage([]);
    settlementForm.resetFields();
    settlementForm.setFieldsValue({
      performed_by: '',
      service_location: 'internal',
      results_summary: '',
      cost_responsibility: 'garage',
      labor_cost: 0,
      other_cost: 0,
    });
    if (order.maintenance) {
      try {
        const response = await sparePartsAPI.getMaintenanceUsage({ maintenance_id: order.maintenance });
        const usages = response.data.results || response.data || [];
        setSettlementUsage(usages);
      } catch (error) {
        message.error(error.response?.data?.detail || 'تعذر تحميل قطع الصيانة المستخدمة');
      }
    }
    setSettlementVisible(true);
  };

  const submitMaintenanceSettlement = async (values) => {
    if (!selectedOrder?.maintenance) {
      message.error('أمر الصيانة غير مرتبط بسجل صيانة');
      return;
    }
    try {
      await maintenanceAPI.finishMaintenance(selectedOrder.maintenance, values);
      message.success('تم إنهاء الصيانة واعتماد تسويتها النهائية');
      setSettlementVisible(false);
      setSelectedOrder(null);
      await load();
    } catch (error) {
      const data = error.response?.data || {};
      message.error(data.error || data.detail || 'تعذر إنهاء وتسوية الصيانة');
    }
  };

  const decideRemovedPart = (part, outcome) => {
    Modal.confirm({
      title: outcome === 'scrapped' ? 'تصنيف القطعة كهدّال؟' : 'إرسال القطعة للصيانة؟',
      content: 'لن يمكن اعتماد أمر الصيانة المرتبط قبل إتمام القرار وتحديد المصير النهائي.',
      okText: 'اعتماد القرار',
      cancelText: 'إلغاء',
      onOk: async () => {
        try {
          await sparePartsAPI.inspectRemovedPart(part.id, {
            outcome,
            inspection_notes: outcome === 'scrapped' ? 'تم تصنيفها هالكًا' : 'تم إرسالها للصيانة والإصلاح',
          });
          message.success(outcome === 'scrapped' ? 'تم تصنيف القطعة هالكًا' : 'تم إرسال القطعة للصيانة');
          await load();
        } catch (error) {
          message.error(error.response?.data?.detail || 'تعذر تسجيل قرار القطعة المستبدلة');
        }
      },
    });
  };
  const filteredRequests = useMemo(() => {
    const search = requestSearch.trim().toLowerCase();
    return requests.filter((item) =>
      (requestStatus === 'all' || item.status === requestStatus)
      && (!search || [item.vehicle_plate, item.issue_summary, item.request_type_display]
        .some((value) => String(value || '').toLowerCase().includes(search)))
    );
  }, [requests, requestSearch, requestStatus]);

  return (
    <div dir="rtl" className="maintenance-page">
      <div className="maintenance-page-header">
        <div><h1 style={{ margin: 0 }}>الصيانة وأوامر القطع</h1><small>ربط المركبة والصيانة والقطع والمخازن والورش الخارجية</small></div>
        <Button icon={<ReloadOutlined />} onClick={load}>تحديث</Button>
      </div>
      <Row gutter={[12, 12]} className="maintenance-metrics">
        <Col xs={12} sm={6}><Card><Statistic title="طلبات الصيانة" value={requests.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="أوامر الصيانة" value={orders.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="سجلات نشطة" value={activeRecords} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="قطع قيد الصيانة" value={maintenanceUnits.length} /></Card></Col>
      </Row>
      <Tabs items={[
        { key: 'requests', label: 'طلبات الصيانة', children:
          <Card extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setRequestVisible(true)}>طلب جديد</Button>}>
            <div className="maintenance-filter-bar">
              <Input
                allowClear
                prefix="🔎"
                placeholder="ابحث بالمركبة أو ملخص العطل"
                value={requestSearch}
                onChange={(event) => setRequestSearch(event.target.value)}
              />
              <Select value={requestStatus} onChange={setRequestStatus}>
                <Select.Option value="all">كل الحالات</Select.Option>
                <Select.Option value="pending">معلق</Select.Option>
                <Select.Option value="submitted">مقدم</Select.Option>
                <Select.Option value="approved">معتمد</Select.Option>
                <Select.Option value="in_progress">قيد التنفيذ</Select.Option>
                <Select.Option value="completed">مكتمل</Select.Option>
                <Select.Option value="cancelled">ملغى</Select.Option>
              </Select>
              <Tag color="blue">{filteredRequests.length} طلب</Tag>
            </div>
            <Table
              rowKey="id"
              loading={loading}
              dataSource={filteredRequests}
              pagination={{ pageSize: 12, showSizeChanger: true, showTotal: (total) => `إجمالي ${total} طلب` }}
              scroll={{ x: 700 }}
              columns={[
                { title: 'المركبة', dataIndex: 'vehicle_plate' },
                { title: 'النوع', dataIndex: 'request_type_display' },
                { title: 'ملخص العطل', dataIndex: 'issue_summary', ellipsis: true },
                { title: 'الأولوية', dataIndex: 'priority_display' },
                { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'completed' ? 'green' : v === 'cancelled' ? 'red' : 'blue'}>{statusLabels[v] || v}</Tag> },
              ]}
            />
          </Card>
        },
        { key: 'orders', label: 'أوامر الصيانة', children: (
          <Card>
            <div className="maintenance-filter-bar">
              <Select value={orderStatus} onChange={setOrderStatus} style={{ minWidth: 180 }}>
                <Select.Option value="all">كل الحالات</Select.Option>
                <Select.Option value="draft">مسودة</Select.Option>
                <Select.Option value="approved">معتمد</Select.Option>
                <Select.Option value="waiting_parts">بانتظار القطع</Select.Option>
                <Select.Option value="in_progress">قيد التنفيذ</Select.Option>
                <Select.Option value="completed">مكتمل</Select.Option>
                <Select.Option value="closed">مغلق</Select.Option>
              </Select>
              <DatePicker.RangePicker value={orderDateRange} onChange={setOrderDateRange} style={{ minWidth: 260 }} />
              <Tag color="blue">{filteredOrders.length} أمر</Tag>
            </div>
            <Table
              rowKey="id"
              loading={loading}
              dataSource={filteredOrders}
              pagination={{ pageSize: 12, showSizeChanger: true, showTotal: (total) => `إجمالي ${total} أمر` }}
              scroll={{ x: 900 }}
              columns={[
                { title: 'رقم الأمر', dataIndex: 'order_number' },
                { title: 'المركبة', dataIndex: 'vehicle_plate' },
                { title: 'العنوان', dataIndex: 'title' },
                { title: 'تاريخ الإنشاء', dataIndex: 'created_at', render: (value) => value ? value.slice(0, 10) : '—' },
                { title: 'التكلفة التقديرية', dataIndex: 'estimated_cost', render: (v) => `${Number(v || 0).toLocaleString('ar-EG')} ج.م` },
                { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'closed' || v === 'completed' ? 'green' : v === 'cancelled' ? 'red' : 'gold'}>{statusLabels[v] || v}</Tag> },
                { title: 'الإجراءات', key: 'actions', render: (_, order) => (
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {['draft', 'waiting_parts', 'in_progress'].includes(order.status) && (
                      <Button size="small" type="primary" onClick={() => openMaintenanceSettlement(order)}>تسوية وإنهاء</Button>
                    )}
                    <Button size="small" onClick={() => printMaintenanceOrder(order, 'pdf')}>طباعة PDF</Button>
                    <Button size="small" onClick={() => printMaintenanceOrder(order, 'xlsx')}>Excel</Button>
                  </div>
                ) },
              ]}
            />
          </Card>
        ) },
        { key: 'records', label: 'سجلات التنفيذ', children: <Card><Table rowKey="id" loading={loading} dataSource={records} pagination={{ pageSize: 12 }} columns={[
          { title: 'المركبة', dataIndex: ['vehicle', 'plate_number'], render: (_, r) => r.vehicle_plate || r.vehicle?.plate_number || r.vehicle },
          { title: 'نوع الصيانة', dataIndex: 'type' }, { title: 'المكان', dataIndex: 'maintenance_location' },
          { title: 'الوصف', dataIndex: 'description', ellipsis: true },
          { title: 'تكلفة القطع', dataIndex: 'parts_cost', render: (v) => `${Number(v || 0).toLocaleString('ar-EG')} ج.م` },
          { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'completed' ? 'green' : v === 'cancelled' ? 'red' : 'blue'}>{statusLabels[v] || v}</Tag> },
        ]} />
        </Card> },
        { key: 'external', label: 'ورش وإصلاح القطع', children: <Card extra={
          <Space wrap>
            <Button onClick={() => setServiceCenterVisible(true)}>إضافة مركز خدمة</Button>
            <Button onClick={() => setExternalWorkshopVisible(true)}>إضافة ورشة خارجية</Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setRepairVisible(true)}>إرسال قطع للصيانة</Button>
          </Space>
        }>
          <Row gutter={[12, 12]} style={{ marginBottom: 16 }}>
            <Col xs={24} md={8}><Card><Statistic title="مراكز وخدمات معتمدة" value={centers.length} /></Card></Col>
            <Col xs={24} md={8}><Card><Statistic title="أوامر الإصلاح النشطة" value={repairOrders.filter((order) => order.status === 'in_progress').length} /></Card></Col>
            <Col xs={24} md={8}><Card><Statistic title="تكلفة إصلاحات مسجلة" value={repairOrders.reduce((sum, order) => sum + Number(order.repair_cost || 0), 0)} precision={2} suffix="ج.م" /></Card></Col>
          </Row>
          <Table rowKey="id" loading={loading} dataSource={repairOrders} pagination={{ pageSize: 12 }} scroll={{ x: 900 }} columns={[
          { title: 'رقم الأمر', dataIndex: 'id' }, { title: 'المكان', dataIndex: 'location_display' },
          { title: 'الورشة', dataIndex: 'service_center_name', render: (v, r) => v || r.external_workshop || '—' },
          { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'repaired' ? 'green' : v === 'not_repairable' ? 'red' : 'gold'}>{v === 'repaired' ? 'تم الإصلاح' : v === 'not_repairable' ? 'تعذر الإصلاح' : 'قيد الصيانة'}</Tag> },
          { title: 'تكلفة الإصلاح', dataIndex: 'repair_cost', render: (v) => `${Number(v || 0).toLocaleString('ar-EG')} ج.م` },
          { title: 'ملاحظات', dataIndex: 'notes', ellipsis: true },
          { title: 'الإجراءات', key: 'actions', render: (_, order) => order.status === 'in_progress'
            ? <Button size="small" type="primary" onClick={() => openCompleteRepair(order)}>إتمام أمر الإصلاح</Button>
            : <Tag>{order.status === 'repaired' ? 'تم الاعتماد' : 'تم التصنيف هالكًا'}</Tag>
          },
        ]} /></Card> },
        { key: 'removed', label: 'القطع المستبدلة', children: <Card><Table rowKey="id" loading={loading} dataSource={removedParts} pagination={{ pageSize: 12 }} columns={[
          { title: 'القطعة', dataIndex: 'spare_part_name', render: (_, r) => r.spare_part_name || r.spare_part },
          { title: 'المركبة', dataIndex: 'vehicle_plate', render: (v, r) => v || r.vehicle_plate || '—' },
          { title: 'الكمية', dataIndex: 'quantity' }, { title: 'الحالة', dataIndex: 'status' },
          { title: 'سبب الفك', dataIndex: 'removal_reason', ellipsis: true },
          { title: 'قرار المصير', key: 'outcome', render: (_, part) => part.status === 'awaiting_inspection'
            ? (
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <Button size="small" onClick={() => decideRemovedPart(part, 'reconditioning')}>للصيانة والإصلاح</Button>
                <Button size="small" danger onClick={() => decideRemovedPart(part, 'scrapped')}>للهالك</Button>
              </div>
            )
            : <Tag color={part.status === 'scrapped' ? 'red' : 'gold'}>{part.status === 'scrapped' ? 'هالك' : part.status === 'reconditioning' ? 'للصيانة والإصلاح' : part.status_display || part.status}</Tag>
          },
        ]} /></Card> },
      ]} />

      <Modal open={settlementVisible} title={`تسوية إنهاء أمر الصيانة ${selectedOrder?.order_number || ''}`} onCancel={() => setSettlementVisible(false)} onOk={() => settlementForm.submit()} destroyOnHidden width={700}>
        <Alert
          type="info"
          showIcon
          message="يتم احتساب تكلفة الصيانة النهائية من القطع المستخدمة والعمل والمصروفات الإضافية."
          style={{ marginBottom: 16 }}
        />
        <Form form={settlementForm} layout="vertical" onFinish={submitMaintenanceSettlement}>
          <Card size="small" title="القطع المستخدمة المحملة تلقائيًا" style={{ marginBottom: 16 }}>
            {settlementUsage.length ? (
              <Table
                size="small"
                pagination={false}
                rowKey="id"
                dataSource={settlementUsage}
                columns={[
                  { title: 'القطعة', dataIndex: 'spare_part_name' },
                  { title: 'الكمية', dataIndex: 'quantity_used' },
                  { title: 'سعر الوحدة', dataIndex: 'unit_cost', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
                  { title: 'الإجمالي', dataIndex: 'total_cost', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
                ]}
                summary={() => (
                  <Table.Summary.Row>
                    <Table.Summary.Cell index={0}>إجمالي القطع</Table.Summary.Cell>
                    <Table.Summary.Cell index={1}>{settlementUsage.reduce((sum, item) => sum + Number(item.quantity_used || 0), 0)}</Table.Summary.Cell>
                    <Table.Summary.Cell index={2} />
                    <Table.Summary.Cell index={3}>
                      <strong>{settlementUsage.reduce((sum, item) => sum + Number(item.total_cost || 0), 0).toLocaleString('ar-EG')} ج.م</strong>
                    </Table.Summary.Cell>
                  </Table.Summary.Row>
                )}
              />
            ) : (
              <Alert type="warning" showIcon message="لم تُسجل قطع غيار مستخدمة لهذا الأمر" />
            )}
          </Card>
          <Form.Item name="performed_by" label="الفني أو جهة التنفيذ" rules={[{ required: true, message: 'أدخل جهة التنفيذ' }]}><Input /></Form.Item>
          <Form.Item name="service_location" label="مكان التنفيذ" rules={[{ required: true }]}><Select options={[{ value: 'internal', label: 'ورشة الجراج' }, { value: 'external', label: 'ورشة خارجية' }, { value: 'service_center', label: 'مركز خدمة' }]} /></Form.Item>
          <Form.Item name="labor_cost" label="تكلفة العمالة (ج.م)" initialValue={0}><Input type="number" min={0} step={0.01} /></Form.Item>
          <Form.Item name="other_cost" label="مصروفات إضافية (ج.م)" initialValue={0}><Input type="number" min={0} step={0.01} /></Form.Item>
          <Form.Item name="cost_responsibility" label="المتحمل للتكلفة" initialValue="garage"><Select options={[{ value: 'garage', label: 'الجراج' }, { value: 'driver', label: 'السائق' }]} /></Form.Item>
          <Form.Item name="results_summary" label="نتيجة الصيانة" rules={[{ required: true, message: 'أدخل نتيجة الصيانة' }]}><Input.TextArea rows={3} /></Form.Item>
          <Form.Item name="defects_fixed" label="الأعطال التي تم إصلاحها"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="parts_replaced" label="بيان القطع المستخدمة/المستبدلة"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="notes" label="ملاحظات التسوية"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={requestVisible} title="طلب صيانة جديد" onCancel={() => setRequestVisible(false)} onOk={() => requestForm.submit()} destroyOnHidden>
        <Alert type="info" showIcon message="إنشاء الطلب لا يحجز قطعًا ولا يغير مخزونًا حتى اعتماد أمر الصيانة." style={{ marginBottom: 16 }} />
        <Form form={requestForm} layout="vertical" onFinish={createRequest}>
          <Form.Item name="start_date" label="تاريخ الأمر" initialValue={dayjs()} rules={[{ required: true, message: 'تاريخ أمر الصيانة مطلوب' }]}>
            <DatePicker showTime style={{ width: '100%' }} format="YYYY-MM-DD HH:mm" />
          </Form.Item>
          <Form.Item name="vehicle" label="المركبة" rules={[{ required: true }]}><Select>{vehicles.map((item) => <Select.Option key={item.id} value={item.id}>{item.plate_number} - {item.brand || ''} {item.model || ''}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="request_type" label="نوع الطلب" initialValue="breakdown"><Select options={[{ value: 'breakdown', label: 'عطل' }, { value: 'inspection', label: 'فحص' }, { value: 'routine', label: 'صيانة دورية' }, { value: 'accident', label: 'حادث' }, { value: 'other', label: 'أخرى' }]} /></Form.Item>
          <Form.Item name="issue_summary" label="ملخص المشكلة" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="issue_description" label="تفاصيل العطل"><Input.TextArea /></Form.Item>
          <Form.Item name="priority" label="الأولوية" initialValue="normal"><Select options={[{ value: 'low', label: 'منخفضة' }, { value: 'normal', label: 'عادية' }, { value: 'high', label: 'مرتفعة' }, { value: 'critical', label: 'حرجة' }]} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={repairVisible} title="إرسال قطع للصيانة الخارجية" onCancel={() => setRepairVisible(false)} onOk={() => repairForm.submit()} destroyOnHidden>
        <Form form={repairForm} layout="vertical" onFinish={createRepair}>
          <Form.Item name="units" label="الوحدات في مخزن الصيانة" rules={[{ required: true }]}><Select mode="multiple">{maintenanceUnits.map((unit) => <Select.Option key={unit.id} value={unit.id}>{unit.serial_number} - {unit.spare_part_name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="location" label="مكان الإصلاح" rules={[{ required: true }]}><Select options={[{ value: 'garage', label: 'جراج الشركة' }, { value: 'service_center', label: 'مركز خدمة' }, { value: 'external_workshop', label: 'ورشة خارجية' }]} /></Form.Item>
          <Form.Item name="service_center" label="مركز الخدمة"><Select allowClear>{centers.map((item) => <Select.Option key={item.id} value={item.id}>{item.name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="external_workshop" label="اسم الورشة الخارجية"><Input /></Form.Item>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea /></Form.Item>
        </Form>
      </Modal>

      <Modal open={serviceCenterVisible} title="إضافة مركز خدمة" onCancel={() => setServiceCenterVisible(false)} onOk={() => serviceCenterForm.submit()} destroyOnHidden>
        <Form form={serviceCenterForm} layout="vertical" onFinish={saveServiceCenter}>
          <Form.Item name="name" label="اسم المركز" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="contact_person" label="جهة الاتصال" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="phone" label="الهاتف" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="specialization" label="التخصص" initialValue="general"><Select options={[
            { value: 'engine', label: 'محركات' },
            { value: 'electrical', label: 'كهرباء' },
            { value: 'brakes', label: 'فرامل' },
            { value: 'transmission', label: 'ناقل حركة' },
            { value: 'painting', label: 'هيكل ودهان' },
            { value: 'general', label: 'صيانة عامة' },
          ]} /></Form.Item>
          <Form.Item name="location" label="الموقع"><Input /></Form.Item>
          <Form.Item name="hourly_rate" label="سعر الساعة" initialValue={0}><InputNumber min={0} step={0.01} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={externalWorkshopVisible} title="إضافة ورشة خارجية" onCancel={() => setExternalWorkshopVisible(false)} onOk={() => externalWorkshopForm.submit()} destroyOnHidden>
        <Form form={externalWorkshopForm} layout="vertical" onFinish={saveExternalWorkshop}>
          <Form.Item name="name" label="اسم الورشة" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="contact_person" label="مسؤول التواصل" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="phone" label="الهاتف" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="specialization" label="التخصص" initialValue="general"><Select options={[
            { value: 'engine', label: 'محركات' },
            { value: 'electrical', label: 'كهرباء' },
            { value: 'brakes', label: 'فرامل' },
            { value: 'painting', label: 'هيكل ودهان' },
            { value: 'general', label: 'صيانة عامة' },
          ]} /></Form.Item>
          <Form.Item name="location" label="الموقع"><Input /></Form.Item>
          <Form.Item name="hourly_rate" label="سعر الساعة" initialValue={0}><InputNumber min={0} step={0.01} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>

      <Modal
        open={completeRepairVisible}
        title={`إتمام أمر إصلاح القطع ${selectedRepairOrder?.id ? `#${selectedRepairOrder.id}` : ''}`}
        onCancel={() => setCompleteRepairVisible(false)}
        onOk={() => completeRepairForm.submit()}
        destroyOnHidden
        width={620}
      >
        <Alert
          type="info"
          showIcon
          message="حدّد النتيجة النهائية للقطع قبل إغلاق أمر الورشة."
          style={{ marginBottom: 16 }}
        />
        <Form form={completeRepairForm} layout="vertical" onFinish={completeRepair}>
          <Form.Item name="repair_cost" label="تكلفة الإصلاح (ج.م)" rules={[{ required: true }]}><InputNumber min={0} step={0.01} precision={2} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="destination" label="مصير القطعة بعد الإصلاح" rules={[{ required: true }]}>
            <Select options={[
              { value: 'recycled_stock', label: 'إيداع كمقطعة مجددة صالحة للصرف' },
              { value: 'install', label: 'تركيب مباشر على السيارة' },
              { value: 'scrap', label: 'تصنيفها هالكًا' },
            ]} />
          </Form.Item>
          <Form.Item name="maintenance" label="سجل الصيانة للتركيب المباشر">
            <Select allowClear options={records
              .filter((record) => record.status === 'in_progress')
              .map((record) => ({
                value: record.id,
                label: `${record.vehicle_plate || record.vehicle?.plate_number || 'سيارة'} — ${record.type_display || record.type}`,
              }))} />
          </Form.Item>
          <Form.Item name="notes" label="نتيجة الورشة وملاحظات الاستلام"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default MaintenanceDashboard;
