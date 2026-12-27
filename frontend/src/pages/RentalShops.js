import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import Modal from '../components/AppModal';
import {
  Card, Row, Col, Table, Button, Form, Input, InputNumber, Select, DatePicker, Statistic,
  Spin, message, Tabs, Space, Badge, Tag, Divider, Empty, Popconfirm, Descriptions,
  Timeline, Calendar, Progress
} from 'antd';
import {
  PlusOutlined, DeleteOutlined, EditOutlined, ShopOutlined, DollarOutlined,
  CalendarOutlined, ReloadOutlined, FileTextOutlined, HomeOutlined, PhoneOutlined
} from '@ant-design/icons';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import api, { downloadExport } from '../services/api';
import dayjs from 'dayjs';

const RentalShops = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [loading, setLoading] = useState(false);
  const [shops, setShops] = useState([]);
  const [contracts, setContracts] = useState([]);
  const [payments, setPayments] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [contractModalVisible, setContractModalVisible] = useState(false);
  const [paymentModalVisible, setPaymentModalVisible] = useState(false);
  const [form] = Form.useForm();
  const [contractForm] = Form.useForm();
  const [paymentForm] = Form.useForm();
  const requestedTab = ['shops', 'contracts', 'payments'].includes(searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'shops';

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [shopRes, contractRes, paymentRes, dashRes, statsRes] = await Promise.all([
        api.get('/rental/shops/'),
        api.get('/rental/contracts/'),
        api.get('/rental/payments/'),
        api.get('/rental/dashboard/'),
        api.get('/rental/payments/statistics/')
      ]);

      setShops(shopRes.data.results || shopRes.data);
      setContracts(contractRes.data.results || contractRes.data);
      setPayments(paymentRes.data.results || paymentRes.data);
      setDashboard(dashRes.data);
      setStatistics(statsRes.data);
    } catch (error) {
      message.error('خطأ في تحميل البيانات');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAdd = useCallback(() => {
    setEditingId(null);
    form.resetFields();
    setModalVisible(true);
  }, [form]);

  const handleEdit = useCallback((record) => {
    setEditingId(record.id);
    form.setFieldsValue(record);
    setModalVisible(true);
  }, [form]);

  const handleSubmit = async (values) => {
    try {
      if (editingId) {
        await api.put(`/rental/shops/${editingId}/`, values);
        message.success('تم التحديث بنجاح');
      } else {
        await api.post('/rental/shops/', values);
        message.success('تم الإضافة بنجاح');
      }
      setModalVisible(false);
      form.resetFields();
      await loadData();
    } catch (error) {
      message.error('خطأ في الحفظ');
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/rental/shops/${id}/`);
      message.success('تم الحذف بنجاح');
      await loadData();
    } catch (error) {
      message.error('خطأ في الحذف');
    }
  };

  const handleCreateContract = async (values) => {
    try {
      await api.post('/rental/contracts/', {
        ...values,
        start_date: values.start_date.format('YYYY-MM-DD'),
        end_date: values.end_date.format('YYYY-MM-DD'),
      });
      message.success('تم إنشاء عقد الإيجار');
      setContractModalVisible(false);
      contractForm.resetFields();
      await loadData();
    } catch (error) {
      message.error('تعذر إنشاء عقد الإيجار');
    }
  };

  const handleCreatePayment = async (values) => {
    try {
      await api.post('/rental/payments/', {
        ...values,
        payment_date: values.payment_date.format('YYYY-MM-DD'),
        period_start: values.period_start.format('YYYY-MM-DD'),
        period_end: values.period_end.format('YYYY-MM-DD'),
      });
      message.success('تم تسجيل دفعة الإيجار');
      setPaymentModalVisible(false);
      paymentForm.resetFields();
      await loadData();
    } catch (error) {
      message.error('تعذر تسجيل دفعة الإيجار');
    }
  };

  const shopColumns = [
    {
      title: 'اسم المحل',
      dataIndex: 'name',
      key: 'name',
      width: 150,
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'الموقع',
      dataIndex: 'location',
      key: 'location',
      width: 150,
    },
    {
      title: 'المساحة',
      dataIndex: 'area_sqm',
      key: 'area',
      render: (area) => area ? `${area} م²` : '-',
    },
    {
      title: 'المستأجر الحالي',
      key: 'tenant',
      render: (_, record) => record.active_contract?.tenant_name || 'لا يوجد',
    },
    {
      title: 'الإيجار الشهري',
      key: 'rent',
      render: (_, record) => record.active_contract ? `${record.active_contract.rent_amount} ج.م` : '-',
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      render: (status) => {
        const color = status === 'active' ? 'green' : status === 'maintenance' ? 'orange' : 'red';
        const text = status === 'active' ? 'نشط' : status === 'maintenance' ? 'صيانة' : 'معطل';
        return <Badge status={color === 'green' ? 'success' : color === 'orange' ? 'warning' : 'error'} text={text} />;
      },
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      width: 100,
      render: (_, record) => (
        <Space size="small">
          <Button
            icon={<EditOutlined />}
            size="small"
            onClick={() => handleEdit(record)}
          />
          <Popconfirm
            title="حذف"
            description="هل أنت متأكد؟"
            onConfirm={() => handleDelete(record.id)}
            okText="نعم"
            cancelText="لا"
          >
            <Button icon={<DeleteOutlined />} size="small" danger />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const contractColumns = [
    {
      title: 'المحل',
      dataIndex: ['rental_shop_info', 'name'],
      key: 'shop_name',
      width: 120,
    },
    {
      title: 'اسم المستأجر',
      dataIndex: 'tenant_name',
      key: 'tenant_name',
      width: 120,
    },
    {
      title: 'الهاتف',
      dataIndex: 'tenant_phone',
      key: 'phone',
      width: 120,
    },
    {
      title: 'فترة العقد',
      key: 'period',
      render: (_, record) => `${dayjs(record.start_date).format('YYYY-MM-DD')} إلى ${dayjs(record.end_date).format('YYYY-MM-DD')}`,
    },
    {
      title: 'الإيجار',
      dataIndex: 'rent_amount',
      key: 'rent',
      render: (rent) => <strong>{rent} ج.م</strong>,
    },
    {
      title: 'الأيام المتبقية',
      dataIndex: 'days_remaining',
      key: 'days',
      render: (days) => {
        if (days === 0) return <Tag color="red">انتهي</Tag>;
        if (days <= 30) return <Tag color="orange">{days} يوم</Tag>;
        return <Tag color="green">{days} يوم</Tag>;
      },
      sorter: (a, b) => a.days_remaining - b.days_remaining,
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      render: (status) => {
        const color = status === 'active' ? 'green' : status === 'expired' ? 'red' : 'blue';
        const text = status === 'active' ? 'نشط' : status === 'expired' ? 'منتهي' : 'معلق';
        return <Badge status={color === 'green' ? 'success' : color === 'red' ? 'error' : 'processing'} text={text} />;
      },
    },
    {
      title: 'تصدير العقد',
      key: 'export',
      width: 210,
      render: (_, record) => (
        <Space size="small">
          <Button size="small" onClick={() => downloadExport(`/rental/contracts/${record.id}/export/`, 'pdf', `عقد_${record.id}`).catch(() => message.error('تعذر تصدير العقد'))}>PDF</Button>
          <Button size="small" onClick={() => downloadExport(`/rental/contracts/${record.id}/export/`, 'xlsx', `عقد_${record.id}`).catch(() => message.error('تعذر تصدير العقد'))}>Excel</Button>
          <Button size="small" onClick={() => downloadExport(`/rental/contracts/${record.id}/export/`, 'csv', `عقد_${record.id}`).catch(() => message.error('تعذر تصدير العقد'))}>CSV</Button>
        </Space>
      ),
    },
  ];

  const paymentColumns = [
    {
      title: 'المحل',
      key: 'shop',
      render: (_, record) => record.rental_contract?.rental_shop_info?.name,
      width: 120,
    },
    {
      title: 'المستأجر',
      key: 'tenant',
      render: (_, record) => record.rental_contract?.tenant_name,
      width: 120,
    },
    {
      title: 'تاريخ الدفع',
      dataIndex: 'payment_date',
      key: 'date',
      render: (date) => dayjs(date).format('YYYY-MM-DD'),
      sorter: (a, b) => new Date(a.payment_date) - new Date(b.payment_date),
    },
    {
      title: 'المبلغ',
      dataIndex: 'amount',
      key: 'amount',
      render: (amount) => <strong>{amount} ج.م</strong>,
    },
    {
      title: 'طريقة الدفع',
      dataIndex: 'payment_method_display',
      key: 'method',
    },
    {
      title: 'الحالة',
      dataIndex: 'status_display',
      key: 'status',
      render: (text, record) => {
        let color = record.status === 'completed' ? 'green' : record.status === 'pending' ? 'orange' : 'red';
        return <Badge status={color === 'green' ? 'success' : color === 'orange' ? 'warning' : 'error'} text={text} />;
      },
    },
  ];

  if (loading && !dashboard) return <Spin size="large" />;

  return (
    <div className="rental-page" dir="rtl">
      <Row gutter={[16, 16]} style={{ marginBottom: '20px' }}>
        <Col span={24}>
          <div className="rental-page-header">
            <h1>🏪 المحلات المؤجرة</h1>
            <Space>
              <Button icon={<ReloadOutlined />} onClick={loadData} />
              <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>
                محل جديد
              </Button>
              <Button onClick={() => {
                contractForm.resetFields();
                setContractModalVisible(true);
              }}>
                عقد إيجار
              </Button>
              <Button onClick={() => {
                paymentForm.resetFields();
                setPaymentModalVisible(true);
              }}>
                تسجيل تحصيل
              </Button>
            </Space>
          </div>
        </Col>
      </Row>

      {/* الإحصائيات */}
      <Row gutter={[16, 16]} style={{ marginBottom: '20px' }}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="المحلات النشطة"
              value={dashboard?.active_shops || 0}
              prefix={<ShopOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="العقود النشطة"
              value={dashboard?.active_contracts || 0}
              prefix={<FileTextOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="الإيرادات الشهرية"
              value={dashboard?.monthly_revenue || 0}
              suffix="ج.م"
              prefix={<DollarOutlined />}
              valueStyle={{ color: '#faad14' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="عقود تنتهي قريباً"
              value={dashboard?.expiring_contracts_soon || 0}
              prefix={<CalendarOutlined />}
              valueStyle={{ color: '#ff4d4f' }}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 20 }}>
        <Col xs={24} sm={12}>
          <Card><Statistic title="الدفعات المعلقة" value={dashboard?.overdue_count || 0} valueStyle={{ color: '#cf1322' }} /></Card>
        </Col>
        <Col xs={24} sm={12}>
          <Card><Statistic title="إجمالي دفعات السجل" value={statistics?.total_amount || 0} precision={2} suffix="ج.م" /></Card>
        </Col>
      </Row>

      {/* أعلى المحلات إيراداً */}
      {dashboard?.top_shops && dashboard.top_shops.length > 0 && (
        <Row gutter={[16, 16]} style={{ marginBottom: '20px' }}>
          <Col xs={24}>
            <Card title="أعلى المحلات إيراداً">
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={dashboard.top_shops.map(shop => ({
                  name: shop.rental_contract__rental_shop__name || shop.rental_shop__name,
                  الإيراد: parseFloat(shop.total_rent)
                }))}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" angle={-45} textAnchor="end" height={100} />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="الإيراد" fill="#8884d8" />
                </BarChart>
              </ResponsiveContainer>
            </Card>
          </Col>
        </Row>
      )}

      {/* طرق الدفع */}
      {statistics?.by_method && statistics.by_method.length > 0 && (
        <Row gutter={[16, 16]} style={{ marginBottom: '20px' }}>
          <Col xs={24}>
            <Card title="توزيع طرق الدفع">
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={statistics.by_method.map(method => ({
                  name: method.payment_method_display,
                  العدد: method.count,
                  المبلغ: parseFloat(method.total)
                }))}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="العدد" fill="#8884d8" />
                  <Bar dataKey="المبلغ" fill="#82ca9d" />
                </BarChart>
              </ResponsiveContainer>
            </Card>
          </Col>
        </Row>
      )}

      {/* Tabs */}
      <Tabs
        activeKey={requestedTab}
        onChange={(tab) => setSearchParams({ tab })}
        items={[
          {
            key: 'shops',
            label: `المحلات (${shops.length})`,
            children: (
              <Table
                columns={shopColumns}
                dataSource={shops}
                loading={loading}
                rowKey="id"
                pagination={{ pageSize: 10 }}
                sticky={{ offsetHeader: 0 }}
                scroll={{ x: 1000, y: 520 }}
              />
            ),
          },
          {
            key: 'contracts',
            label: `العقود (${contracts.length})`,
            children: (
              <Table
                columns={contractColumns}
                dataSource={contracts}
                loading={loading}
                rowKey="id"
                pagination={{ pageSize: 10 }}
                sticky={{ offsetHeader: 0 }}
                scroll={{ x: 1200, y: 520 }}
              />
            ),
          },
          {
            key: 'payments',
            label: `الدفعات (${payments.length})`,
            children: (
              <Table
                columns={paymentColumns}
                dataSource={payments}
                loading={loading}
                rowKey="id"
                pagination={{ pageSize: 10 }}
                sticky={{ offsetHeader: 0 }}
                scroll={{ x: 1200, y: 520 }}
              />
            ),
          },
        ]}
      />

      {/* Modal */}
      <Modal
        title={editingId ? 'تعديل محل' : 'محل جديد'}
        open={modalVisible}
        onOk={() => form.submit()}
        onCancel={() => setModalVisible(false)}
        width={600}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="name" label="اسم المحل" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="location" label="الموقع" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="shop_number" label="رقم المحل">
            <Input />
          </Form.Item>
          <Form.Item name="area_sqm" label="المساحة (متر)">
            <InputNumber min={0} step={0.1} />
          </Form.Item>
          <Form.Item name="description" label="الوصف">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="status" label="الحالة" rules={[{ required: true }]}>
            <Select
              options={[
                { label: 'نشط', value: 'active' },
                { label: 'غير نشط', value: 'inactive' },
                { label: 'قيد الصيانة', value: 'maintenance' },
              ]}
            />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="عقد إيجار جديد"
        open={contractModalVisible}
        onOk={() => contractForm.submit()}
        onCancel={() => setContractModalVisible(false)}
        width={700}
      >
        <Form
          form={contractForm}
          layout="vertical"
          onFinish={handleCreateContract}
          initialValues={{ rent_type: 'monthly', deposit_amount: 0 }}
        >
          <Form.Item name="rental_shop" label="المحل" rules={[{ required: true }]}>
            <Select options={shops.map((shop) => ({ value: shop.id, label: `${shop.name} - ${shop.location}` }))} />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="tenant_name" label="اسم المستأجر" rules={[{ required: true }]}>
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="tenant_phone" label="هاتف المستأجر" rules={[{ required: true }]}>
                <Input />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="tenant_id_number" label="رقم الهوية">
            <Input />
          </Form.Item>
          <Form.Item name="tenant_address" label="العنوان">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="start_date" label="بداية العقد" rules={[{ required: true }]}>
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_date" label="نهاية العقد" rules={[{ required: true }]}>
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="rent_amount" label="قيمة الإيجار" rules={[{ required: true }]}>
                <InputNumber min={0} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="rent_type" label="دورية الإيجار" rules={[{ required: true }]}>
                <Select options={[
                  { value: 'monthly', label: 'شهري' },
                  { value: 'yearly', label: 'سنوي' },
                  { value: 'custom', label: 'مخصص' },
                ]} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="deposit_amount" label="مبلغ التأمين">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="contract_notes" label="ملاحظات العقد">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="تسجيل دفعة إيجار"
        open={paymentModalVisible}
        onOk={() => paymentForm.submit()}
        onCancel={() => setPaymentModalVisible(false)}
        width={650}
      >
        <Form
          form={paymentForm}
          layout="vertical"
          onFinish={handleCreatePayment}
          initialValues={{ status: 'completed', payment_method: 'cash' }}
        >
          <Form.Item name="rental_contract" label="العقد" rules={[{ required: true }]}>
            <Select options={contracts.map((contract) => ({
              value: contract.id,
              label: `${contract.tenant_name} - ${contract.rental_shop_info?.name}`,
            }))} />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="payment_date" label="تاريخ الدفع" rules={[{ required: true }]}>
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="amount" label="المبلغ" rules={[{ required: true }]}>
                <InputNumber min={0} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="period_start" label="بداية الفترة المدفوعة" rules={[{ required: true }]}>
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="period_end" label="نهاية الفترة المدفوعة" rules={[{ required: true }]}>
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="payment_method" label="طريقة الدفع" rules={[{ required: true }]}>
                <Select options={[
                  { value: 'cash', label: 'نقداً' },
                  { value: 'check', label: 'شيك' },
                  { value: 'transfer', label: 'تحويل بنكي' },
                  { value: 'card', label: 'بطاقة' },
                ]} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="status" label="الحالة" rules={[{ required: true }]}>
                <Select options={[
                  { value: 'completed', label: 'مكتملة' },
                  { value: 'pending', label: 'معلقة' },
                ]} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="reference_number" label="رقم الإيصال">
            <Input />
          </Form.Item>
          <Form.Item name="notes" label="ملاحظات">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default RentalShops;
