import React, { useState } from 'react';
import { Button, Card, Row, Col, Table, Tag, Form, Divider, Space, message } from 'antd';
import Modal from './AppModal';
import { PrinterOutlined, PlusOutlined } from '@ant-design/icons';
import JourneyLegForm from './JourneyLegForm';
import dayjs from 'dayjs';
import 'dayjs/locale/ar';

dayjs.locale('ar');

const TripCardPreview = ({ visible, journey, onPrint, onCancel, loading, onAddLeg, legCompanies = [], legRoutes = [], branches = [] }) => {
  const [form] = Form.useForm();
  const [showAddLegForm, setShowAddLegForm] = useState(false);
  const [addingLeg, setAddingLeg] = useState(false);

  if (!journey) return null;

  const handleAddLeg = async (values) => {
    try {
      setAddingLeg(true);
      const saved = await onAddLeg(values);
      if (!saved) return;
      form.resetFields();
      setShowAddLegForm(false);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر إضافة المشوار الفرعي');
    } finally {
      setAddingLeg(false);
    }
  };

  const legColumns = [
    {
      title: '#',
      dataIndex: 'sequence_number',
      key: 'sequence_number',
      width: 50,
      align: 'center',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'الشركة',
      dataIndex: 'company_name',
      key: 'company_name',
      width: 100,
    },
    {
      title: 'خط السير',
      dataIndex: 'route_name',
      key: 'route_name',
      width: 100,
    },
    {
      title: 'من',
      dataIndex: 'from_location',
      key: 'from_location',
      width: 80,
    },
    {
      title: 'إلى',
      dataIndex: 'to_location',
      key: 'to_location',
      width: 80,
    },
    {
      title: 'المسافة (كم)',
      dataIndex: 'distance_km',
      key: 'distance_km',
      align: 'center',
      width: 80,
      render: (text) => <span style={{ fontWeight: 'bold', color: '#1890ff' }}>{text}</span>,
    },
    {
      title: 'العهدة (ج.م)',
      dataIndex: 'advance_amount',
      key: 'advance_amount',
      align: 'center',
      width: 80,
      render: (text) => <span style={{ color: '#ff7a45' }}>{text || 0}</span>,
    },
    {
      title: 'المصاريف (ج.م)',
      dataIndex: 'expenses',
      key: 'expenses',
      align: 'center',
      width: 80,
      render: (text, record) => (
        <span style={{ color: '#ff7a45' }}>
          {(Number(text || 0) - Number(record.scale_expenses || 0)).toFixed(2)}
        </span>
      ),
    },
    {
      title: 'مصاريف الميزان (ج.م)',
      dataIndex: 'scale_expenses',
      key: 'scale_expenses',
      align: 'center',
      width: 120,
      render: (text) => <span style={{ color: '#52c41a' }}>{Number(text || 0).toFixed(2)}</span>,
    },
  ];

  // بيانات الجدول الفارغ (15 صف)
  const emptyRows = Array.from({ length: 15 - (journey.legs?.length || 0) }, (_, i) => ({
    key: `empty-${i}`,
    sequence_number: (journey.legs?.length || 0) + i + 1,
  }));

  const allLegs = [
    ...(journey.legs || []),
    ...emptyRows,
  ];

  return (
    <Modal
      title="🎟️ كارت المشوار - إضافة المشاوير الفرعية"
      open={visible}
      onCancel={onCancel}
      width={1200}
      footer={[
        <Button key="cancel" onClick={onCancel}>
          إغلاق
        </Button>,
        <Button
          key="print"
          type="primary"
          icon={<PrinterOutlined />}
          loading={loading}
          onClick={onPrint}
          style={{ backgroundColor: '#1890ff' }}
        >
          🖨️ طباعة الكارت
        </Button>,
      ]}
      styles={{ body: { maxHeight: '90vh', overflowY: 'auto' } }}
    >
      {/* كارت الرحلة */}
      <Card
        style={{
          border: '1px solid #e2eaf0',
          borderRadius: 8,
          boxShadow: '0 8px 24px rgba(23,43,58,0.1)',
          padding: 0,
          marginBottom: 24,
        }}
        styles={{ body: { padding: 0 } }}
      >
        {/* الرأس */}
        <div
          style={{
            background: 'linear-gradient(120deg, #132c3a 0%, #1d4653 58%, #23635f 100%)',
            color: 'white',
            padding: '20px 24px',
            textAlign: 'center',
            borderRadius: '8px 8px 0 0',
          }}
        >
          <h1 style={{ margin: 0, fontSize: 28, fontWeight: 'bold' }}>
            🚚 كارت المشوار الرقمي
          </h1>
          <p style={{ margin: '8px 0 0 0', fontSize: 16 }}>
            رقم المشوار: <strong>{journey.journey_number}</strong>
          </p>
        </div>

        {/* محتوى الكارت */}
        <div style={{ padding: 24 }}>
          {/* المعلومات الأساسية */}
          <Row gutter={[24, 16]}>
            <Col span={6}>
              <div style={{ background: '#f5f5f5', padding: 12, borderRadius: 6 }}>
                <p style={{ margin: '0 0 4px 0', color: '#667985', fontSize: 11 }}>✨ السواق</p>
                <p style={{ margin: 0, fontSize: 14, fontWeight: 'bold', color: '#23635f' }}>
                  {journey.driver_name}
                </p>
              </div>
            </Col>
            <Col span={6}>
              <div style={{ background: '#f5f5f5', padding: 12, borderRadius: 6 }}>
                <p style={{ margin: '0 0 4px 0', color: '#667985', fontSize: 11 }}>🚕 العربية</p>
                <p style={{ margin: 0, fontSize: 14, fontWeight: 'bold', color: '#23635f' }}>
                  {journey.vehicle_info?.plate_number}
                </p>
              </div>
            </Col>
            <Col span={6}>
              <div style={{ background: '#f5f5f5', padding: 12, borderRadius: 6 }}>
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 11 }}>📅 التاريخ</p>
                <p style={{ margin: 0, fontSize: 14, fontWeight: 'bold' }}>
                  {dayjs(journey.start_date).format('DD/MM/YYYY HH:mm')}
                </p>
              </div>
            </Col>
            <Col span={6}>
              <div style={{ background: '#f5f5f5', padding: 12, borderRadius: 6 }}>
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 11 }}>🏢 الفرع</p>
                <p style={{ margin: 0, fontSize: 14, fontWeight: 'bold' }}>
                  {journey.branch_info?.name || 'غير محدد'}
                </p>
              </div>
            </Col>
          </Row>

          <Divider />

          {/* جدول الرحلات */}
          <div style={{ marginBottom: 16 }}>
            <Space style={{ marginBottom: 12 }}>
              <h3 style={{ margin: 0 }}>📍 المشاوير الفرعية</h3>
              <Tag color="cyan">{journey.legs?.length || 0} مشوار</Tag>
            </Space>
          </div>

          <Table
            dataSource={allLegs}
            columns={legColumns}
            rowKey="key"
            pagination={false}
            size="small"
            bordered
            style={{ marginBottom: 24 }}
            scroll={{ x: 1400 }}
          />

          <Divider />

          {/* إضافة مشوار فرعي */}
          <div style={{ marginBottom: 24 }}>
            {journey.status !== 'on_way' ? (
              <Tag color="default">المشوار مقفول؛ مش هتقدر تضيف مشاوير فرعية</Tag>
            ) : !showAddLegForm ? (
              <Button
                type="primary"
                size="large"
                icon={<PlusOutlined />}
                onClick={() => setShowAddLegForm(true)}
              >
                إضافة مشوار فرعي
              </Button>
            ) : (
              <Card className="journey-leg-form-card" title="إضافة مشوار فرعي">
                <JourneyLegForm
                  key={`${journey.id}-${journey.legs?.length || 0}`}
                  form={form}
                  journey={journey}
                  branches={branches}
                  companies={legCompanies}
                  routes={legRoutes}
                  loading={addingLeg}
                  onFinish={handleAddLeg}
                  onCancel={() => {
                    setShowAddLegForm(false);
                    form.resetFields();
                  }}
                />
              </Card>
            )}
          </div>

          <Divider />

          {/* الملخص النهائي */}
          <h3 style={{ margin: '0 0 16px 0', fontSize: 16, fontWeight: 'bold' }}>
            📊 ملخص الكارت
          </h3>
          <Row gutter={[16, 16]}>
            <Col span={8}>
              <div style={{ background: '#fff7e6', border: '1px solid #ffd591', padding: 12, borderRadius: 6, textAlign: 'center' }}>
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>إجمالي العهدة</p>
                <strong>{Number(journey.total_custody || 0).toFixed(2)} ج.م</strong>
              </div>
            </Col>
            <Col span={8}>
              <div style={{ background: '#fff1f0', border: '1px solid #ffccc7', padding: 12, borderRadius: 6, textAlign: 'center' }}>
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>المصروفات</p>
                <strong>{Number(journey.total_expenses || 0).toFixed(2)} ج.م</strong>
              </div>
            </Col>
            <Col span={8}>
              <div style={{ background: '#f6ffed', border: '1px solid #b7eb8f', padding: 12, borderRadius: 6, textAlign: 'center' }}>
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>المتبقي من العهدة</p>
                <strong>{Number(journey.total_advance_remaining ?? Math.max(0, Number(journey.total_custody || 0) - Number(journey.total_expenses || 0))).toFixed(2)} ج.م</strong>
              </div>
            </Col>
          </Row>
          <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
            <Col span={6}>
              <div
                style={{
                  background: '#e6f7ff',
                  border: '1px solid #91d5ff',
                  padding: 12,
                  borderRadius: 6,
                  textAlign: 'center',
                }}
              >
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>عدد الرحلات</p>
                <p style={{ margin: 0, fontSize: 20, fontWeight: 'bold', color: '#1890ff' }}>
                  {journey.legs?.length || 0}
                </p>
              </div>
            </Col>
            <Col span={6}>
              <div
                style={{
                  background: '#f6ffed',
                  border: '1px solid #b7eb8f',
                  padding: 12,
                  borderRadius: 6,
                  textAlign: 'center',
                }}
              >
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>إجمالي الرواتب</p>
                <p style={{ margin: 0, fontSize: 20, fontWeight: 'bold', color: '#52c41a' }}>
                  {(journey.legs || []).reduce((sum, leg) => sum + (leg.salary || 0), 0)} ج.م
                </p>
              </div>
            </Col>
            <Col span={6}>
              <div
                style={{
                  background: '#fff1f0',
                  border: '1px solid #ffccc7',
                  padding: 12,
                  borderRadius: 6,
                  textAlign: 'center',
                }}
              >
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>إجمالي المسافة</p>
                <p style={{ margin: 0, fontSize: 20, fontWeight: 'bold', color: '#ff4d4f' }}>
                  {(journey.legs || []).reduce((sum, leg) => sum + (leg.distance_km || 0), 0)} كم
                </p>
              </div>
            </Col>
            <Col span={6}>
              <div
                style={{
                  background: '#f9f0ff',
                  border: '1px solid #ebadf9',
                  padding: 12,
                  borderRadius: 6,
                  textAlign: 'center',
                }}
              >
                <p style={{ margin: '0 0 4px 0', color: '#666', fontSize: 12 }}>إجمالي الوقود</p>
                <p style={{ margin: 0, fontSize: 20, fontWeight: 'bold', color: '#722ed1' }}>
                  {Number(journey.total_fuel_cost || 0).toFixed(2)} ج.م
                </p>
              </div>
            </Col>
          </Row>

          <Divider />

          {/* الراتب النهائي */}
          <Row gutter={24}>
            <Col span={12}>
              <div
                style={{
                  background: '#ffd591',
                  border: '2px solid #ff7a45',
                  padding: 16,
                  borderRadius: 8,
                  textAlign: 'center',
                }}
              >
                <p style={{ margin: '0 0 8px 0', color: '#333', fontSize: 12 }}>💰 الراتب النهائي</p>
                <p
                  style={{
                    margin: 0,
                    fontSize: 24,
                    fontWeight: 'bold',
                    color: '#d46b08',
                  }}
                >
                  {(journey.calculated_final_salary ?? journey.final_salary ?? 0)} ج.م
                </p>
              </div>
            </Col>
            <Col span={12}>
              <div
                style={{
                  background: '#95de64',
                  border: '2px solid #52c41a',
                  padding: 16,
                  borderRadius: 8,
                  textAlign: 'center',
                }}
              >
                <p style={{ margin: '0 0 8px 0', color: '#333', fontSize: 12 }}>✅ الحالة</p>
                <Tag
                  color={journey.status === 'on_way' ? 'blue' : 'green'}
                  style={{ fontSize: 14, padding: '8px 16px' }}
                >
                  {journey.status === 'on_way' ? '🚗 قيد التنفيذ' : '✅ مكتملة'}
                </Tag>
              </div>
            </Col>
          </Row>
        </div>

        {/* الفوتر */}
        <div
          style={{
            background: '#f0f0f0',
            padding: '16px 24px',
            textAlign: 'center',
            borderTop: '1px solid #d9d9d9',
            borderRadius: '0 0 8px 8px',
            fontSize: 12,
            color: '#666',
          }}
        >
          <p style={{ margin: 0 }}>
            آخر تحديث: {dayjs().format('DD/MM/YYYY HH:mm')}
          </p>
          <p style={{ margin: '4px 0 0 0' }}>🔒 نموذج رقمي متكامل لتتبع الرحلات</p>
        </div>
      </Card>
    </Modal>
  );
};

export default TripCardPreview;
