import React, { useState, useEffect, useCallback } from 'react';
import Modal from '../components/AppModal';
import {
  Card,
  Row,
  Col,
  Button,
  Form,
  Input,
  InputNumber,
  Table,
  Tag,
  Space,
  message,
  Spin,
  Empty,
  Statistic,
  Popconfirm,
} from 'antd';
import {
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
  ReloadOutlined,
  WarningOutlined,
  ExclamationCircleOutlined,
} from '@ant-design/icons';
import { alertAPI, settingsAPI } from '../services/api';

const AlertCenter = ({ user }) => {
  const [loading, setLoading] = useState(false);
  
  // System Settings State
  const [settings, setSettings] = useState(null);
  const [settingsModalVisible, setSettingsModalVisible] = useState(false);
  const [settingsForm] = Form.useForm();
  
  // Oil Types State
  const [oilTypes, setOilTypes] = useState([]);
  const [oilTypeModalVisible, setOilTypeModalVisible] = useState(false);
  const [editingOilType, setEditingOilType] = useState(null);
  const [oilTypeForm] = Form.useForm();
  
  // Alerts State
  const [alerts, setAlerts] = useState([]);
  const [systemAlerts, setSystemAlerts] = useState([]);
  const [alertStats, setAlertStats] = useState({
    total: 0,
    critical_count: 0,
    warning_count: 0,
  });

  // Fetch System Settings
  const fetchSettings = useCallback(async () => {
    try {
      const response = await settingsAPI.getSystemSettings();
      setSettings(response.data);
      settingsForm.setFieldsValue(response.data);
    } catch (error) {
      console.error('Error fetching settings:', error);
      message.error('فشل في جلب الإعدادات');
    }
  }, [settingsForm]);

  // Fetch Oil Types
  const fetchOilTypes = useCallback(async () => {
    try {
      const response = await settingsAPI.getOilTypes();
      setOilTypes(response.data.results || response.data);
    } catch (error) {
      console.error('Error fetching oil types:', error);
      message.error('فشل في جلب أنواع الزيوت');
    }
  }, []);

  // Fetch Alerts
  const fetchAlerts = useCallback(async () => {
    try {
      const response = await settingsAPI.getOilAlerts();
      setAlerts(response.data.alerts || []);
      setAlertStats({
        total: response.data.total || 0,
        critical_count: response.data.critical_count || 0,
        warning_count: response.data.warning_count || 0,
      });
    } catch (error) {
      console.error('Error fetching alerts:', error);
      message.error('فشل في جلب التنبيهات');
    }
  }, []);

  const fetchSystemAlerts = useCallback(async () => {
    try {
      const response = await alertAPI.getActive();
      setSystemAlerts(response.data.results || response.data || []);
    } catch (error) {
      console.error('Error fetching system alerts:', error);
      message.error(error.response?.data?.detail || 'تعذر تحميل تنبيهات المركبات');
    }
  }, []);

  // Load all data on mount
  useEffect(() => {
    fetchSettings();
    fetchOilTypes();
    fetchAlerts();
    fetchSystemAlerts();
  }, [fetchSettings, fetchOilTypes, fetchAlerts, fetchSystemAlerts]);

  // Handle Save Settings
  const handleSaveSettings = useCallback(async (values) => {
    try {
      setLoading(true);
      await settingsAPI.updateSystemSettings(values);
      message.success('تم حفظ الإعدادات بنجاح');
      setSettingsModalVisible(false);
      fetchSettings();
    } catch (error) {
      message.error('فشل في حفظ الإعدادات');
      console.error(error);
    } finally {
      setLoading(false);
    }
  }, [fetchSettings]);

  // Handle Save Oil Type
  const handleSaveOilType = useCallback(async (values) => {
    try {
      setLoading(true);
      if (editingOilType) {
        await settingsAPI.updateOilType(editingOilType.id, values);
        message.success('تم تحديث نوع الزيت بنجاح');
      } else {
        await settingsAPI.createOilType(values);
        message.success('تم إضافة نوع زيت جديد');
      }
      setOilTypeModalVisible(false);
      oilTypeForm.resetFields();
      setEditingOilType(null);
      fetchOilTypes();
    } catch (error) {
      message.error('فشل في حفظ نوع الزيت');
      console.error(error);
    } finally {
      setLoading(false);
    }
  }, [editingOilType, fetchOilTypes, oilTypeForm]);

  // Handle Delete Oil Type
  const handleDeleteOilType = useCallback(async (id) => {
    try {
      setLoading(true);
      await settingsAPI.deleteOilType(id);
      message.success('تم حذف نوع الزيت بنجاح');
      fetchOilTypes();
    } catch (error) {
      message.error('فشل في حذف نوع الزيت');
      console.error(error);
    } finally {
      setLoading(false);
    }
  }, [fetchOilTypes]);

  // Oil Types Table Columns
  const oilTypeColumns = [
    {
      title: 'الأيقونة',
      dataIndex: 'emoji',
      key: 'emoji',
      render: (emoji) => <span style={{ fontSize: '24px' }}>{emoji}</span>,
    },
    {
      title: 'اسم الزيت',
      dataIndex: 'name',
      key: 'name',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'الحد الأدنى (لتر)',
      dataIndex: 'min_required_liters',
      key: 'min_required_liters',
      render: (text) => `${text} لتر`,
    },
    {
      title: 'حد التحذير (لتر)',
      dataIndex: 'warning_threshold_liters',
      key: 'warning_threshold_liters',
      render: (text) => `${text} لتر`,
    },
    {
      title: 'الاستهلاك/1000 كم',
      dataIndex: 'consumption_rate_per_1000_km',
      key: 'consumption_rate_per_1000_km',
      render: (text) => `${text || 0} لتر`,
    },
    {
      title: 'فترة التغيير',
      dataIndex: 'change_interval_km',
      key: 'change_interval_km',
      render: (text) => `${text || 0} كم`,
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, record) => (
        <Space>
          <Button
            type="primary"
            size="small"
            icon={<EditOutlined />}
            onClick={() => {
              setEditingOilType(record);
              oilTypeForm.setFieldsValue(record);
              setOilTypeModalVisible(true);
            }}
          />
          <Popconfirm
            title="تأكيد الحذف"
            description="هل تريد حذف هذا النوع من الزيت؟"
            okText="نعم"
            cancelText="لا"
            onConfirm={() => handleDeleteOilType(record.id)}
          >
            <Button type="primary" danger size="small" icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  // Alerts Table Columns
  const alertsColumns = [
    {
      title: 'السيارة',
      dataIndex: 'vehicle_plate',
      key: 'vehicle_plate',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'نوع الزيت',
      dataIndex: 'oil_type_emoji',
      key: 'oil_type_emoji',
      render: (emoji, record) => (
        <span>
          <span style={{ fontSize: '18px', marginLeft: '8px' }}>{emoji}</span>
          {record.oil_type_name}
        </span>
      ),
    },
    {
      title: 'المستوى الحالي',
      dataIndex: 'current_liters',
      key: 'current_liters',
      render: (text) => <span>{text} لتر</span>,
    },
    {
      title: 'النسبة',
      dataIndex: 'percentage',
      key: 'percentage',
      render: (percentage, record) => {
        let color = 'green';
        if (record.is_critical) {
          color = 'red';
        } else if (record.is_below_warning) {
          color = 'orange';
        }
        return (
          <Tag color={color}>
            {percentage}%
          </Tag>
        );
      },
    },
    {
      title: 'المسافة منذ آخر تعبئة',
      dataIndex: 'distance_since_last_refill',
      key: 'distance_since_last_refill',
      render: (text) => `${text} كم`,
    },
    {
      title: 'الاستهلاك المتوقع',
      dataIndex: 'estimated_consumed_liters',
      key: 'estimated_consumed_liters',
      render: (text) => `${text} لتر`,
    },
    {
      title: 'المتبقي تقديرياً',
      dataIndex: 'estimated_remaining_liters',
      key: 'estimated_remaining_liters',
      render: (text) => `${text} لتر`,
    },
    {
      title: 'الحالة',
      key: 'status',
      render: (_, record) => {
        if (record.is_critical) {
          return (
            <Tag color="red" icon={<ExclamationCircleOutlined />}>
              حرج
            </Tag>
          );
        }
        if (record.is_below_warning) {
          return (
            <Tag color="orange" icon={<WarningOutlined />}>
              تحذير
            </Tag>
          );
        }
        return <Tag color="green">عادي</Tag>;
      },
    },
  ];

  const systemAlertColumns = [
    { title: 'التنبيه', dataIndex: 'title', key: 'title' },
    { title: 'المركبة', dataIndex: 'vehicle_info', key: 'vehicle', render: (value) => value?.plate_number || '—' },
    { title: 'التفاصيل', dataIndex: 'description', key: 'description' },
    { title: 'الأولوية', dataIndex: 'priority_display', key: 'priority', render: (value, record) => (
      <Tag color={record.priority === 'urgent' || record.priority === 'high' ? 'red' : 'orange'}>{value}</Tag>
    ) },
    { title: 'الإجراءات', key: 'actions', render: (_, record) => (
      <Button size="small" onClick={async () => {
        try {
          await alertAPI.acknowledge(record.id);
          await fetchSystemAlerts();
          message.success('تم تأكيد التنبيه');
        } catch (error) {
          message.error(error.response?.data?.detail || 'تعذر تأكيد التنبيه');
        }
      }}>تأكيد</Button>
    ) },
  ];

  return (
    <>
      <div className="page-header">
        <h1>⚙️ مركز التنبيهات والإعدادات</h1>
        <Button icon={<ReloadOutlined />} onClick={() => {
          fetchSettings();
          fetchOilTypes();
          fetchAlerts();
          fetchSystemAlerts();
        }}>
          تحديث
        </Button>
      </div>

      {/* System Settings Section */}
      <Card style={{ marginBottom: 24 }}>
        <h2 style={{ marginBottom: 16 }}>🌙 إعدادات الراتب</h2>
        {settings ? (
          <Row gutter={[24, 24]}>
            <Col xs={24} sm={12} md={6}>
              <Card style={{ textAlign: 'center', background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', color: '#fff' }}>
                <Statistic
                  title={<span style={{ color: '#fff' }}>سعر الليلة</span>}
                  value={settings.night_allowance_rate}
                  suffix="ج.م"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} md={6}>
              <Card style={{ textAlign: 'center', background: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)', color: '#fff' }}>
                <Statistic
                  title={<span style={{ color: '#fff' }}>الحد الأقصى للسلفة</span>}
                  value={settings.max_advance}
                  suffix="ج.م"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} md={12}>
              <Button
                type="primary"
                size="large"
                icon={<EditOutlined />}
                onClick={() => setSettingsModalVisible(true)}
              >
                تعديل الإعدادات
              </Button>
            </Col>
          </Row>
        ) : (
          <Spin />
        )}
      </Card>

      {/* Oil Types Section */}
      <Card style={{ marginBottom: 24 }}>
        <h2 style={{ marginBottom: 16 }}>🛢️ متطلبات الزيوت</h2>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingOilType(null);
            oilTypeForm.resetFields();
            setOilTypeModalVisible(true);
          }}
          style={{ marginBottom: 16 }}
        >
          إضافة نوع زيت
        </Button>

        <Table
          columns={oilTypeColumns}
          dataSource={oilTypes}
          loading={loading}
          rowKey="id"
          pagination={{ pageSize: 10 }}
        />
      </Card>

      {/* Alerts Section */}
      <Card>
        <h2 style={{ marginBottom: 16 }}>⚠️ التنبيهات النشطة</h2>

        <Card size="small" title="تنبيهات المركبات والفحص الدوري" style={{ marginBottom: 24 }}>
          {systemAlerts.length
            ? <Table columns={systemAlertColumns} dataSource={systemAlerts} rowKey="id" pagination={{ pageSize: 5 }} />
            : <Empty description="لا توجد تنبيهات مركبات نشطة" />}
        </Card>

        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          <Col xs={24} sm={12} md={8}>
            <Card style={{ textAlign: 'center', background: 'linear-gradient(135deg, #fa709a 0%, #fee140 100%)', color: '#fff' }}>
              <Statistic
                title={<span style={{ color: '#fff' }}>إجمالي التنبيهات</span>}
                value={alertStats.total}
                suffix="⚠️"
                valueStyle={{ color: '#fff', fontSize: '32px' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={8}>
            <Card style={{ textAlign: 'center', background: 'linear-gradient(135deg, #f5576c 0%, #f093fb 100%)', color: '#fff' }}>
              <Statistic
                title={<span style={{ color: '#fff' }}>تنبيهات حرجة</span>}
                value={alertStats.critical_count}
                suffix="🔴"
                valueStyle={{ color: '#fff', fontSize: '32px' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={8}>
            <Card style={{ textAlign: 'center', background: 'linear-gradient(135deg, #ffa400 0%, #ffb950 100%)', color: '#fff' }}>
              <Statistic
                title={<span style={{ color: '#fff' }}>تحذيرات</span>}
                value={alertStats.warning_count}
                suffix="🟠"
                valueStyle={{ color: '#fff', fontSize: '32px' }}
              />
            </Card>
          </Col>
        </Row>

        {alerts.length === 0 ? (
          <Empty description="لا توجد تنبيهات نشطة ✅" />
        ) : (
          <Table
            columns={alertsColumns}
            dataSource={alerts}
            loading={loading}
            rowKey="id"
            pagination={{ pageSize: 10 }}
          />
        )}
      </Card>

      {/* Settings Modal */}
      <Modal
        title="تعديل بيانات الشركة وإعدادات الراتب والسلفة"
        open={settingsModalVisible}
        onCancel={() => setSettingsModalVisible(false)}
        footer={null}
        width={600}
      >
        <Form
          form={settingsForm}
          layout="vertical"
          onFinish={handleSaveSettings}
        >
          <Form.Item
            name="company_name"
            label="اسم الشركة"
            rules={[{ required: true, whitespace: true, message: 'اسم الشركة مطلوب' }]}
          >
            <Input placeholder="اسم الشركة الظاهر في الفوتر" />
          </Form.Item>
          <Form.Item name="company_address" label="عنوان الشركة">
            <Input placeholder="عنوان الشركة" />
          </Form.Item>
          <Form.Item name="company_phone" label="تليفون الشركة">
            <Input placeholder="رقم تليفون الشركة" />
          </Form.Item>
          <Form.Item
            name="night_allowance_rate"
            label="🌙 سعر الليلة (ج.م)"
            rules={[{ required: true, message: 'الرجاء إدخال سعر الليلة' }]}
          >
            <InputNumber
              min={0}
              step={10}
              precision={2}
              style={{ width: '100%' }}
              placeholder="150"
            />
          </Form.Item>

          <Form.Item
            name="max_advance"
            label="💰 الحد الأقصى للسلفة (ج.م)"
            rules={[{ required: true, message: 'الرجاء إدخال الحد الأقصى' }]}
          >
            <InputNumber
              min={0}
              step={100}
              precision={2}
              style={{ width: '100%' }}
              placeholder="5000"
            />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>
                حفظ
              </Button>
              <Button onClick={() => setSettingsModalVisible(false)}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      {/* Oil Type Modal */}
      <Modal
        title={editingOilType ? 'تعديل نوع الزيت' : 'إضافة نوع زيت جديد'}
        open={oilTypeModalVisible}
        onCancel={() => {
          setOilTypeModalVisible(false);
          setEditingOilType(null);
          oilTypeForm.resetFields();
        }}
        footer={null}
        width={600}
      >
        <Form
          form={oilTypeForm}
          layout="vertical"
          onFinish={handleSaveOilType}
        >
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="name"
                label="اسم الزيت"
                rules={[{ required: true, message: 'الرجاء إدخال اسم الزيت' }]}
              >
                <Input placeholder="مثال: زيت المحرك" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="emoji"
                label="أيقونة"
                initialValue="🛢️"
              >
                <Input placeholder="🛢️" maxLength={2} />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="min_required_liters"
                label="الحد الأدنى المطلوب (لتر)"
                rules={[{ required: true, message: 'الرجاء إدخال الحد الأدنى' }]}
              >
                <InputNumber
                  min={0}
                  step={5}
                  precision={2}
                  style={{ width: '100%' }}
                  placeholder="50"
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="warning_threshold_liters"
                label="حد التحذير (لتر)"
                rules={[{ required: true, message: 'الرجاء إدخال حد التحذير' }]}
              >
                <InputNumber
                  min={0}
                  step={5}
                  precision={2}
                  style={{ width: '100%' }}
                  placeholder="20"
                />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="consumption_rate_per_1000_km"
                label="الاستهلاك لكل 1000 كم (لتر)"
              >
                <InputNumber
                  min={0}
                  step={0.01}
                  precision={3}
                  style={{ width: '100%' }}
                  placeholder="0.5"
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="change_interval_km"
                label="فترة التغيير المقترحة (كم)"
              >
                <InputNumber
                  min={0}
                  step={1000}
                  precision={0}
                  style={{ width: '100%' }}
                  placeholder="10000"
                />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>
                حفظ
              </Button>
              <Button onClick={() => {
                setOilTypeModalVisible(false);
                setEditingOilType(null);
                oilTypeForm.resetFields();
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
};

export default AlertCenter;
