import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Modal from '../components/AppModal';
import {
  Alert,
  Button,
  Card,
  Col,
  DatePicker,
  Empty,
  Form,
  Input,
  InputNumber,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tag,
  message,
} from 'antd';
import { PlusOutlined, DollarOutlined } from '@ant-design/icons';
import moment from 'moment';
import { journeyAPI } from '../services/api';

const loadAllPages = async (request) => {
  const items = [];
  let page = 1;
  while (true) {
    const response = await request(page);
    const data = response.data;
    items.push(...(Array.isArray(data) ? data : data.results || []));
    if (Array.isArray(data) || !data.next) return items;
    page += 1;
  }
};

const currency = (value) => `${Number(value || 0).toLocaleString('ar-EG', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})} ج.م`;

const FuelAccounting = () => {
  const [stations, setStations] = useState([]);
  const [selectedStationId, setSelectedStationId] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [payments, setPayments] = useState([]);
  const [unassignedTransactions, setUnassignedTransactions] = useState([]);
  const [stationLedger, setStationLedger] = useState(null);
  const [selectedPeriod, setSelectedPeriod] = useState(moment());
  const [assignmentStationIds, setAssignmentStationIds] = useState({});
  const [editingStationId, setEditingStationId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [stationModalOpen, setStationModalOpen] = useState(false);
  const [paymentModalOpen, setPaymentModalOpen] = useState(false);
  const [stationForm] = Form.useForm();
  const [paymentForm] = Form.useForm();

  const selectedStation = useMemo(
    () => stations.find((station) => String(station.id) === String(selectedStationId)),
    [stations, selectedStationId],
  );

  const fetchStationLedger = useCallback(async (stationId, period = selectedPeriod.format('YYYY-MM')) => {
    if (!stationId) {
      setTransactions([]);
      setPayments([]);
      setStationLedger(null);
      return;
    }
    const response = await journeyAPI.getFuelStationLedger({ station: stationId, period });
    setStationLedger(response.data);
    setTransactions(response.data.transactions || []);
    setPayments(response.data.payments || []);
  }, [selectedPeriod]);

  const fetchAccounting = useCallback(async (preferredStationId) => {
    setLoading(true);
    try {
      const [loadedStations, unassigned] = await Promise.all([
        loadAllPages((page) => journeyAPI.getFuelStations({ page })),
        loadAllPages((page) => journeyAPI.getFuelAccountingTransactions({ page, unassigned: 'true' })),
      ]);
      setStations(loadedStations);
      setUnassignedTransactions(unassigned);
      const nextStationId = preferredStationId || selectedStationId || loadedStations[0]?.id;
      setSelectedStationId(nextStationId || null);
      await fetchStationLedger(nextStationId);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل حسابات محطات الوقود');
    } finally {
      setLoading(false);
    }
  }, [fetchStationLedger, selectedStationId]);

  useEffect(() => {
    fetchAccounting();
  }, [fetchAccounting]);

  const handleCreateStation = async (values) => {
    try {
      setSaving(true);
      const payload = {
        ...values,
        name: values.name.trim(),
      };
      if (editingStationId) {
        await journeyAPI.updateFuelStation(editingStationId, payload);
        message.success('تم تحديث بيانات المحطة');
      } else {
        const response = await journeyAPI.createFuelStation(payload);
        message.success('تمت إضافة محطة الوقود');
        setEditingStationId(null);
        setStationModalOpen(false);
        stationForm.resetFields();
        await fetchAccounting(response.data.id);
        return;
      }
      setStationModalOpen(false);
      setEditingStationId(null);
      stationForm.resetFields();
      await fetchAccounting(selectedStationId);
    } catch (error) {
      const errors = error.response?.data || {};
      message.error(errors.name?.[0] || errors.detail || 'تعذرت إضافة محطة الوقود');
    } finally {
      setSaving(false);
    }
  };

  const handleAssignStation = async (transactionId) => {
    const stationId = assignmentStationIds[transactionId];
    if (!stationId) {
      message.warning('اختر المحطة أولاً');
      return;
    }
    try {
      setSaving(true);
      await journeyAPI.assignFuelTransactionStation(transactionId, stationId);
      message.success('تم ربط المعاملة بالمحطة وتحديث رصيدها');
      await fetchAccounting(selectedStationId);
    } catch (error) {
      message.error(error.response?.data?.detail || error.response?.data?.station || 'تعذر ربط المعاملة بالمحطة');
    } finally {
      setSaving(false);
    }
  };

  const openNewStationModal = () => {
    setEditingStationId(null);
    stationForm.setFieldsValue({ station_type: 'contracted', is_active: true });
    setStationModalOpen(true);
  };

  const openEditStationModal = () => {
    if (!selectedStation) return;
    setEditingStationId(selectedStation.id);
    stationForm.setFieldsValue({
      name: selectedStation.name,
      station_type: selectedStation.station_type,
      is_active: selectedStation.is_active,
    });
    setStationModalOpen(true);
  };

  const handleRecordPayment = async (values) => {
    try {
      setSaving(true);
      await journeyAPI.createFuelStationPayment({
        ...values,
        station: selectedStation.id,
        amount: Number(values.amount),
        payment_date: values.payment_date.format('YYYY-MM-DD'),
      });
      message.success('تم تسجيل دفعة محطة الوقود');
      setPaymentModalOpen(false);
      paymentForm.resetFields();
      await fetchAccounting(selectedStation.id);
    } catch (error) {
      const errors = error.response?.data || {};
      message.error(errors.amount?.[0] || errors.detail || 'تعذر تسجيل الدفعة');
    } finally {
      setSaving(false);
    }
  };

  const transactionColumns = [
    { title: 'التاريخ', dataIndex: 'payment_date', render: (value) => value || '—' },
    { title: 'رقم الرحلة', dataIndex: 'journey_number' },
    { title: 'رقم الفاتورة', dataIndex: 'invoice_number', render: (value) => value || '—' },
    { title: 'اللترات', dataIndex: 'liters', render: (value) => `${Number(value).toLocaleString()} لتر` },
    { title: 'سعر اللتر', dataIndex: 'price_per_liter', render: currency },
    { title: 'الإجمالي', dataIndex: 'total', render: currency },
    { title: 'المدفوع عند الشراء', dataIndex: 'amount_paid_at_purchase', render: currency },
    { title: 'المتبقي', dataIndex: 'amount_due', render: currency },
    { title: 'مصدر الدفع', dataIndex: 'funding_source_display' },
    { title: 'ملاحظات', dataIndex: 'notes', render: (value) => value || '—' },
    {
      title: 'طريقة الدفع',
      dataIndex: 'payment_method_display',
      render: (value, record) => <Tag color={record.payment_method === 'credit' ? 'orange' : 'green'}>{value}</Tag>,
    },
  ];

  const paymentColumns = [
    { title: 'تاريخ الدفع', dataIndex: 'payment_date' },
    { title: 'المبلغ', dataIndex: 'amount', render: currency },
    { title: 'المخصص للفواتير', dataIndex: 'allocated_amount', render: currency },
    { title: 'رصيد دائن غير مخصص', dataIndex: 'unallocated_amount', render: currency },
    { title: 'طريقة الدفع', dataIndex: 'payment_method_display' },
    { title: 'رقم المرجع', dataIndex: 'reference_number', render: (value) => value || '—' },
    { title: 'ملاحظات', dataIndex: 'notes', render: (value) => value || '—' },
    { title: 'سجلها', dataIndex: 'created_by_name' },
  ];

  const unassignedTransactionColumns = [
    { title: 'اسم المحطة المسجل', dataIndex: 'station_name', render: (value) => value || 'غير محدد' },
    { title: 'التاريخ', dataIndex: 'payment_date', render: (value) => value || '—' },
    { title: 'رقم الرحلة', dataIndex: 'journey_number', render: (value) => value || '—' },
    { title: 'المركبة', dataIndex: 'vehicle_plate', render: (value) => value || '—' },
    { title: 'رقم الفاتورة', dataIndex: 'invoice_number', render: (value) => value || '—' },
    { title: 'اللترات', dataIndex: 'liters', render: (value) => `${Number(value || 0).toLocaleString()} لتر` },
    { title: 'الإجمالي', dataIndex: 'total', render: currency },
    { title: 'طريقة الدفع', dataIndex: 'payment_method_display' },
    {
      title: 'تعيين المحطة',
      key: 'assign_station',
      render: (_, record) => (
        <Space>
          <Select
            placeholder="اختر محطة"
            value={assignmentStationIds[record.id]}
            onChange={(value) => setAssignmentStationIds((current) => ({ ...current, [record.id]: value }))}
            options={stations.filter((station) => station.is_active).map((station) => ({
              value: station.id,
              label: station.name,
            }))}
            style={{ minWidth: 180 }}
          />
          <Button
            type="primary"
            loading={saving}
            disabled={!assignmentStationIds[record.id]}
            onClick={() => handleAssignStation(record.id)}
          >
            ربط
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div style={{ padding: 24 }}>
      <Card
        title="محاسبة محطات الوقود"
        extra={
          <Space wrap>
            <Button icon={<PlusOutlined />} onClick={openNewStationModal}>
              إضافة محطة
            </Button>
            <Button disabled={!selectedStation} onClick={openEditStationModal}>
              تعديل بيانات المحطة
            </Button>
            <Button
              type="primary"
              icon={<DollarOutlined />}
              disabled={!selectedStation || Number(selectedStation.outstanding_balance) <= 0}
              onClick={() => {
                paymentForm.setFieldsValue({ payment_date: moment(), payment_method: 'cash' });
                setPaymentModalOpen(true);
              }}
            >
              تسجيل دفعة للمحطة
            </Button>
          </Space>
        }
        loading={loading}
      >
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          <Col xs={24} md={12}>
            <Select
              showSearch
              optionFilterProp="label"
              placeholder="اختر محطة الوقود"
              value={selectedStationId}
              onChange={(stationId) => {
                setSelectedStationId(stationId);
                fetchStationLedger(stationId).catch((error) => {
                  message.error(error.response?.data?.detail || 'تعذر تحميل حركة المحطة');
                });
              }}
              options={stations.map((station) => ({
                value: station.id,
                label: `${station.name} (${station.station_type_display || 'محطة'})${station.is_active ? '' : ' - غير نشطة'}`,
              }))}
              style={{ width: '100%' }}
            />
          </Col>
          <Col xs={24} md={12}>
            <DatePicker
              picker="month"
              value={selectedPeriod}
              onChange={(value) => {
                if (!value) return;
                setSelectedPeriod(value);
                fetchStationLedger(selectedStationId, value.format('YYYY-MM')).catch((error) => {
                  message.error(error.response?.data?.detail || 'تعذر تحميل حركة المحطة للفترة المحددة');
                });
              }}
              format="YYYY-MM"
              style={{ width: '100%' }}
            />
          </Col>
        </Row>

        {selectedStation ? (
          <>
            <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
              <Col xs={24} sm={12} lg={6}><Card><Statistic title="رصيد أول الشهر" value={Number(stationLedger?.opening_balance || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={6}><Card><Statistic title="مشتريات الشهر" value={Number(stationLedger?.period_purchases || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={6}><Card><Statistic title="دفعات الشهر" value={Number(stationLedger?.period_station_payments || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={6}><Card><Statistic title="رصيد آخر الشهر" value={Number(stationLedger?.closing_balance || 0)} precision={2} suffix="ج.م" valueStyle={{ color: Number(stationLedger?.closing_balance || 0) > 0 ? '#cf1322' : '#3f8600' }} /></Card></Col>
            </Row>
            <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
              <Col xs={24} sm={12} lg={4}><Card><Statistic title="إجمالي المشتريات" value={Number(selectedStation.total_purchases || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={4}><Card><Statistic title="إجمالي اللترات" value={Number(selectedStation.total_liters || 0)} precision={2} suffix="لتر" /></Card></Col>
              <Col xs={24} sm={12} lg={4}><Card><Statistic title="مدفوع مباشرة" value={Number(selectedStation.direct_payments || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={4}><Card><Statistic title="دفعات مسجلة" value={Number(selectedStation.account_payments || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={4}><Card><Statistic title="إجمالي المدفوع" value={Number(selectedStation.total_paid || 0)} precision={2} suffix="ج.م" /></Card></Col>
              <Col xs={24} sm={12} lg={4}><Card><Statistic title="الرصيد الآجل" value={Number(selectedStation.account_balance || 0)} precision={2} suffix="ج.م" valueStyle={{ color: Number(selectedStation.account_balance) > 0 ? '#cf1322' : '#3f8600' }} /></Card></Col>
            </Row>
            <Card title={`مشتريات ${selectedStation.name} - ${stationLedger?.period || selectedPeriod.format('YYYY-MM')}`} style={{ marginBottom: 20 }}>
              <Table
                rowKey="id"
                columns={transactionColumns}
                dataSource={transactions}
                loading={loading}
                pagination={{ pageSize: 10 }}
                locale={{ emptyText: 'لا توجد مشتريات مسجلة لهذه المحطة' }}
                scroll={{ x: 900 }}
              />
            </Card>
            <Card title="الدفعات المسجلة">
              <Table
                rowKey="id"
                columns={paymentColumns}
                dataSource={payments}
                loading={loading}
                pagination={{ pageSize: 10 }}
                locale={{ emptyText: 'لا توجد دفعات مسجلة لهذه المحطة' }}
                scroll={{ x: 800 }}
              />
            </Card>
          </>
        ) : (
          <Empty description="أضف محطة وقود أو سجّل معاملة وقود في رحلة لتظهر حساباتها هنا" />
        )}
      </Card>

      {unassignedTransactions.length > 0 && (
        <Card style={{ marginTop: 20 }}>
          <Alert
            style={{ marginBottom: 16 }}
            type="warning"
            showIcon
            message="توجد معاملات وقود غير مرتبطة بمحطة"
            description={`عدد المعاملات: ${unassignedTransactions.length}. هذه المعاملات غير محسوبة ضمن أرصدة المحطات حتى يتم تعيين محطة لها.`}
          />
          <Table
            rowKey="id"
            columns={unassignedTransactionColumns}
            dataSource={unassignedTransactions}
            loading={loading}
            pagination={{ pageSize: 10 }}
            locale={{ emptyText: 'لا توجد معاملات غير مرتبطة بمحطة' }}
            scroll={{ x: 1000 }}
          />
        </Card>
      )}

      <Modal
        title={editingStationId ? 'تعديل محطة الوقود' : 'إضافة محطة وقود'}
        open={stationModalOpen}
        onCancel={() => setStationModalOpen(false)}
        onOk={() => stationForm.submit()}
        confirmLoading={saving}
      >
        <Form form={stationForm} layout="vertical" onFinish={handleCreateStation}>
          <Form.Item
            label="اسم المحطة"
            name="name"
            rules={[{ required: true, whitespace: true, message: 'أدخل اسم المحطة' }]}
          >
            <Input maxLength={150} />
          </Form.Item>
          <Form.Item label="تصنيف المحطة" name="station_type" rules={[{ required: true }]}>
            <Select
              options={[
                { value: 'contracted', label: 'متعاقدة' },
                { value: 'roadside', label: 'طارئة على الطريق' },
              ]}
            />
          </Form.Item>
          {editingStationId && (
            <Form.Item label="الحالة" name="is_active" rules={[{ required: true }]}>
              <Select options={[{ value: true, label: 'نشطة' }, { value: false, label: 'غير نشطة' }]} />
            </Form.Item>
          )}
        </Form>
      </Modal>

      <Modal
        title={`تسجيل دفعة إلى ${selectedStation?.name || 'المحطة'}`}
        open={paymentModalOpen}
        onCancel={() => setPaymentModalOpen(false)}
        onOk={() => paymentForm.submit()}
        confirmLoading={saving}
      >
        <Form form={paymentForm} layout="vertical" onFinish={handleRecordPayment}>
          <Form.Item
            label="المبلغ (ج.م)"
            name="amount"
            rules={[{ required: true, message: 'أدخل مبلغ الدفعة' }]}
          >
            <InputNumber
              min={0.01}
              step={0.01}
              precision={2}
              style={{ width: '100%' }}
            />
          </Form.Item>
          <Form.Item
            label="تاريخ الدفع"
            name="payment_date"
            rules={[{ required: true, message: 'اختر تاريخ الدفع' }]}
          >
            <DatePicker format="YYYY-MM-DD" style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="طريقة الدفع" name="payment_method" rules={[{ required: true }]}>
            <Select
              options={[
                { value: 'cash', label: 'نقدي' },
                { value: 'bank_transfer', label: 'تحويل بنكي' },
                { value: 'check', label: 'شيك' },
              ]}
            />
          </Form.Item>
          <Form.Item label="رقم المرجع" name="reference_number">
            <Input />
          </Form.Item>
          <Form.Item label="ملاحظات" name="notes">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default FuelAccounting;
