import React, { useState, useEffect, useCallback, useMemo } from 'react';
import Modal from '../components/AppModal';
import {
  Card, Row, Col, Table, Button, Form, Input, Select, DatePicker, Statistic,
  Spin, message, Tabs, Space, Badge, Tag, Divider, Empty, Popconfirm, Descriptions,
  InputNumber
} from 'antd';
import {
  PlusOutlined, DeleteOutlined, EditOutlined, DollarOutlined, CheckCircleOutlined,
  ExclamationCircleOutlined, FileTextOutlined, ReloadOutlined, PrinterOutlined
} from '@ant-design/icons';
import { BarChart, Bar, PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import api from '../services/api';
import dayjs from 'dayjs';

const TrafficViolations = () => {
  const [loading, setLoading] = useState(false);
  const [violations, setViolations] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [vehicles, setVehicles] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState(null);
  const [responsibilityFilter, setResponsibilityFilter] = useState(null);
  const [form] = Form.useForm();

  const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042'];

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [violationRes, documentRes, dashRes, statsRes, vehicleRes, driverRes] = await Promise.all([
        api.get('/traffic/violations/'),
        api.get('/traffic/documents/'),
        api.get('/traffic/dashboard/'),
        api.get('/traffic/violations/statistics/'),
        api.get('/vehicles/'),
        api.get('/auth/drivers/')
      ]);

      setViolations(violationRes.data.results || violationRes.data);
      setDocuments(documentRes.data.results || documentRes.data);
      setDashboard(dashRes.data);
      setStatistics(statsRes.data);
      setVehicles((vehicleRes.data.results || vehicleRes.data).map(v => ({ label: v.plate_number, value: v.id })));
      setDrivers((driverRes.data.results || driverRes.data).map(d => ({ label: d.user.first_name, value: d.id })));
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
    form.setFieldsValue({
      ...record,
      violation_date: dayjs(record.violation_date),
    });
    setModalVisible(true);
  }, [form]);

  const handleSubmit = async (values) => {
    try {
      const data = {
        ...values,
        violation_date: values.violation_date?.format('YYYY-MM-DD'),
      };

      if (editingId) {
        await api.put(`/traffic/violations/${editingId}/`, data);
        message.success('تم التحديث بنجاح');
      } else {
        await api.post('/traffic/violations/', data);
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
      await api.delete(`/traffic/violations/${id}/`);
      message.success('تم الحذف بنجاح');
      await loadData();
    } catch (error) {
      message.error('خطأ في الحذف');
    }
  };

  const handleMarkPaid = async (id) => {
    try {
      await api.post(`/traffic/violations/${id}/mark_paid/`, {
        payment_method: 'نقداً'
      });
      message.success('تم تحديد المخالفة كمدفوعة');
      await loadData();
    } catch (error) {
      message.error('خطأ في التحديث');
    }
  };

  const filteredViolations = useMemo(() => {
    const text = searchText.trim().toLowerCase();
    return violations.filter((item) => {
      const matchesText = !text || [
        item.violation_number,
        item.vehicle_info?.plate_number,
        item.driver_info?.name,
        item.location,
        item.violation_type_display,
      ].filter(Boolean).some((value) => String(value).toLowerCase().includes(text));
      const matchesStatus = !statusFilter || item.status === statusFilter;
      const matchesResponsibility = !responsibilityFilter || item.responsibility === responsibilityFilter;
      return matchesText && matchesStatus && matchesResponsibility;
    });
  }, [violations, searchText, statusFilter, responsibilityFilter]);

  const filteredDocuments = useMemo(() => {
    const text = searchText.trim().toLowerCase();
    return documents.filter((item) => {
      const matchesText = !text || [
        item.document_number,
        item.vehicle_info?.plate_number,
        item.driver_info?.name,
        item.issuing_authority,
        item.document_type_display,
      ].filter(Boolean).some((value) => String(value).toLowerCase().includes(text));
      return matchesText;
    });
  }, [documents, searchText]);

  const violationColumns = [
    {
      title: 'رقم المخالفة',
      dataIndex: 'violation_number',
      key: 'violation_number',
      width: 120,
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'المركبة',
      dataIndex: ['vehicle_info', 'plate_number'],
      key: 'plate_number',
      width: 100,
    },
    {
      title: 'السائق',
      dataIndex: ['driver_info', 'name'],
      key: 'driver',
      width: 120,
    },
    {
      title: 'النوع',
      dataIndex: 'violation_type_display',
      key: 'violation_type',
      render: (text) => <Tag color="red">{text}</Tag>,
    },
    {
      title: 'التاريخ',
      dataIndex: 'violation_date',
      key: 'violation_date',
      render: (date) => dayjs(date).format('YYYY-MM-DD'),
      sorter: (a, b) => new Date(a.violation_date) - new Date(b.violation_date),
    },
    {
      title: 'المبلغ',
      dataIndex: 'amount',
      key: 'amount',
      render: (amount) => <strong className="text-danger">{amount} ج.م</strong>,
      sorter: (a, b) => a.amount - b.amount,
    },
    {
      title: 'الحالة',
      dataIndex: 'status_display',
      key: 'status',
      render: (text, record) => {
        let color = record.status === 'paid' ? 'green' : record.status === 'appealed' ? 'blue' : 'red';
        return <Badge status={color === 'green' ? 'success' : color === 'blue' ? 'processing' : 'error'} text={text} />;
      },
    },
    {
      title: 'من يتحمل',
      dataIndex: 'responsibility_display',
      key: 'responsibility',
      render: (text) => <Tag color={text === 'السائق' ? 'red' : 'orange'}>{text}</Tag>,
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      width: 150,
      render: (_, record) => (
        <Space size="small">
          {record.status === 'pending' && (
            <Button
              size="small"
              type="primary"
              onClick={() => handleMarkPaid(record.id)}
            >
              دفع
            </Button>
          )}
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

  const documentColumns = [
    {
      title: 'النوع',
      dataIndex: 'document_type_display',
      key: 'document_type',
      render: (text) => <Tag color="blue">{text}</Tag>,
    },
    {
      title: 'الرقم',
      dataIndex: 'document_number',
      key: 'document_number',
      width: 120,
    },
    {
      title: 'المركبة/السائق',
      key: 'vehicle_driver',
      render: (_, record) => record.vehicle_info?.plate_number || record.driver_info?.name || '-',
    },
    {
      title: 'تاريخ الإصدار',
      dataIndex: 'issue_date',
      key: 'issue_date',
      render: (date) => dayjs(date).format('YYYY-MM-DD'),
    },
    {
      title: 'تاريخ الانتهاء',
      dataIndex: 'expiry_date',
      key: 'expiry_date',
      render: (date) => dayjs(date).format('YYYY-MM-DD'),
    },
    {
      title: 'الحالة',
      dataIndex: 'status_display',
      key: 'status',
      render: (text, record) => {
        let color = record.status === 'valid' ? 'green' : record.status === 'expiring_soon' ? 'orange' : 'red';
        return <Badge status={color === 'green' ? 'success' : color === 'orange' ? 'warning' : 'error'} text={text} />;
      },
    },
    {
      title: 'الأيام المتبقية',
      dataIndex: 'days_until_expiry',
      key: 'days',
      render: (days) => {
        if (days < 0) return <Tag color="red">منتهي</Tag>;
        if (days <= 30) return <Tag color="orange">{days} يوم</Tag>;
        return <Tag color="green">{days} يوم</Tag>;
      },
      sorter: (a, b) => a.days_until_expiry - b.days_until_expiry,
    },
  ];

  if (loading && !dashboard) return <Spin size="large" />;

  return (
    <div className="compliance-page" dir="rtl">
      <Row gutter={[16, 16]} style={{ marginBottom: '20px' }}>
        <Col span={24}>
          <div className="compliance-page-header">
            <h1>🚨 المخالفات وأوراق المرور</h1>
            <Space>
              <Button icon={<ReloadOutlined />} onClick={loadData} />
              <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>
                مخالفة جديدة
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
              title="المخالفات الكلية"
              value={statistics?.total || 0}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="معلقة"
              value={statistics?.pending || 0}
              valueStyle={{ color: '#faad14' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="المبلغ الإجمالي"
              value={statistics?.total_amount || 0}
              suffix="ج.م"
              valueStyle={{ color: '#ff4d4f' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="وثائق منتهية"
              value={dashboard?.expired_documents || 0}
              valueStyle={{ color: '#eb2f96' }}
            />
          </Card>
        </Col>
      </Row>

      {/* الرسوم البيانية */}
      <Row gutter={[16, 16]} style={{ marginBottom: '20px' }}>
        <Col xs={24} lg={12}>
          <Card title="توزيع المخالفات حسب النوع">
            {statistics?.by_type && (
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={statistics.by_type.map(item => ({ name: item.violation_type_display || item.violation_type, value: item.count }))}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, value }) => `${name}: ${value}`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {COLORS.map((color, index) => (
                      <Cell key={`cell-${index}`} fill={color} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            )}
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card title="المسئولية المالية">
            {statistics?.by_responsibility && (
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={statistics.by_responsibility.map(item => ({
                  name: item.responsibility === 'driver' ? 'السائق' : 'الجراج',
                  المخالفات: item.count,
                  المبلغ: parseFloat(item.total_amount)
                }))}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="المخالفات" fill="#8884d8" />
                  <Bar dataKey="المبلغ" fill="#82ca9d" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </Card>
        </Col>
      </Row>

      {/* Filters */}
      <Row gutter={[12, 12]} style={{ marginBottom: '16px' }}>
        <Col xs={24} md={10}>
          <Input.Search
            placeholder="البحث بالرقم أو المركبة أو الموقع"
            allowClear
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
          />
        </Col>
        <Col xs={24} md={7}>
          <Select
            placeholder="تصفية الحالة"
            allowClear
            style={{ width: '100%' }}
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { label: 'معلقة', value: 'pending' },
              { label: 'مدفوعة', value: 'paid' },
              { label: 'مستأنفة', value: 'appealed' },
              { label: 'ملغاة', value: 'cancelled' },
            ]}
          />
        </Col>
        <Col xs={24} md={7}>
          <Select
            placeholder="تصفية المسؤولية"
            allowClear
            style={{ width: '100%' }}
            value={responsibilityFilter}
            onChange={setResponsibilityFilter}
            options={[
              { label: 'السائق', value: 'driver' },
              { label: 'الجراج', value: 'garage' },
            ]}
          />
        </Col>
      </Row>

      {/* Tabs */}
      <Tabs
        items={[
          {
            key: '1',
            label: 'المخالفات المرورية',
            children: (
              <Table
                columns={violationColumns}
                dataSource={filteredViolations}
                loading={loading}
                rowKey="id"
                pagination={{ pageSize: 10, pageSizeOptions: ['10', '20', '50'] }}
                scroll={{ x: 1200 }}
              />
            ),
          },
          {
            key: '2',
            label: 'أوراق المرور والرخص',
            children: (
              <Table
                columns={documentColumns}
                dataSource={filteredDocuments}
                loading={loading}
                rowKey="id"
                pagination={{ pageSize: 10, pageSizeOptions: ['10', '20', '50'] }}
                scroll={{ x: 1200 }}
              />
            ),
          },
        ]}
      />

      {/* Modal */}
      <Modal
        title={editingId ? 'تعديل مخالفة' : 'مخالفة جديدة'}
        open={modalVisible}
        onOk={() => form.submit()}
        onCancel={() => setModalVisible(false)}
        width={700}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="violation_number" label="رقم المخالفة" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="vehicle" label="المركبة" rules={[{ required: true }]}>
            <Select options={vehicles} />
          </Form.Item>
          <Form.Item name="driver" label="السائق">
            <Select options={drivers} />
          </Form.Item>
          <Form.Item name="violation_type" label="نوع المخالفة" rules={[{ required: true }]}>
            <Select
              options={[
                { label: 'تجاوز السرعة', value: 'speeding' },
                { label: 'وقوف غير قانوني', value: 'parking' },
                { label: 'تجاوز الإشارة', value: 'traffic_light' },
                { label: 'عدم الحزام', value: 'seatbelt' },
                { label: 'استخدام الهاتف', value: 'phone' },
                { label: 'عدم توفر الوثائق', value: 'documents' },
              ]}
            />
          </Form.Item>
          <Form.Item name="violation_date" label="التاريخ" rules={[{ required: true }]}>
            <DatePicker />
          </Form.Item>
          <Form.Item name="location" label="الموقع" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="amount" label="المبلغ" rules={[{ required: true }]}>
            <InputNumber min={0} step={10} />
          </Form.Item>
          <Form.Item name="responsibility" label="من يتحمل" rules={[{ required: true }]}>
            <Select
              options={[
                { label: 'السائق', value: 'driver' },
                { label: 'الجراج', value: 'garage' },
              ]}
            />
          </Form.Item>
          <Form.Item name="description" label="التفاصيل">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="notes" label="الملاحظات">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default TrafficViolations;
