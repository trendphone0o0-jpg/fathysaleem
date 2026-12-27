import React, { useCallback, useEffect, useState } from 'react';
import Modal from '../components/AppModal';
import { Button, Card, Form, Input, InputNumber, message, Select, Space, Table, Tag } from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import api, { advanceAPI, branchAPI } from '../services/api';
import dayjs from 'dayjs';

const DriverAdvances = ({ user }) => {
  const isDriver = user?.role === 'driver';
  const canDecide = ['manager', 'staff'].includes(user?.role);
  const [loading, setLoading] = useState(false);
  const [advances, setAdvances] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [branches, setBranches] = useState([]);
  const [modalVisible, setModalVisible] = useState(false);
  const [approvalVisible, setApprovalVisible] = useState(false);
  const [approvalRecord, setApprovalRecord] = useState(null);
  const [form] = Form.useForm();
  const [approvalForm] = Form.useForm();

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [advanceResponse, driverResponse, branchResponse] = await Promise.all([
        advanceAPI.getAdvances(),
        isDriver ? Promise.resolve({ data: [] }) : api.get('/auth/drivers-list/'),
        isDriver ? Promise.resolve({ data: [] }) : branchAPI.getBranches(),
      ]);
      setAdvances(advanceResponse.data.results || advanceResponse.data);
      setDrivers(driverResponse.data.results || driverResponse.data);
      setBranches(branchResponse.data.results || branchResponse.data);
    } catch (error) {
      message.error('تعذر تحميل سجل السلف');
    } finally {
      setLoading(false);
    }
  }, [isDriver]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSubmit = async (values) => {
    try {
      await advanceAPI.createAdvance({
        amount: values.amount,
        reason: values.reason,
        ...(isDriver ? {} : { driver: values.driver, branch: values.branch }),
      });
      message.success(isDriver ? 'تم إرسال طلب السلفة للمراجعة' : 'تم تسجيل السلفة واعتمادها');
      setModalVisible(false);
      form.resetFields();
      await loadData();
    } catch (error) {
      const fieldError = error.response?.data?.branch?.[0] || error.response?.data?.amount?.[0];
      message.error(fieldError || 'تعذر حفظ السلفة');
    }
  };

  const handleDecision = async (record, decision) => {
    try {
      if (decision === 'approved') {
        setApprovalRecord(record);
        approvalForm.resetFields();
        setApprovalVisible(true);
        return;
      }
      await advanceAPI.decideAdvance(record.id, decision);
      message.success(decision === 'approved' ? 'تم اعتماد طلب السلفة' : 'تم رفض طلب السلفة');
      await loadData();
    } catch (error) {
      message.error(error.response?.data?.request_status || 'تعذر معالجة طلب السلفة');
    }
  };

  const confirmApproval = async ({ branch }) => {
    try {
      await advanceAPI.decideAdvance(approvalRecord.id, 'approved', branch);
      message.success('تم اعتماد السلفة وخصمها من عهدة الفرع');
      setApprovalVisible(false);
      setApprovalRecord(null);
      await loadData();
    } catch (error) {
      const fieldError = error.response?.data?.branch?.[0] || error.response?.data?.amount?.[0];
      message.error(fieldError || 'تعذر اعتماد السلفة');
    }
  };

  const columns = [
    { title: 'السائق', dataIndex: 'driver_name', key: 'driver' },
    { title: 'الفرع', dataIndex: 'branch_name', key: 'branch', render: (value) => value || '—' },
    { title: 'المبلغ', dataIndex: 'amount', key: 'amount', render: (amount) => `${amount} ج.م` },
    { title: 'السبب', dataIndex: 'reason', key: 'reason' },
    {
      title: 'التاريخ',
      dataIndex: 'given_at',
      key: 'date',
      render: (date) => dayjs(date).format('YYYY-MM-DD HH:mm'),
    },
    {
      title: 'الحالة',
      dataIndex: 'request_status',
      key: 'status',
      render: (status, record) => (
        <Tag color={status === 'approved' ? 'green' : status === 'rejected' ? 'red' : 'orange'}>
          {record.request_status_display}
        </Tag>
      ),
    },
    ...(canDecide ? [{
      title: 'الإجراء',
      key: 'actions',
      render: (_, record) => record.request_status === 'pending' ? (
        <Space>
          <Button type="primary" size="small" onClick={() => handleDecision(record, 'approved')}>اعتماد</Button>
          <Button danger size="small" onClick={() => handleDecision(record, 'rejected')}>رفض</Button>
        </Space>
      ) : '—',
    }] : []),
  ];

  return (
    <div dir="rtl">
      <Card
        title={isDriver ? 'طلباتي للسلف الطارئة' : 'سلف وعهد السائقين'}
        extra={(
          <Space>
            <Button icon={<ReloadOutlined />} onClick={loadData}>تحديث</Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={() => {
              form.resetFields();
              setModalVisible(true);
            }}>
              {isDriver ? 'طلب سلفة طارئة' : 'تسجيل سلفة'}
            </Button>
          </Space>
        )}
      >
        <Table
          rowKey="id"
          columns={columns}
          dataSource={advances}
          loading={loading}
          pagination={{ pageSize: 10 }}
          locale={{ emptyText: 'لا توجد سلف مسجلة' }}
        />
      </Card>

      <Modal
        title={isDriver ? 'طلب سلفة طارئة' : 'تسجيل سلفة لسائق'}
        open={modalVisible}
        onOk={() => form.submit()}
        onCancel={() => setModalVisible(false)}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          {!isDriver && (
            <Form.Item name="driver" label="السائق" rules={[{ required: true }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={drivers.map((driver) => ({
                  value: driver.id,
                  label: `${driver.first_name || ''} ${driver.last_name || ''} (${driver.username})`,
                }))}
              />
            </Form.Item>
          )}
          {!isDriver && (
            <Form.Item name="branch" label="الفرع الذي سيصرف السلفة" rules={[{ required: true }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={branches.map((branch) => ({
                  value: branch.id,
                  label: `${branch.name} - المتبقي ${branch.remaining_custody} ج.م`,
                }))}
              />
            </Form.Item>
          )}
          <Form.Item name="amount" label="المبلغ" rules={[{ required: true }]}>
            <InputNumber min={1} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="reason" label="السبب" rules={[{ required: true }]}>
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="اعتماد السلفة وخصمها من عهدة الفرع"
        open={approvalVisible}
        onOk={() => approvalForm.submit()}
        onCancel={() => {
          setApprovalVisible(false);
          setApprovalRecord(null);
        }}
      >
        <Form form={approvalForm} layout="vertical" onFinish={confirmApproval}>
          <Form.Item
            name="branch"
            label="الفرع الذي سيصرف السلفة"
            rules={[{ required: true, message: 'اختر الفرع' }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              options={branches.map((branch) => ({
                value: branch.id,
                label: `${branch.name} - المتبقي ${branch.remaining_custody} ج.م`,
              }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default DriverAdvances;
