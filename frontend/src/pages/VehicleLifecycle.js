import React, { useState, useEffect } from 'react';
import Modal from '../components/AppModal';
import {
  Card, Row, Col, Statistic, Empty, Spin, Timeline, Badge, Tooltip, Drawer,
  Button, Form, Select, Input, Space, message, Table, Tag, Popconfirm, Tabs
} from 'antd';
import {
  ArrowRightOutlined, EyeOutlined,
  CarOutlined, UserOutlined
} from '@ant-design/icons';
import dayjs from 'dayjs';
import 'dayjs/locale/ar';
import { authAPI, vehicleAPI } from '../services/api';

dayjs.locale('ar');

const TrailerLinkingPage = () => {
  const [vehicles, setVehicles] = useState([]);
  const [trailers, setTrailers] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const normalizeList = (payload) => Array.isArray(payload) ? payload : (payload?.results || []);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [vehiclesRes, trailersRes, assignmentsRes] = await Promise.all([
        vehicleAPI.getVehicles({ page_size: 100 }),
        vehicleAPI.getTrailers({ page_size: 100 }),
        vehicleAPI.getTrailerAssignments({ page_size: 100 }),
      ]);
      setVehicles(normalizeList(vehiclesRes.data));
      setTrailers(normalizeList(trailersRes.data));
      setAssignments(normalizeList(assignmentsRes.data));
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل بيانات الربط');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const activeAssignments = assignments.filter((item) => item.is_active);
  const availableTrailers = trailers.filter((item) => item.status === 'available');
  const assignedTrailerIds = new Set(activeAssignments.map((item) => item.trailer));

  const openAssignModal = (vehicle = null) => {
    form.resetFields();
    form.setFieldsValue(vehicle ? { vehicle: vehicle.id } : {});
    setModalVisible(true);
  };

  const submitAssignment = async (values) => {
    try {
      await vehicleAPI.createTrailerAssignment(values);
      message.success('تم ربط المقطورة بالسيارة بنجاح');
      setModalVisible(false);
      form.resetFields();
      await fetchData();
    } catch (error) {
      const data = error.response?.data;
      message.error(typeof data === 'string' ? data : data?.detail || data?.vehicle?.[0] || data?.trailer?.[0] || 'تعذر ربط المقطورة');
    }
  };

  const releaseAssignment = async (assignment) => {
    try {
      await vehicleAPI.releaseTrailerAssignment(assignment.id);
      message.success('تم فك الربط بنجاح');
      await fetchData();
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر فك الربط');
    }
  };

  const vehicleColumns = [
    { title: 'السيارة', dataIndex: 'plate_number', key: 'plate_number', render: (value) => <strong>{value}</strong> },
    { title: 'الفرع', dataIndex: 'branch_name', key: 'branch_name' },
    { title: 'الحالة', dataIndex: 'status_display', key: 'status', render: (value) => <Tag>{value}</Tag> },
    {
      title: 'المقطورة المرتبط بها',
      key: 'trailer',
      render: (_, vehicle) => {
        const assignment = activeAssignments.find((item) => item.vehicle === vehicle.id);
        return assignment ? <Tag color="blue">{assignment.trailer_plate}</Tag> : <Tag>غير مربوطة</Tag>;
      },
    },
    {
      title: 'الإجراء',
      key: 'action',
      render: (_, vehicle) => {
        const assignment = activeAssignments.find((item) => item.vehicle === vehicle.id);
        return assignment ? (
          <Popconfirm title="هل تريد فك الربط؟" okText="فك الربط" cancelText="إلغاء" onConfirm={() => releaseAssignment(assignment)}>
            <Button danger size="small">فك الربط</Button>
          </Popconfirm>
        ) : (
          <Button type="primary" size="small" onClick={() => openAssignModal(vehicle)} disabled={availableTrailers.length === 0}>ربط مقطورة</Button>
        );
      },
    },
  ];

  const assignmentColumns = [
    { title: 'السيارة', dataIndex: 'vehicle_plate', key: 'vehicle_plate' },
    { title: 'المقطورة', dataIndex: 'trailer_plate', key: 'trailer_plate' },
    { title: 'الحالة', key: 'is_active', render: (_, item) => <Tag color={item.is_active ? 'green' : 'default'}>{item.is_active ? 'نشط' : 'منتهي'}</Tag> },
    { title: 'تاريخ الربط', dataIndex: 'assigned_at', key: 'assigned_at', render: (value) => value ? dayjs(value).format('YYYY-MM-DD HH:mm') : '—' },
    { title: 'تاريخ الفك', dataIndex: 'released_at', key: 'released_at', render: (value) => value ? dayjs(value).format('YYYY-MM-DD HH:mm') : '—' },
    { title: 'الملاحظات', dataIndex: 'notes', key: 'notes', render: (value) => value || '—' },
  ];

  return (
    <div style={{ padding: '20px' }}>
      <div className="page-header" style={{ marginBottom: 20 }}>
        <div>
          <h1 style={{ marginBottom: 4 }}>ربط السيارة بالمقطورة</h1>
          <span style={{ color: '#64748b' }}>تخصيص مقطورة واحدة للسيارة وإدارة حالة الربط وسجله</span>
        </div>
        <Button type="primary" onClick={() => openAssignModal()} disabled={vehicles.length === 0 || availableTrailers.length === 0}>ربط جديد</Button>
      </div>

      <Row gutter={[16, 16]} style={{ marginBottom: 20 }}>
        <Col xs={24} sm={8}><Card><Statistic title="السيارات" value={vehicles.length} /></Card></Col>
        <Col xs={24} sm={8}><Card><Statistic title="المقطورات المتاحة" value={availableTrailers.length} /></Card></Col>
        <Col xs={24} sm={8}><Card><Statistic title="الروابط النشطة" value={activeAssignments.length} /></Card></Col>
      </Row>

      <Tabs
        items={[
          { key: 'vehicles', label: 'ربط السيارات والمقطورات', children: <Table columns={vehicleColumns} dataSource={vehicles} rowKey="id" loading={loading} pagination={{ pageSize: 10 }} /> },
          { key: 'history', label: 'سجل الربط والفك', children: <Table columns={assignmentColumns} dataSource={assignments} rowKey="id" loading={loading} pagination={{ pageSize: 10 }} /> },
        ]}
      />

      <Modal title="ربط مقطورة بسيارة" open={modalVisible} onCancel={() => setModalVisible(false)} onOk={() => form.submit()} width={520}>
        <Form form={form} layout="vertical" onFinish={submitAssignment}>
          <Form.Item name="vehicle" label="السيارة" rules={[{ required: true, message: 'اختر السيارة' }]}>
            <Select showSearch optionFilterProp="label" placeholder="اختر السيارة" options={vehicles
              .filter((vehicle) => !activeAssignments.some((item) => item.vehicle === vehicle.id))
              .map((vehicle) => ({ value: vehicle.id, label: `${vehicle.plate_number} - ${vehicle.branch_name || 'بدون فرع'}` }))} />
          </Form.Item>
          <Form.Item name="trailer" label="المقطورة" rules={[{ required: true, message: 'اختر المقطورة' }]}>
            <Select showSearch optionFilterProp="label" placeholder="اختر مقطورة متاحة" options={availableTrailers
              .filter((trailer) => !assignedTrailerIds.has(trailer.id))
              .map((trailer) => ({ value: trailer.id, label: `${trailer.plate_number} - ${trailer.trailer_type || ''}` }))} />
          </Form.Item>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea rows={3} placeholder="ملاحظات اختيارية للربط" /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const VehicleLifecycle = () => {
  const [vehicles, setVehicles] = useState({});
  const [statistics, setStatistics] = useState({});
  const [loading, setLoading] = useState(true);
  const [moveModalVisible, setMoveModalVisible] = useState(false);
  const [selectedVehicle, setSelectedVehicle] = useState(null);
  const [users, setUsers] = useState([]);
  const [detailsDrawerVisible, setDetailsDrawerVisible] = useState(false);
  const [vehicleTimeline, setVehicleTimeline] = useState([]);
  const [form] = Form.useForm();

  const STATUS_COLORS = {
    maintenance: { bg: '#fff1f0', border: '#ffccc7', color: '#cf1322', icon: '🔧' },
    pending_license: { bg: '#fffbe6', border: '#ffe58f', color: '#ad6800', icon: '📜' },
    ready: { bg: '#f6ffed', border: '#b7eb8f', color: '#389e0d', icon: '✅' },
    active: { bg: '#e6f7ff', border: '#91d5ff', color: '#0050b3', icon: '🚗' },
    retired: { bg: '#f5f5f5', border: '#d9d9d9', color: '#595959', icon: '🛑' },
  };

  const STATUS_LABEL = {
    maintenance: 'قيد الصيانة',
    pending_license: 'انتظار الترخيص',
    ready: 'مرخصة وجاهزة',
    active: 'نشطة في الخدمة',
    retired: 'خارج الخدمة',
  };

  const STATUS_ORDER = ['maintenance', 'pending_license', 'ready', 'active', 'retired'];

  useEffect(() => {
    fetchData();
    fetchUsers();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [vehiclesRes, statsRes] = await Promise.all([
        vehicleAPI.getVehiclesLifecycle(),
        vehicleAPI.getVehicleLifecycleStats(),
      ]);

      setVehicles(vehiclesRes.data);
      setStatistics(statsRes.data);
    } catch (error) {
      console.error('خطأ في جلب البيانات:', error);
      message.error('فشل تحميل البيانات');
    } finally {
      setLoading(false);
    }
  };

  const fetchUsers = async () => {
    try {
      const response = await authAPI.getUsers();
      setUsers(Array.isArray(response.data) ? response.data : (response.data.results || response.data));
    } catch (error) {
      console.error('خطأ في جلب المستخدمين:', error);
    }
  };

  const fetchVehicleTimeline = async (vehicleId) => {
    try {
      const response = await vehicleAPI.getVehicleLifecycleTimeline(vehicleId);
      setVehicleTimeline(Array.isArray(response.data) ? response.data : (response.data.results || response.data));
    } catch (error) {
      console.error('خطأ في جلب سجل الحركات:', error);
    }
  };

  const handleMoveVehicle = (vehicle) => {
    setSelectedVehicle(vehicle);
    setMoveModalVisible(true);
    form.resetFields();
  };

  const handleViewDetails = async (vehicle) => {
    setSelectedVehicle(vehicle);
    await fetchVehicleTimeline(vehicle.id);
    setDetailsDrawerVisible(true);
  };

  const onMoveSubmit = async (values) => {
    try {
      await vehicleAPI.moveVehicleLifecycle(selectedVehicle.id, {
        status: values.newStatus,
        notes: values.notes,
        responsible_person: values.responsible_person,
      });

      Modal.success({
        title: 'نجح',
        content: 'تم نقل المركبة بنجاح',
        onOk: () => {
          setMoveModalVisible(false);
          fetchData();
        },
      });
    } catch (error) {
      Modal.error({
        title: 'خطأ',
        content: error.response?.data?.error || 'حدث خطأ أثناء نقل المركبة',
      });
    }
  };

  const getNextStatuses = (currentStatus) => {
    const currentIndex = STATUS_ORDER.indexOf(currentStatus);
    return STATUS_ORDER.slice(currentIndex + 1);
  };

  const StatCard = ({ vehicle }) => {
    const statusInfo = STATUS_COLORS[vehicle.status];

    return (
      <Card
        style={{
          backgroundColor: statusInfo.bg,
          borderLeft: `4px solid ${statusInfo.color}`,
          marginBottom: '12px',
          cursor: 'pointer',
          transition: 'all 0.3s',
        }}
        hoverable
        styles={{ body: { padding: '12px' } }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ fontSize: '16px', fontWeight: 'bold', marginBottom: '4px' }}>
              {statusInfo.icon} {vehicle.plate_number}
            </div>
            <div style={{ fontSize: '12px', color: '#666' }}>
              {vehicle.make} {vehicle.model} ({vehicle.year})
            </div>
            <div style={{ fontSize: '11px', marginTop: '4px', color: '#999' }}>
              📍 {vehicle.branch_name}
            </div>
            {vehicle.responsible_person_name && (
              <div style={{ fontSize: '11px', color: '#666', marginTop: '2px' }}>
                👤 {vehicle.responsible_person_name}
              </div>
            )}
          </div>
          <Space direction="vertical" size="small">
            <Tooltip title="عرض التفاصيل">
              <Button
                type="text"
                size="small"
                icon={<EyeOutlined />}
                onClick={() => handleViewDetails(vehicle)}
              />
            </Tooltip>
            <Tooltip title="نقل المركبة">
              <Button
                type="text"
                size="small"
                icon={<ArrowRightOutlined />}
                onClick={() => handleMoveVehicle(vehicle)}
              />
            </Tooltip>
          </Space>
        </div>
      </Card>
    );
  };

  const KanbanColumn = ({ status, count }) => {
    const statusInfo = STATUS_COLORS[status];
    const columnVehicles = vehicles[status] || [];

    return (
      <Card
        title={
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>{statusInfo.icon} {STATUS_LABEL[status]}</span>
            <Badge count={count} showZero style={{ backgroundColor: statusInfo.color }} />
          </div>
        }
        style={{
          backgroundColor: statusInfo.bg,
          border: `2px solid ${statusInfo.color}`,
          minHeight: '600px',
        }}
        styles={{ body: { padding: '12px' } }}
      >
        {columnVehicles.length === 0 ? (
          <Empty description="لا توجد مركبات" />
        ) : (
          <div>
            {columnVehicles.map((vehicle) => (
              <StatCard key={vehicle.id} vehicle={vehicle} />
            ))}
          </div>
        )}
      </Card>
    );
  };

  if (loading) return <Spin size="large" style={{ display: 'flex', justifyContent: 'center', marginTop: '50px' }} />;

  return (
    <div style={{ padding: '20px' }}>
      {/* Page Header */}
      <div style={{ marginBottom: '24px' }}>
        <h1 style={{ marginBottom: '8px' }}>🔄 دورة حياة المركبات</h1>
        <p style={{ color: '#666', marginBottom: '20px' }}>
          تتبع حركة المركبات من الصيانة حتى الخدمة النشطة
        </p>

        {/* Statistics Cards */}
        <Row gutter={[16, 16]}>
          <Col xs={12} sm={6} lg={4}>
            <Card>
              <Statistic
                title="إجمالي المركبات"
                value={statistics.total || 0}
                prefix={<CarOutlined />}
                valueStyle={{ color: '#1890ff' }}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6} lg={4}>
            <Card>
              <Statistic
                title="قيد الصيانة"
                value={statistics.maintenance || 0}
                prefix="🔧"
                valueStyle={{ color: '#cf1322' }}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6} lg={4}>
            <Card>
              <Statistic
                title="انتظار الترخيص"
                value={statistics.pending_license || 0}
                prefix="📜"
                valueStyle={{ color: '#ad6800' }}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6} lg={4}>
            <Card>
              <Statistic
                title="مرخصة وجاهزة"
                value={statistics.ready || 0}
                prefix="✅"
                valueStyle={{ color: '#389e0d' }}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6} lg={4}>
            <Card>
              <Statistic
                title="نشطة"
                value={statistics.active || 0}
                prefix="🚗"
                valueStyle={{ color: '#0050b3' }}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6} lg={4}>
            <Card>
              <Statistic
                title="خارج الخدمة"
                value={statistics.retired || 0}
                prefix="🛑"
                valueStyle={{ color: '#595959' }}
              />
            </Card>
          </Col>
        </Row>
      </div>

      {/* Kanban Board */}
      <div style={{ marginTop: '24px' }}>
        <h2 style={{ marginBottom: '16px' }}>📊 لوحة كانبان</h2>
        <Row gutter={[16, 16]}>
          {STATUS_ORDER.map((status) => (
            <Col xs={24} sm={24} md={12} lg={4.8} key={status}>
              <KanbanColumn status={status} count={statistics[status] || 0} />
            </Col>
          ))}
        </Row>
      </div>

      {/* Move Vehicle Modal */}
      <Modal
        title={`نقل المركبة: ${selectedVehicle?.plate_number}`}
        open={moveModalVisible}
        onCancel={() => setMoveModalVisible(false)}
        footer={null}
        width={500}
      >
        <Form form={form} layout="vertical" onFinish={onMoveSubmit}>
          <Form.Item
            label="الحالة الجديدة"
            name="newStatus"
            rules={[{ required: true, message: 'يرجى اختيار الحالة الجديدة' }]}
          >
            <Select placeholder="اختر الحالة الجديدة">
              {getNextStatuses(selectedVehicle?.status).map((status) => (
                <Select.Option key={status} value={status}>
                  {STATUS_LABEL[status]}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item
            label="المسؤول"
            name="responsible_person"
          >
            <Select placeholder="اختر المسؤول (اختياري)">
              {users.map((user) => (
                <Select.Option key={user.id} value={user.id}>
                  {user.username} {user.first_name && `(${user.first_name})`}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item
            label="ملاحظات"
            name="notes"
          >
            <Input.TextArea placeholder="أضف ملاحظات عن هذا النقل" rows={3} />
          </Form.Item>

          <Form.Item>
            <Button type="primary" htmlType="submit" block>
              نقل المركبة
            </Button>
          </Form.Item>
        </Form>
      </Modal>

      {/* Vehicle Details Drawer */}
      <Drawer
        title={`تفاصيل المركبة: ${selectedVehicle?.plate_number}`}
        onClose={() => setDetailsDrawerVisible(false)}
        open={detailsDrawerVisible}
        width={500}
      >
        {selectedVehicle && (
          <div>
            <Card style={{ marginBottom: '16px' }}>
              <Row gutter={[16, 16]}>
                <Col span={24}>
                  <div style={{ fontSize: '14px' }}>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>رقم اللوحة:</strong> {selectedVehicle.plate_number}
                    </div>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>المصنع:</strong> {selectedVehicle.make}
                    </div>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>الموديل:</strong> {selectedVehicle.model}
                    </div>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>سنة الصنع:</strong> {selectedVehicle.year}
                    </div>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>النوع:</strong> {selectedVehicle.vehicle_type}
                    </div>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>الفرع:</strong> {selectedVehicle.branch_name}
                    </div>
                    <div style={{ marginBottom: '8px' }}>
                      <strong>الحالة:</strong> {STATUS_LABEL[selectedVehicle.status]}
                    </div>
                    {selectedVehicle.responsible_person_name && (
                      <div style={{ marginBottom: '8px' }}>
                        <strong>المسؤول:</strong> {selectedVehicle.responsible_person_name}
                      </div>
                    )}
                    <div style={{ marginBottom: '8px' }}>
                      <strong>تم الإنشاء:</strong> {dayjs(selectedVehicle.created_at).format('YYYY-MM-DD')}
                    </div>
                  </div>
                </Col>
              </Row>
            </Card>

            <Card title="سجل الحركات" style={{ marginBottom: '16px' }}>
              {vehicleTimeline.length === 0 ? (
                <Empty description="لا توجد حركات سابقة" />
              ) : (
                <Timeline>
                  {vehicleTimeline.map((item) => (
                    <Timeline.Item key={item.id}>
                      <p>
                        <strong>{item.from_status}</strong> ➜ <strong>{item.to_status}</strong>
                      </p>
                      <p style={{ fontSize: '12px', color: '#666' }}>
                        بواسطة: {item.changed_by_name}
                      </p>
                      <p style={{ fontSize: '12px', color: '#999' }}>
                        التاريخ: {dayjs(item.changed_at).format('YYYY-MM-DD HH:mm')}
                      </p>
                      {item.notes && (
                        <p style={{ fontSize: '12px', color: '#666', marginTop: '4px' }}>
                          ملاحظات: {item.notes}
                        </p>
                      )}
                    </Timeline.Item>
                  ))}
                </Timeline>
              )}
            </Card>
          </div>
        )}
      </Drawer>
    </div>
  );
};

export default TrailerLinkingPage;
