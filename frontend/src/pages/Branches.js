import React, { useState, useEffect } from 'react';
import Modal from '../components/AppModal';
import {
  Table,
  Button,
  Form,
  Input,
  Select,
  message,
  Card,
  Statistic,
  Row,
  Col,
  Drawer,
  Tabs,
  Tag,
  Space,
  Spin,
  InputNumber,
  Checkbox,
  Alert,
  Progress,
  Badge,
  Avatar,
  Image,
} from 'antd';
import {
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
  EyeOutlined,
  BellOutlined,
  CheckCircleOutlined,
  WarningOutlined,
  ExclamationCircleOutlined,
} from '@ant-design/icons';
import { authAPI, branchAPI } from '../services/api';

function Branches() {
  const [branches, setBranches] = useState([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingBranch, setEditingBranch] = useState(null);
  const [form] = Form.useForm();
  const [selectedBranch, setSelectedBranch] = useState(null);
  const [drawerVisible, setDrawerVisible] = useState(false);
  const [transactions, setTransactions] = useState([]);
  const [custodyStatus, setCustodyStatus] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [statistics, setStatistics] = useState(null);
  const [transactionsLoading, setTransactionsLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('details');
  const [addCustodyVisible, setAddCustodyVisible] = useState(false);
  const [addCustodyLoading, setAddCustodyLoading] = useState(false);
  const [addCustodyForm] = Form.useForm();
  const [withdrawCustodyVisible, setWithdrawCustodyVisible] = useState(false);
  const [withdrawCustodyLoading, setWithdrawCustodyLoading] = useState(false);
  const [withdrawCustodyForm] = Form.useForm();
  const [drivers, setDrivers] = useState([]);
  const [branchImage, setBranchImage] = useState(null);

  // تحميل البيانات عند الدخول
  useEffect(() => {
    fetchBranches();
  }, []);

  const fetchBranches = async () => {
    try {
      setLoading(true);
      const response = await branchAPI.getBranches();
      setBranches(response.data.results || response.data);
    } catch (error) {
      console.error('خطأ في تحميل الفروع:', error);
      message.error('فشل تحميل الفروع');
    } finally {
      setLoading(false);
    }
  };

  const fetchBranchDetails = async (branchId) => {
    try {
      setTransactionsLoading(true);
      const [transRes, statusRes, alertsRes, statsRes] = await Promise.all([
        branchAPI.getCustodyTransactions(branchId),
        branchAPI.getCustodyStatus(branchId),
        branchAPI.getCustodyAlerts(branchId),
        branchAPI.getCustodyStatistics(branchId),
      ]);
      setTransactions(transRes.data.results || transRes.data);
      setCustodyStatus(statusRes.data);
      setAlerts(alertsRes.data.results || alertsRes.data);
      setStatistics(statsRes.data);
    } catch (error) {
      console.error('خطأ في تحميل تفاصيل الفرع:', error);
      message.error('فشل تحميل التفاصيل');
    } finally {
      setTransactionsLoading(false);
    }
  };

  const handleAcknowledgeAlert = async (alertId) => {
    try {
      await branchAPI.acknowledgeAlert(alertId);
      message.success('تم تأكيد التنبيه بنجاح');
      if (selectedBranch) {
        await fetchBranchDetails(selectedBranch.id);
      }
    } catch (error) {
      console.error('خطأ:', error);
      message.error('فشل تأكيد التنبيه');
    }
  };

  const showModal = (branch = null) => {
    setBranchImage(null);
    if (branch) {
      setEditingBranch(branch);
      form.setFieldsValue({
        name: branch.name,
        code: branch.code,
        address: branch.address,
        phone: branch.phone,
        phone_numbers: branch.phone_numbers?.length
          ? branch.phone_numbers.map(({ phone_number, phone_type, is_active }) => ({ phone_number, phone_type, is_active }))
          : branch.phone ? [{ phone_number: branch.phone, phone_type: 'primary', is_active: true }] : [{ phone_number: '', phone_type: 'primary', is_active: true }],
        contacts: branch.contacts?.length
          ? branch.contacts.map(({ name, job_title }) => ({ name, job_title }))
          : [{ name: '', job_title: '' }],
        bank_accounts: (branch.bank_accounts || []).map(({ bank_name, account_number }) => ({ bank_name, account_number })),
        total_custody: branch.total_custody,
        custody_alert_threshold: branch.custody_alert_threshold,
        is_headquarters: branch.is_headquarters,
      });
    } else {
      setEditingBranch(null);
      form.resetFields();
      form.setFieldsValue({
        phone_numbers: [{ phone_number: '', phone_type: 'primary', is_active: true }],
        contacts: [{ name: '', job_title: '' }],
        bank_accounts: [],
      });
    }
    setModalVisible(true);
  };

  const handleSubmit = async (values) => {
    try {
      const branchData = branchImage ? { ...values, image: branchImage } : values;
      branchData.phone = branchData.phone_numbers?.[0]?.phone_number || '';
      if (editingBranch) {
        await branchAPI.updateBranch(editingBranch.id, branchData);
        message.success('تم تحديث الفرع بنجاح');
      } else {
        await branchAPI.createBranch(branchData);
        message.success('تم إضافة الفرع بنجاح');
      }
      setModalVisible(false);
      form.resetFields();
      setBranchImage(null);
      fetchBranches();
    } catch (error) {
      console.error('خطأ:', error);
      const responseData = error.response?.data;
      const fieldLabels = {
        name: 'اسم الفرع',
        code: 'كود الفرع',
        address: 'العنوان',
        phone: 'هاتف الفرع',
        image: 'صورة الفرع',
        total_custody: 'رصيد العهدة الأساسي',
        custody_alert_threshold: 'حد التنبيه',
      };
      const errorDetails = responseData && typeof responseData === 'object'
        ? Object.entries(responseData)
          .map(([field, errors]) => {
            const detail = Array.isArray(errors) ? errors.join('، ') : String(errors);
            return `${fieldLabels[field] || field}: ${detail}`;
          })
          .join(' | ')
        : '';
      message.error(errorDetails || responseData?.detail || 'فشل العملية');
    }
  };

  const handleAddCustody = async (values) => {
    if (!selectedBranch) return;
    try {
      setAddCustodyLoading(true);
      await branchAPI.addCustodyBalance(selectedBranch.id, values);
      message.success('تمت إضافة الرصيد إلى عهدة الفرع');
      setAddCustodyVisible(false);
      addCustodyForm.resetFields();
      await Promise.all([
        fetchBranchDetails(selectedBranch.id),
        fetchBranches(),
      ]);
    } catch (error) {
      message.error(error.response?.data?.amount?.[0] || error.response?.data?.detail || 'تعذرت إضافة رصيد العهدة');
    } finally {
      setAddCustodyLoading(false);
    }
  };

  const openWithdrawCustody = async () => {
    setWithdrawCustodyVisible(true);
    if (drivers.length) return;
    try {
      const response = await authAPI.getDrivers();
      setDrivers(response.data.results || response.data);
    } catch (error) {
      setWithdrawCustodyVisible(false);
      message.error(error.response?.data?.detail || 'تعذر تحميل قائمة السائقين');
    }
  };

  const handleWithdrawCustody = async (values) => {
    if (!selectedBranch) return;
    try {
      setWithdrawCustodyLoading(true);
      await branchAPI.withdrawCustodyToDriver(selectedBranch.id, values);
      message.success('تم سحب المبلغ من عهدة الفرع وإضافته إلى حساب السائق');
      setWithdrawCustodyVisible(false);
      withdrawCustodyForm.resetFields();
      await Promise.all([
        fetchBranchDetails(selectedBranch.id),
        fetchBranches(),
      ]);
    } catch (error) {
      message.error(
        error.response?.data?.amount?.[0]
        || error.response?.data?.detail
        || error.response?.data?.driver_id?.[0]
        || 'تعذر سحب العهدة للسائق'
      );
    } finally {
      setWithdrawCustodyLoading(false);
    }
  };

  const handleDelete = async (branchId) => {
    try {
      await branchAPI.deleteBranch(branchId);
      message.success('تم حذف الفرع بنجاح');
      fetchBranches();
    } catch (error) {
      console.error('خطأ:', error);
      message.error('فشل الحذف');
    }
  };

  const showDetails = async (branch) => {
    setSelectedBranch(branch);
    setDrawerVisible(true);
    await fetchBranchDetails(branch.id);
  };

  const getAlertIcon = (alertType) => {
    switch (alertType) {
      case 'low_balance':
        return <WarningOutlined />;
      case 'critical':
        return <ExclamationCircleOutlined />;
      case 'zero':
        return <ExclamationCircleOutlined />;
      default:
        return <BellOutlined />;
    }
  };

  const getAlertColor = (alertType) => {
    switch (alertType) {
      case 'low_balance':
        return 'warning';
      case 'critical':
        return 'error';
      case 'zero':
        return 'error';
      default:
        return 'default';
    }
  };

  const transactionColumns = [
    {
      title: 'رقم الجولة',
      dataIndex: 'journey_number',
      key: 'journey_number',
      width: 120,
    },
    {
      title: 'السائق',
      dataIndex: 'driver_name',
      key: 'driver_name',
      render: (name) => name || '-',
      width: 130,
    },
    {
      title: 'نوع العملية',
      dataIndex: 'transaction_type_display',
      key: 'transaction_type_display',
      render: (text, record) => {
        const colors = {
          'خصم عهدة': 'red',
          'استرجاع عهدة': 'green',
          'إضافة عهدة': 'blue',
        };
        return <Tag color={colors[text]}>{text}</Tag>;
      },
      width: 120,
    },
    {
      title: 'المبلغ',
      dataIndex: 'amount',
      key: 'amount',
      render: (amount) => `${Number(amount).toFixed(2)} ج.م`,
      width: 100,
    },
    {
      title: 'التاريخ',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date) => new Date(date).toLocaleString('ar-EG'),
      width: 170,
    },
    {
      title: 'ملاحظات',
      dataIndex: 'notes',
      key: 'notes',
      width: 150,
    },
  ];

  const alertColumns = [
    {
      title: 'التنبيه',
      dataIndex: 'alert_type_display',
      key: 'alert_type_display',
      render: (text, record) => (
        <Tag color={getAlertColor(record.alert_type)} icon={getAlertIcon(record.alert_type)}>
          {text}
        </Tag>
      ),
      width: 120,
    },
    {
      title: 'الرصيد',
      dataIndex: 'remaining_custody',
      key: 'remaining_custody',
      render: (amount) => `${Number(amount).toFixed(2)} ج.م`,
      width: 120,
    },
    {
      title: 'نسبة الاستخدام',
      dataIndex: 'percentage_used',
      key: 'percentage_used',
      render: (percentage) => `${percentage}%`,
      width: 100,
    },
    {
      title: 'الحالة',
      dataIndex: 'is_acknowledged',
      key: 'is_acknowledged',
      render: (isAck) => isAck ? <CheckCircleOutlined style={{ color: 'green' }} /> : <Tag color="blue">جديد</Tag>,
      width: 100,
    },
    {
      title: 'التاريخ',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date) => new Date(date).toLocaleDateString('ar-EG'),
      width: 120,
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, record) => (
        !record.is_acknowledged && (
          <Button
            type="primary"
            size="small"
            onClick={() => handleAcknowledgeAlert(record.id)}
          >
            تأكيد
          </Button>
        )
      ),
      width: 100,
    },
  ];

  const branchColumns = [
    {
      title: 'اسم الفرع',
      dataIndex: 'name',
      key: 'name',
      width: 150,
      render: (name, record) => (
        <Space>
          <Avatar src={record.image} style={{ backgroundColor: '#1677ff' }}>
            {name?.[0] || 'ف'}
          </Avatar>
          <strong>{name}</strong>
        </Space>
      ),
    },
    {
      title: 'الكود',
      dataIndex: 'code',
      key: 'code',
      width: 80,
    },
    {
      title: 'الهاتف',
      dataIndex: 'phone',
      key: 'phone',
      width: 120,
      render: (phone, record) => record.phone_numbers?.length
        ? record.phone_numbers.map(({ phone_number }) => phone_number).join('، ')
        : phone || '—',
    },
    {
      title: 'المسؤولون',
      dataIndex: 'contacts',
      key: 'contacts',
      width: 180,
      render: (contacts = []) => contacts.length
        ? contacts.map(({ name, job_title }) => `${name}${job_title ? ` (${job_title})` : ''}`).join('، ')
        : '—',
    },
    {
      title: 'الحسابات البنكية',
      dataIndex: 'bank_accounts',
      key: 'bank_accounts',
      width: 180,
      render: (accounts = []) => accounts.length
        ? accounts.map(({ bank_name, account_number }) => `${bank_name ? `${bank_name}: ` : ''}${account_number}`).join('، ')
        : '—',
    },
    {
      title: 'العهدة الإجمالية',
      dataIndex: 'funded_custody',
      key: 'funded_custody',
      render: (custody) => `${Number(custody).toFixed(2)} ج.م`,
      width: 130,
    },
    {
      title: 'الرصيد المتبقي',
      dataIndex: 'remaining_custody',
      key: 'remaining_custody',
      render: (remaining, record) => {
        const numRemaining = Number(remaining);
        const numTotal = Number(record.funded_custody || record.total_custody);
        const percentage = (numRemaining / numTotal * 100).toFixed(1);
        const color = numRemaining > 0 ? '#52c41a' : '#ff4d4f';
        return (
          <span style={{ color, fontWeight: 'bold' }}>
            {numRemaining.toFixed(2)} ج.م ({percentage}%)
          </span>
        );
      },
      width: 150,
    },
    {
      title: 'المقر الرئيسي',
      dataIndex: 'is_headquarters',
      key: 'is_headquarters',
      render: (is_hq) => is_hq ? <Tag color="blue">نعم</Tag> : <Tag>لا</Tag>,
      width: 100,
    },
    {
      title: 'حالة التنبيهات',
      dataIndex: 'custody_alerts',
      key: 'alerts',
      render: (alerts) => {
        const unacknowledged = alerts?.filter(a => !a.is_acknowledged).length || 0;
        const critical = alerts?.filter(a => a.alert_type === 'critical' && !a.is_acknowledged).length || 0;
        
        if (critical > 0) {
          return <Badge count={critical} showZero color="#ff4d4f" title="حرجة" />;
        }
        if (unacknowledged > 0) {
          return <Badge count={unacknowledged} showZero color="#faad14" title="تنبيهات" />;
        }
        return <CheckCircleOutlined style={{ color: 'green' }} />;
      },
      width: 120,
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      width: 150,
      render: (_, record) => (
        <Space>
          <Button
            type="primary"
            icon={<EyeOutlined />}
            size="small"
            onClick={() => showDetails(record)}
            title="عرض التفاصيل"
          />
          <Button
            type="default"
            icon={<EditOutlined />}
            size="small"
            onClick={() => showModal(record)}
            title="تعديل"
          />
          <Button
            type="danger"
            icon={<DeleteOutlined />}
            size="small"
            onClick={() => {
              Modal.confirm({
                title: 'تأكيد الحذف',
                content: 'هل تريد حذف هذا الفرع؟',
                okText: 'نعم',
                cancelText: 'لا',
                onOk: () => handleDelete(record.id),
              });
            }}
            title="حذف"
          />
        </Space>
      ),
    },
  ];

  return (
    <div className="branches-page" dir="rtl">
      <Card
        title="إدارة الفروع والعهد"
        extra={
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => showModal()}
          >
            إضافة فرع جديد
          </Button>
        }
        loading={loading}
      >
        <Table
          columns={branchColumns}
          dataSource={branches}
          rowKey="id"
          pagination={{ pageSize: 10 }}
          loading={loading}
          scroll={{ x: 1200 }}
        />
      </Card>

      {/* Modal للإضافة والتعديل */}
      <Modal
        title={editingBranch ? 'تعديل الفرع' : 'إضافة فرع جديد'}
        open={modalVisible}
        onCancel={() => {
          setModalVisible(false);
          form.resetFields();
          setBranchImage(null);
        }}
        footer={null}
        width={850}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Form.Item label="صورة الفرع">
            {editingBranch?.image && (
              <div style={{ marginBottom: 12 }}>
                <Image src={editingBranch.image} alt={`صورة ${editingBranch.name}`} width={120} />
              </div>
            )}
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setBranchImage(event.target.files?.[0] || null)}
            />
          </Form.Item>
          <Form.Item
            label="اسم الفرع"
            name="name"
            rules={[{ required: true, message: 'الرجاء إدخال اسم الفرع' }]}
          >
            <Input placeholder="مثال: فرع الإسكندرية" />
          </Form.Item>

          <Form.Item
            label="كود الفرع"
            name="code"
            rules={[
              { required: true, message: 'الرجاء إدخال كود الفرع' },
              { max: 10, message: 'يجب أن لا يتجاوز 10 أحرف' },
            ]}
          >
            <Input placeholder="مثال: ISC" />
          </Form.Item>

          <Form.Item
            label="العنوان"
            name="address"
            rules={[{ required: true, message: 'الرجاء إدخال العنوان' }]}
          >
            <Input.TextArea placeholder="العنوان الكامل للفرع" rows={3} />
          </Form.Item>

          <Form.List
            name="contacts"
            rules={[{ validator: async (_, value) => {
              if (!value?.length) throw new Error('أضف مسؤولاً واحداً على الأقل');
            } }]}
          >
            {(fields, { add, remove }, { errors }) => (
              <Card size="small" title="المسؤولون" style={{ marginBottom: 16 }}>
                {fields.map((field) => (
                  <Row key={field.key} gutter={12} align="middle">
                    <Col xs={11} sm={10}>
                      <Form.Item name={[field.name, 'name']} label="الاسم" rules={[{ required: true, whitespace: true }]}>
                        <Input placeholder="اسم المسؤول" />
                      </Form.Item>
                    </Col>
                    <Col xs={11} sm={10}>
                      <Form.Item name={[field.name, 'job_title']} label="الوظيفة">
                        <Input placeholder="المسمى الوظيفي" />
                      </Form.Item>
                    </Col>
                    <Col xs={2} sm={4}>
                      <Button danger icon={<DeleteOutlined />} onClick={() => remove(field.name)}>حذف</Button>
                    </Col>
                  </Row>
                ))}
                <Form.ErrorList errors={errors} />
                <Button type="dashed" onClick={() => add({ name: '', job_title: '' })} icon={<PlusOutlined />}>
                  إضافة مسؤول
                </Button>
              </Card>
            )}
          </Form.List>

          <Form.List
            name="phone_numbers"
            rules={[{ validator: async (_, value) => {
              if (!value?.length) throw new Error('أضف رقم هاتف واحداً على الأقل');
            } }]}
          >
            {(fields, { add, remove }, { errors }) => (
              <Card size="small" title="أرقام الهاتف" style={{ marginBottom: 16 }}>
                {fields.map((field) => (
                  <Row key={field.key} gutter={12} align="middle">
                    <Col xs={12} sm={10}>
                      <Form.Item name={[field.name, 'phone_number']} label="رقم الهاتف" rules={[
                        { required: true, whitespace: true },
                        { pattern: /^\d{11}$/, message: 'أدخل رقم هاتف مكوّناً من 11 رقماً' },
                      ]}>
                        <Input type="tel" maxLength={11} placeholder="01012345678" />
                      </Form.Item>
                    </Col>
                    <Col xs={9} sm={10}>
                      <Form.Item name={[field.name, 'phone_type']} label="نوع الرقم" rules={[{ required: true }]}>
                        <Select options={[
                          { value: 'primary', label: 'الرقم الأساسي' },
                          { value: 'secondary', label: 'رقم ثانوي' },
                          { value: 'fax', label: 'فاكس' },
                          { value: 'other', label: 'أخرى' },
                        ]} />
                      </Form.Item>
                    </Col>
                    <Col xs={3} sm={4}>
                      <Button danger icon={<DeleteOutlined />} onClick={() => remove(field.name)}>حذف</Button>
                    </Col>
                  </Row>
                ))}
                <Form.ErrorList errors={errors} />
                <Button type="dashed" onClick={() => add({ phone_number: '', phone_type: 'secondary', is_active: true })} icon={<PlusOutlined />}>
                  إضافة رقم هاتف
                </Button>
              </Card>
            )}
          </Form.List>

          <Form.List name="bank_accounts">
            {(fields, { add, remove }) => (
              <Card size="small" title="الحسابات البنكية" style={{ marginBottom: 16 }}>
                {fields.map((field) => (
                  <Row key={field.key} gutter={12} align="middle">
                    <Col xs={9} sm={9}>
                      <Form.Item name={[field.name, 'bank_name']} label="اسم البنك">
                        <Input />
                      </Form.Item>
                    </Col>
                    <Col xs={11} sm={11}>
                      <Form.Item name={[field.name, 'account_number']} label="رقم الحساب" rules={[{ required: true, whitespace: true }]}>
                        <Input />
                      </Form.Item>
                    </Col>
                    <Col xs={4} sm={4}>
                      <Button danger icon={<DeleteOutlined />} onClick={() => remove(field.name)}>حذف</Button>
                    </Col>
                  </Row>
                ))}
                <Button type="dashed" onClick={() => add({ bank_name: '', account_number: '' })} icon={<PlusOutlined />}>
                  إضافة حساب بنكي
                </Button>
              </Card>
            )}
          </Form.List>

          <Form.Item
            label="رصيد العهدة الأساسي (ج.م)"
            extra="الإضافات اللاحقة تُسجّل من زر إضافة عهدة وتُضاف تلقائياً إلى الإجمالي."
            name="total_custody"
            rules={[
              { required: true, message: 'الرجاء إدخال العهدة الإجمالية' },
              { type: 'number', message: 'يجب أن تكون قيمة رقمية' },
            ]}
          >
            <InputNumber
              placeholder="0.00"
              formatter={(value) => `${value}`.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}
              parser={(value) => value.replace(/\$\s?|(,*)/g, '')}
              step={100}
              min={0}
              style={{ width: '100%' }}
            />
          </Form.Item>

          <Form.Item
            label="حد التنبيه (%)"
            name="custody_alert_threshold"
            rules={[{ required: true, message: 'الرجاء إدخال حد التنبيه' }]}
          >
            <InputNumber
              placeholder="20"
              min={1}
              max={100}
              style={{ width: '100%' }}
            />
          </Form.Item>

          <Form.Item
            name="is_headquarters"
            valuePropName="checked"
          >
            <Checkbox>هل هذا هو المقر الرئيسي؟</Checkbox>
          </Form.Item>

          <Form.Item>
            <Button type="primary" htmlType="submit" block>
              {editingBranch ? 'تحديث الفرع' : 'إضافة الفرع'}
            </Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`إضافة رصيد لعهدة ${selectedBranch?.name || 'الفرع'}`}
        open={addCustodyVisible}
        onCancel={() => {
          setAddCustodyVisible(false);
          addCustodyForm.resetFields();
        }}
        onOk={() => addCustodyForm.submit()}
        confirmLoading={addCustodyLoading}
      >
        <Form form={addCustodyForm} layout="vertical" onFinish={handleAddCustody}>
          <Form.Item
            label="المبلغ المضاف (ج.م)"
            name="amount"
            rules={[
              { required: true, message: 'أدخل المبلغ' },
              { type: 'number', min: 0.01, message: 'يجب أن يكون المبلغ أكبر من صفر' },
            ]}
          >
            <InputNumber min={0.01} step={0.01} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="ملاحظات" name="notes">
            <Input.TextArea rows={3} placeholder="سبب أو تفاصيل إضافة الرصيد" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`سحب عهدة لسائق من ${selectedBranch?.name || 'الفرع'}`}
        open={withdrawCustodyVisible}
        onCancel={() => {
          setWithdrawCustodyVisible(false);
          withdrawCustodyForm.resetFields();
        }}
        onOk={() => withdrawCustodyForm.submit()}
        confirmLoading={withdrawCustodyLoading}
      >
        <Form form={withdrawCustodyForm} layout="vertical" onFinish={handleWithdrawCustody}>
          <Form.Item
            label="السائق"
            name="driver_id"
            rules={[{ required: true, message: 'اختر السائق' }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              placeholder="اختر السائق"
              options={drivers.map((driver) => ({
                value: driver.id,
                label: `${driver.first_name || ''} ${driver.last_name || ''}`.trim() || driver.username,
              }))}
            />
          </Form.Item>
          <Form.Item
            label="المبلغ المسحوب (ج.م)"
            name="amount"
            rules={[
              { required: true, message: 'أدخل المبلغ' },
              { type: 'number', min: 0.01, message: 'يجب أن يكون المبلغ أكبر من صفر' },
            ]}
          >
            <InputNumber
              min={0.01}
              max={Number(custodyStatus?.remaining_custody || 0)}
              step={0.01}
              precision={2}
              style={{ width: '100%' }}
            />
          </Form.Item>
          <Form.Item label="البيان" name="reason">
            <Input.TextArea rows={3} placeholder="سبب صرف العهدة للسائق" />
          </Form.Item>
          <Alert
            type="info"
            showIcon
            message={`الرصيد المتاح: ${Number(custodyStatus?.remaining_custody || 0).toLocaleString('ar-EG', { minimumFractionDigits: 2 })} ج.م. سيُسجل السحب بتاريخ ووقت تنفيذه ويُضاف كسلفة معتمدة إلى حساب السائق.`}
          />
        </Form>
      </Modal>

      {/* Drawer لعرض تفاصيل الفرع */}
      <Drawer
        title={selectedBranch?.name}
        placement="left"
        onClose={() => {
          setDrawerVisible(false);
          setSelectedBranch(null);
          setTransactions([]);
          setAlerts([]);
          setStatistics(null);
          setCustodyStatus(null);
        }}
        open={drawerVisible}
        width={900}
      >
        <Spin spinning={transactionsLoading}>
          {selectedBranch && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 20 }}>
              {selectedBranch.image ? (
                <Image
                  src={selectedBranch.image}
                  alt={`صورة ${selectedBranch.name}`}
                  width={88}
                  height={88}
                  style={{ objectFit: 'cover', borderRadius: 8 }}
                />
              ) : (
                <Avatar size={88} style={{ backgroundColor: '#1677ff', fontSize: 32 }}>
                  {selectedBranch.name?.[0] || 'ف'}
                </Avatar>
              )}
              <div>
                <h2 style={{ margin: 0 }}>{selectedBranch.name}</h2>
                <span style={{ color: '#64748b' }}>كود الفرع: {selectedBranch.code}</span>
              </div>
            </div>
          )}
          {custodyStatus && (
            <>
              <Card
                title="حالة العهدة"
                extra={
                  <Space wrap>
                    <Button
                      type="primary"
                      icon={<PlusOutlined />}
                      onClick={() => setAddCustodyVisible(true)}
                    >
                      إضافة عهدة
                    </Button>
                    <Button
                      icon={<PlusOutlined />}
                      onClick={openWithdrawCustody}
                    >
                      سحب عهدة لسائق
                    </Button>
                  </Space>
                }
                style={{ marginBottom: '20px' }}
              >
                <Row gutter={16}>
                  <Col span={12}>
                    <Statistic
                      title="العهدة الإجمالية"
                      value={custodyStatus.total_custody}
                      precision={2}
                      suffix="ج.م"
                      valueStyle={{ color: '#1890ff' }}
                    />
                  </Col>
                  <Col span={12}>
                    <Statistic
                      title="المستخدمة"
                      value={custodyStatus.used_custody}
                      precision={2}
                      suffix="ج.م"
                      valueStyle={{ color: '#ff4d4f' }}
                    />
                  </Col>
                  <Col span={12} style={{ marginTop: '16px' }}>
                    <Statistic
                      title="الرصيد المتبقي"
                      value={custodyStatus.remaining_custody}
                      precision={2}
                      suffix="ج.م"
                      valueStyle={{ color: '#52c41a' }}
                    />
                  </Col>
                  <Col span={12} style={{ marginTop: '16px' }}>
                    <Statistic
                      title="نسبة الاستخدام"
                      value={custodyStatus.percentage_used}
                      precision={1}
                      suffix="%"
                      valueStyle={{ color: '#faad14' }}
                    />
                  </Col>
                </Row>
                
                {/* شريط التقدم */}
                <div style={{ marginTop: '20px' }}>
                  <Progress
                    percent={custodyStatus.percentage_used}
                    status={
                      custodyStatus.percentage_used >= 90
                        ? 'exception'
                        : custodyStatus.percentage_used >= 70
                        ? 'normal'
                        : 'success'
                    }
                  />
                </div>
              </Card>

              {/* التنبيهات */}
              {alerts.length > 0 && (
                <Card title="⚠️ التنبيهات" style={{ marginBottom: '20px' }}>
                  {alerts.map((alert) => (
                    <Alert
                      key={alert.id}
                      message={alert.alert_type_display}
                      description={`الرصيد: ${Number(alert.remaining_custody).toFixed(2)} ج.م (${alert.percentage_used}% مستخدم)`}
                      type={getAlertColor(alert.alert_type)}
                      closable={false}
                      style={{ marginBottom: '10px' }}
                      action={
                        !alert.is_acknowledged && (
                          <Button
                            size="small"
                            onClick={() => handleAcknowledgeAlert(alert.id)}
                          >
                            تأكيد
                          </Button>
                        )
                      }
                    />
                  ))}
                </Card>
              )}

              {/* الإحصائيات */}
              {statistics && (
                <Card title="📈 الإحصائيات" style={{ marginBottom: '20px' }}>
                  <Row gutter={16}>
                    <Col span={12}>
                      <Statistic
                        title="إجمالي العمليات"
                        value={statistics.transactions.total}
                        valueStyle={{ color: '#1890ff' }}
                      />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title="إجمالي التنبيهات"
                        value={statistics.alerts.total}
                        valueStyle={{ color: statistics.alerts.unacknowledged > 0 ? '#ff4d4f' : '#52c41a' }}
                      />
                    </Col>
                  </Row>
                </Card>
              )}

              {/* Tabs للمحتويات */}
              <Tabs
                activeKey={activeTab}
                onChange={setActiveTab}
                items={[
                  {
                    key: 'details',
                    label: 'معلومات الفرع',
                    children: (
                      <div>
                        <p><strong>الكود:</strong> {selectedBranch?.code}</p>
                        <p><strong>الهاتف:</strong> {selectedBranch?.phone}</p>
                        <p><strong>العنوان:</strong> {selectedBranch?.address}</p>
                        <p><strong>حد التنبيه:</strong> {selectedBranch?.custody_alert_threshold}%</p>
                      </div>
                    ),
                  },
                  {
                    key: 'transactions',
                    label: 'عمليات العهدة',
                    children: (
                      transactions.length > 0 ? (
                        <Table
                          columns={transactionColumns}
                          dataSource={transactions}
                          rowKey="id"
                          pagination={{ pageSize: 5 }}
                          size="small"
                          scroll={{ x: 600 }}
                        />
                      ) : (
                        <p style={{ textAlign: 'center', color: '#999' }}>
                          لا توجد عمليات عهدة
                        </p>
                      )
                    ),
                  },
                  {
                    key: 'alerts',
                    label: 'التنبيهات',
                    children: (
                      alerts.length > 0 ? (
                        <Table
                          columns={alertColumns}
                          dataSource={alerts}
                          rowKey="id"
                          pagination={{ pageSize: 5 }}
                          size="small"
                          scroll={{ x: 700 }}
                        />
                      ) : (
                        <p style={{ textAlign: 'center', color: '#999' }}>
                          لا توجد تنبيهات
                        </p>
                      )
                    ),
                  },
                ]}
              />
            </>
          )}
        </Spin>
      </Drawer>
    </div>
  );
}

export default Branches;
