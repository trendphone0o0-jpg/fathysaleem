import React, { useState, useCallback } from 'react';
import {
  Form,
  Input,
  InputNumber,
  Select,
  DatePicker,
  Card,
  Row,
  Col,
  Statistic,
  Button,
  Space,
  Tag,
  Table,
  Empty,
  message,
  Tabs,
  Divider,
  Image,
  Alert,
} from 'antd';
import Modal from './AppModal';
import {
  EditOutlined,
  SaveOutlined,
  CloseOutlined,
  ToolOutlined,
} from '@ant-design/icons';
import { vehicleAPI, branchAPI, settingsAPI, maintenanceAPI, fetchAllPages } from '../services/api';
import moment from 'moment';

const VehicleCard = ({ vehicle, visible, onClose, onVehicleUpdated }) => {
  const [form] = Form.useForm();
  const [editMode, setEditMode] = useState(false);
  const [activeTab, setActiveTab] = useState('basic');
  const [loading, setLoading] = useState(false);
  const [branches, setBranches] = useState([]);
  const [oilTypes, setOilTypes] = useState([]);
  const [vehicleData, setVehicleData] = useState(vehicle);
  const [maintenanceHistory, setMaintenanceHistory] = useState(null);
  const [maintenanceLoading, setMaintenanceLoading] = useState(false);
  const [vehicle360, setVehicle360] = useState(null);
  const [vehicle360Loading, setVehicle360Loading] = useState(false);
  const [vehicleImage, setVehicleImage] = useState(null);
  const [oilTopUps, setOilTopUps] = useState([]);
  const [oilLevels, setOilLevels] = useState([]);
  const [oilConsumption, setOilConsumption] = useState([]);
  const [oilRecordsLoading, setOilRecordsLoading] = useState(false);
  const [oilTopUpModalVisible, setOilTopUpModalVisible] = useState(false);
  const [oilTopUpSaving, setOilTopUpSaving] = useState(false);
  const [oilTopUpForm] = Form.useForm();

  const fetchOilRecords = useCallback(async () => {
    if (!vehicle?.id) return;
    setOilRecordsLoading(true);
    try {
      const [topUps, levels, consumption] = await Promise.all([
        fetchAllPages((params) => settingsAPI.getOilTopUps(params), { vehicle: vehicle.id }),
        fetchAllPages((params) => settingsAPI.getVehicleOilLevels(params), { vehicle_id: vehicle.id }),
        maintenanceAPI.getOilConsumption({ vehicle: vehicle.id }),
      ]);
      setOilTopUps(topUps);
      setOilLevels(levels);
      setOilConsumption(consumption.data);
    } finally {
      setOilRecordsLoading(false);
    }
  }, [vehicle?.id]);

  React.useEffect(() => {
    if (vehicle) {
      setVehicleData(vehicle);
      setEditMode(false);
      setActiveTab('basic');
      setVehicleImage(null);
      form.setFieldsValue(vehicle);
    }
  }, [vehicle, form]);

  const fetchBranches = useCallback(async () => {
    try {
      const response = await branchAPI.getBranches();
      setBranches(response.data.results || response.data);
    } catch (error) {
      console.error('Error fetching branches:', error);
    }
  }, []);

  const fetchOilTypes = useCallback(async () => {
    try {
      const response = await settingsAPI.getOilTypes();
      setOilTypes(response.data.results || response.data);
    } catch (error) {
      console.error('Error fetching oil types:', error);
    }
  }, []);

  React.useEffect(() => {
    if (visible) {
      fetchBranches();
      fetchOilTypes();
      setMaintenanceLoading(true);
      maintenanceAPI.getVehicleHistory(vehicle?.id)
        .then((response) => setMaintenanceHistory(response.data))
        .catch((error) => console.error('Error fetching maintenance history:', error))
        .finally(() => setMaintenanceLoading(false));
      setVehicle360Loading(true);
      vehicleAPI.getVehicle360(vehicle?.id)
        .then((response) => setVehicle360(response.data))
        .catch((error) => console.error('Error fetching vehicle 360:', error))
        .finally(() => setVehicle360Loading(false));
      fetchOilRecords().catch((error) => {
        console.error('Error fetching oil records:', error);
        message.error(error.response?.data?.detail || 'تعذر تحميل سجل الزيت');
      });
    }
  }, [visible, vehicle?.id, fetchBranches, fetchOilTypes, fetchOilRecords]);

  const handleOilTopUp = useCallback(async (values) => {
    setOilTopUpSaving(true);
    try {
      await settingsAPI.createOilTopUp({
        ...values,
        vehicle: vehicleData.id,
        liters: Number(values.liters),
        cost: Number(values.cost || 0),
        odometer_at_refill: Number(values.odometer_at_refill),
        refill_date: values.refill_date.toISOString(),
      });
      message.success('تم تسجيل تزويد الزيت وأرشفته');
      setOilTopUpModalVisible(false);
      oilTopUpForm.resetFields();
      await fetchOilRecords();
    } catch (error) {
      const data = error.response?.data || {};
      const detail = Object.entries(data)
        .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join('، ') : value}`)
        .join(' | ');
      message.error(detail || 'تعذر تسجيل تزويد الزيت');
    } finally {
      setOilTopUpSaving(false);
    }
  }, [vehicleData?.id, oilTopUpForm, fetchOilRecords]);

  const handleSaveChanges = useCallback(async (values) => {
    setLoading(true);
    try {
      // Ensure current_mileage is a number
      const dataToSend = {
        ...values,
        current_mileage: Number(values.current_mileage),
        branch: Number(values.branch),
      };
      if (vehicleImage) dataToSend.image = vehicleImage;
      const response = await vehicleAPI.updateVehicle(vehicleData.id, dataToSend);
      message.success('تم حفظ التغييرات بنجاح');
      setVehicleData(response.data);
      setVehicleImage(null);
      setEditMode(false);
      form.setFieldsValue(response.data);
      if (onVehicleUpdated) {
        onVehicleUpdated(response.data);
      }
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في حفظ التغييرات';
      message.error(errorMsg);
      console.error('Error saving changes:', error);
    } finally {
      setLoading(false);
    }
  }, [vehicleData, vehicleImage, form, onVehicleUpdated]);

  const handleUpdateStatus = useCallback(async (newStatus) => {
    try {
      await vehicleAPI.updateVehicleStatus(vehicleData.id, newStatus);
      message.success('تم تحديث الحالة بنجاح');
      const updatedVehicle = { ...vehicleData, status: newStatus };
      setVehicleData(updatedVehicle);
      if (onVehicleUpdated) {
        onVehicleUpdated(updatedVehicle);
      }
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في تحديث الحالة';
      message.error(errorMsg);
    }
  }, [vehicleData, onVehicleUpdated]);

  const getStatusColor = (status) => {
    const statusMap = {
      in_garage: 'green',
      in_journey: 'orange',
      in_maintenance: 'red',
      broken: 'default',
    };
    return statusMap[status] || 'default';
  };

  const getStatusText = (status) => {
    const statusMap = {
      in_garage: 'في الجراج',
      in_journey: 'في مشوار',
      in_maintenance: 'في الصيانة',
      broken: 'معطلة',
    };
    return statusMap[status] || status;
  };

  if (!vehicleData) return null;

  return (
    <Modal
      title={`كارت العربية: ${vehicleData.plate_number}`}
      open={visible}
      onCancel={() => {
        setEditMode(false);
        setVehicleImage(null);
        onClose();
      }}
      width={1000}
      footer={null}
      maskClosable={false}
      keyboard={false}
      styles={{ body: { maxHeight: '80vh', overflowY: 'auto' } }}
    >
      <Tabs activeKey={activeTab} onChange={(key) => setActiveTab(key)}>
        {/* Tab 1: معلومات أساسية */}
        <Tabs.TabPane tab="📌 المعلومات الأساسية" key="basic">
          <Card>
            {vehicleData.image && (
              <div style={{ textAlign: 'center', marginBottom: 16 }}>
                <Image src={vehicleData.image} alt={`المركبة ${vehicleData.plate_number}`} width={260} />
              </div>
            )}
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={12}>
                <Statistic
                  title="رقم اللوحة"
                  value={vehicleData.plate_number}
                  valueStyle={{ color: '#1890ff', fontSize: '18px' }}
                />
              </Col>
              <Col xs={24} sm={12}>
                <Statistic
                  title="الحالة الحالية"
                  value={getStatusText(vehicleData.status)}
                  valueStyle={{
                    color:
                      vehicleData.status === 'in_garage'
                        ? '#52c41a'
                        : vehicleData.status === 'in_journey'
                        ? '#fa8c16'
                        : '#f5222d',
                  }}
                />
              </Col>
            </Row>
            <Divider />
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={12}>
                <strong>نوع العربية:</strong> {vehicleData.vehicle_type}
              </Col>
              <Col xs={24} sm={12}>
                <strong>الماركة:</strong> {vehicleData.make}
              </Col>
            </Row>
            <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
              <Col xs={24} sm={12}>
                <strong>الموديل:</strong> {vehicleData.model}
              </Col>
              <Col xs={24} sm={12}>
                <strong>سنة الصنع:</strong> {vehicleData.year}
              </Col>
            </Row>
            <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
              <Col xs={24} sm={12}>
                <strong>الفرع:</strong> {vehicleData.branch_name}
              </Col>
              <Col xs={24} sm={12}>
                <strong>حالة السيارة:</strong>
                <Tag style={{ marginLeft: 8 }} color={
                  vehicleData.condition_status === 'excellent' ? 'green' :
                  vehicleData.condition_status === 'good' ? 'blue' :
                  vehicleData.condition_status === 'fair' ? 'orange' : 'red'
                }>
                  {vehicleData.condition_status_display || vehicleData.condition_status}
                </Tag>
              </Col>
            </Row>
            <Divider />
            <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
              <Col xs={24}>
                <strong>الحالة التشغيلية:</strong>
                <Tag
                  color={getStatusColor(vehicleData.status)}
                  style={{ marginLeft: 8, marginTop: 8, display: 'inline-flex' }}
                >
                  {getStatusText(vehicleData.status)}
                </Tag>
                <div style={{ color: '#64748b', marginTop: 8, fontSize: 12 }}>
                  حالة العربية بتتحدث من العمليات التشغيلية، وإنهاء الصيانة بيتم من صفحة الصيانة.
                </div>
              </Col>
            </Row>
          </Card>
        </Tabs.TabPane>

        <Tabs.TabPane tab="🧭 الصورة الكاملة" key="overview">
          {vehicle360Loading ? (
            <Card loading />
          ) : (
            <>
              <Row gutter={[16, 16]}>
                <Col xs={24} sm={8}>
                  <Card><Statistic title="الجولات" value={vehicle360?.operations?.journeys_count || 0} /></Card>
                </Col>
                <Col xs={24} sm={8}>
                  <Card><Statistic title="تكلفة الصيانة" value={vehicle360?.maintenance?.total_cost || 0} suffix="ج.م" /></Card>
                </Col>
                <Col xs={24} sm={8}>
                  <Card><Statistic title="مخالفات غير مدفوعة" value={vehicle360?.traffic?.unpaid_amount || 0} suffix="ج.م" /></Card>
                </Col>
              </Row>
              <Card title="الصيانة" style={{ marginTop: 16 }}>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={vehicle360?.maintenance?.records || []}
                  columns={[
                    { title: 'النوع', dataIndex: 'type_display', key: 'type' },
                    { title: 'الحالة', dataIndex: 'status_display', key: 'status' },
                    { title: 'التكلفة', dataIndex: 'total_cost', key: 'cost', render: (value) => `${value || 0} ج.م` },
                    { title: 'التاريخ', dataIndex: 'start_date', key: 'date' },
                  ]}
                  locale={{ emptyText: 'لا توجد سجلات صيانة' }}
                />
              </Card>
              <Card title="المرور والمخالفات" style={{ marginTop: 16 }}>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={vehicle360?.traffic?.violations || []}
                  columns={[
                    { title: 'رقم المخالفة', dataIndex: 'violation_number', key: 'number' },
                    { title: 'النوع', dataIndex: 'violation_type_display', key: 'type' },
                    { title: 'المبلغ', dataIndex: 'amount', key: 'amount', render: (value) => `${value || 0} ج.م` },
                    { title: 'المسؤول', dataIndex: 'responsibility_display', key: 'responsibility' },
                    { title: 'الحالة', dataIndex: 'status_display', key: 'status' },
                  ]}
                  locale={{ emptyText: 'لا توجد مخالفات' }}
                />
              </Card>
              <Card title="الوثائق والامتثال" style={{ marginTop: 16 }}>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={[
                    ...(vehicle360?.traffic?.documents || []),
                    ...(vehicle360?.documents || []),
                    ...(vehicle360?.compliance || []),
                  ]}
                  columns={[
                    { title: 'العنوان', key: 'title', render: (_, item) => item.title || item.document_type_display || item.requirement_code },
                    { title: 'النوع', key: 'type', render: (_, item) => item.document_type_display || item.status_display || 'وثيقة' },
                    { title: 'التاريخ', key: 'date', render: (_, item) => item.expires_at || item.expiry_date || item.due_date || '—' },
                  ]}
                  locale={{ emptyText: 'لا توجد وثائق أو التزامات' }}
                />
              </Card>
              <Card title="التاريخ" style={{ marginTop: 16 }}>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={vehicle360?.timeline || []}
                  columns={[
                    { title: 'التاريخ', dataIndex: 'occurred_at', key: 'date' },
                    { title: 'الحدث', dataIndex: 'title', key: 'title' },
                    { title: 'التفاصيل', dataIndex: 'description', key: 'description' },
                  ]}
                  locale={{ emptyText: 'لا توجد أحداث مسجلة' }}
                />
              </Card>
            </>
          )}
        </Tabs.TabPane>

        <Tabs.TabPane tab="🛢️ سجل الزيت" key="oil">
          <Card
            title="مستوى الزيت الحالي"
            loading={oilRecordsLoading}
            extra={(
              <Button
                type="primary"
                onClick={() => {
                  oilTopUpForm.setFieldsValue({
                    refill_date: moment(),
                    odometer_at_refill: vehicleData.current_mileage || 0,
                    oil_type: vehicleData.oil_type || oilTypes[0]?.id,
                  });
                  setOilTopUpModalVisible(true);
                }}
              >
                تسجيل تزويد زيت
              </Button>
            )}
          >
            {oilLevels.length ? (
              <Row gutter={[16, 16]}>
                {oilLevels.map((level) => (
                  <Col xs={24} md={12} key={level.id}>
                    <Card size="small">
                      <Statistic
                        title={`${level.oil_type_emoji || ''} ${level.oil_type_name}`}
                        value={Number(level.estimated_remaining_liters || 0)}
                        precision={2}
                        suffix="لتر متوقع متبقٍ"
                        valueStyle={{ color: level.is_critical ? '#cf1322' : level.is_below_warning ? '#fa8c16' : undefined }}
                      />
                      <div style={{ marginTop: 8, color: '#64748b' }}>
                        المسافة منذ آخر تزويد: {Number(level.distance_since_last_refill || 0).toLocaleString('ar-EG')} كم
                        {' — '}
                        الاستهلاك المتوقع: {Number(level.estimated_consumed_liters || 0).toFixed(2)} لتر
                      </div>
                    </Card>
                  </Col>
                ))}
              </Row>
            ) : <Empty description="لا توجد مستويات زيت مسجلة لهذه المركبة" />}
          </Card>

          <Card title="مقارنة الاستهلاك المسجل بالمعدل المتوقع" style={{ marginTop: 16 }}>
            <Alert
              type="info"
              showIcon
              message="الاستهلاك المسجل يُقدّر من كميات التزويد بين تغييري زيت متتاليين؛ دقته تعتمد على تسجيل كل تزويد وقراءة العداد."
              style={{ marginBottom: 12 }}
            />
            <Table
              size="small"
              rowKey={(record) => `${record.oil_type_id}-${record.from_odometer}-${record.to_odometer}`}
              dataSource={oilConsumption}
              loading={oilRecordsLoading}
              pagination={{ pageSize: 5 }}
              locale={{ emptyText: 'يلزم تسجيل تغييري زيت متتاليين وقراءات عداد لحساب المقارنة' }}
              columns={[
                { title: 'نوع الزيت', dataIndex: 'oil_type_name', key: 'oil_type_name' },
                { title: 'المسافة', dataIndex: 'distance_km', key: 'distance_km', render: (value) => `${Number(value).toLocaleString('ar-EG')} كم` },
                { title: 'عدد التزويدات', dataIndex: 'recorded_top_up_count', key: 'recorded_top_up_count' },
                { title: 'المسجل (لتر)', dataIndex: 'recorded_top_up_liters', key: 'recorded_top_up_liters', render: (value) => Number(value || 0).toFixed(2) },
                { title: 'المتوقع (لتر)', dataIndex: 'expected_consumption_liters', key: 'expected_consumption_liters', render: (value) => Number(value || 0).toFixed(2) },
                {
                  title: 'الفرق (لتر)',
                  dataIndex: 'variance_liters',
                  key: 'variance_liters',
                  render: (value) => <strong style={{ color: Number(value) > 0 ? '#cf1322' : '#3f8600' }}>{Number(value || 0).toFixed(2)}</strong>,
                },
              ]}
            />
          </Card>

          <Card title="أرشيف تغييرات الزيت" style={{ marginTop: 16 }}>
            <Table
              size="small"
              rowKey="id"
              dataSource={maintenanceHistory?.oil_changes || []}
              loading={maintenanceLoading}
              pagination={{ pageSize: 5 }}
              locale={{ emptyText: 'لا توجد تغييرات زيت مسجلة' }}
              columns={[
                { title: 'نوع الزيت', dataIndex: 'oil_type_name', key: 'oil_type_name' },
                { title: 'التاريخ', dataIndex: 'change_date', key: 'change_date', render: (value) => value ? new Date(value).toLocaleDateString('ar-EG') : '—' },
                { title: 'العداد', dataIndex: 'odometer_at_change', key: 'odometer_at_change', render: (value) => Number(value || 0).toLocaleString('ar-EG') },
                { title: 'الكمية (لتر)', dataIndex: 'liters', key: 'liters', render: (value) => Number(value || 0).toFixed(2) },
                { title: 'التغيير القادم عند', dataIndex: 'next_change_at_km', key: 'next_change_at_km', render: (value) => Number(value || 0).toLocaleString('ar-EG') },
                { title: 'المنفذ', dataIndex: 'performed_by', key: 'performed_by', render: (value) => value || '—' },
              ]}
            />
          </Card>

          <Card title="أرشيف تزويدات الزيت" style={{ marginTop: 16 }}>
            <Table
              size="small"
              rowKey="id"
              dataSource={oilTopUps}
              loading={oilRecordsLoading}
              pagination={{ pageSize: 5 }}
              locale={{ emptyText: 'لا توجد تزويدات زيت مسجلة' }}
              columns={[
                { title: 'نوع الزيت', dataIndex: 'oil_type_name', key: 'oil_type_name' },
                { title: 'التاريخ', dataIndex: 'refill_date', key: 'refill_date', render: (value) => value ? new Date(value).toLocaleDateString('ar-EG') : '—' },
                { title: 'العداد', dataIndex: 'odometer_at_refill', key: 'odometer_at_refill', render: (value) => Number(value || 0).toLocaleString('ar-EG') },
                { title: 'الكمية (لتر)', dataIndex: 'liters', key: 'liters', render: (value) => Number(value || 0).toFixed(2) },
                { title: 'التكلفة', dataIndex: 'cost', key: 'cost', render: (value) => `${Number(value || 0).toFixed(2)} ج.م` },
                { title: 'تم بواسطة', dataIndex: 'performed_by', key: 'performed_by', render: (value) => value || '—' },
                { title: 'رقم الفاتورة', dataIndex: 'invoice_number', key: 'invoice_number', render: (value) => value || '—' },
                { title: 'ملاحظات', dataIndex: 'notes', key: 'notes', render: (value) => value || '—' },
              ]}
            />
          </Card>
        </Tabs.TabPane>

        <Tabs.TabPane tab="⚙️ المكونات المسلسلة" key="components">
          {vehicle360Loading ? (
            <Card loading />
          ) : (
            <>
              <Row gutter={[16, 16]}>
                <Col xs={24} sm={12}>
                  <Card>
                    <Statistic
                      title="مكونات مركبة حاليًا"
                      value={vehicle360?.components?.installed?.length || 0}
                      prefix={<ToolOutlined />}
                    />
                  </Card>
                </Col>
                <Col xs={24} sm={12}>
                  <Card>
                    <Statistic
                      title="عمليات تركيب مسجلة"
                      value={vehicle360?.components?.history?.length || 0}
                    />
                  </Card>
                </Col>
              </Row>
              <Card title="المكونات المركبة حاليًا" style={{ marginTop: 16 }}>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={vehicle360?.components?.installed || []}
                  locale={{ emptyText: <Empty description="لا توجد مكونات مسلسلة مركبة" /> }}
                  columns={[
                    { title: 'المكون', dataIndex: 'spare_part_name', key: 'name' },
                    { title: 'كود الصنف', dataIndex: 'spare_part_code', key: 'code' },
                    { title: 'التصنيف', dataIndex: 'category_name', key: 'category' },
                    {
                      title: 'الرقم المسلسل',
                      dataIndex: 'serial_number',
                      key: 'serial',
                      render: (value) => <strong>{value}</strong>,
                    },
                    { title: 'الحالة', dataIndex: 'condition_display', key: 'condition' },
                    {
                      title: 'تاريخ التركيب',
                      dataIndex: 'installed_at',
                      key: 'installed_at',
                      render: (value) => value ? new Date(value).toLocaleDateString('ar-EG') : '—',
                    },
                  ]}
                />
              </Card>
              <Card title="سجل عمر المكونات" style={{ marginTop: 16 }}>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={vehicle360?.components?.history || []}
                  locale={{ emptyText: <Empty description="لا يوجد سجل لتركيب المكونات" /> }}
                  columns={[
                    {
                      title: 'التاريخ',
                      dataIndex: 'usage_date',
                      key: 'date',
                      render: (value) => value ? new Date(value).toLocaleDateString('ar-EG') : '—',
                    },
                    { title: 'نوع الصيانة', dataIndex: 'maintenance_type', key: 'maintenance' },
                    {
                      title: 'الصنف / المكون',
                      key: 'part',
                      render: (_, item) => `${item.spare_part_code} - ${item.spare_part_name}`,
                    },
                    {
                      title: 'الرقم المسلسل',
                      dataIndex: 'serial_numbers',
                      key: 'serials',
                      render: (serials = []) => serials.length ? serials.join('، ') : 'تتبع بالكمية',
                    },
                    {
                      title: 'المكون المستبدل',
                      dataIndex: 'replaced_serial_number',
                      key: 'replaced',
                      render: (value) => value ? <Tag color="orange">{value}</Tag> : '—',
                    },
                    { title: 'التكلفة', dataIndex: 'total_cost', key: 'cost', render: (value) => `${value || 0} ج.م` },
                  ]}
                />
              </Card>
            </>
          )}
        </Tabs.TabPane>

        {/* Tab 2: المعلومات الفنية والمحرك */}
        <Tabs.TabPane tab="⛽ المحرك والوقود" key="engine">
          <Card
            extra={
              <Button
                type="link"
                icon={<EditOutlined />}
                onClick={() => {
                  setEditMode(true);
                  form.setFieldsValue(vehicleData);
                }}
              >
                تعديل
              </Button>
            }
          >
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={12}>
                <Statistic
                  title="نوع الوقود"
                  value={vehicleData.fuel_type_display || vehicleData.fuel_type}
                  valueStyle={{ color: '#faad14' }}
                />
              </Col>
              <Col xs={24} sm={12}>
                <Statistic
                  title="سعة خزان الوقود"
                  value={vehicleData.fuel_tank_capacity}
                  suffix="لتر"
                  valueStyle={{ color: '#faad14' }}
                />
              </Col>
            </Row>
            <Divider />
            <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
              <Col xs={24} sm={12}>
                <strong>نوع المحرك:</strong> {vehicleData.engine_type || 'غير محدد'}
              </Col>
              <Col xs={24} sm={12}>
                <strong>قوة المحرك:</strong> {vehicleData.engine_power ? `${vehicleData.engine_power} ح.ص` : 'غير محدد'}
              </Col>
              <Col xs={24} sm={12}>
                <strong>نوع الزيت:</strong> {vehicleData.oil_type_emoji} {vehicleData.oil_type_name || 'غير محدد'}
              </Col>
            </Row>
          </Card>
        </Tabs.TabPane>

        {/* Tab 3: الحمولة والقدرة */}
        <Tabs.TabPane tab="📦 الحمولة والقدرة" key="capacity">
          <Card
            extra={
              <Button
                type="link"
                icon={<EditOutlined />}
                onClick={() => {
                  setEditMode(true);
                  form.setFieldsValue(vehicleData);
                }}
              >
                تعديل
              </Button>
            }
          >
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={12}>
                <Statistic
                  title="سعة الحمولة"
                  value={vehicleData.load_capacity}
                  suffix="طن"
                  valueStyle={{ color: '#1890ff' }}
                />
              </Col>
              <Col xs={24} sm={12}>
                <Statistic
                  title="عدد المحاور"
                  value={vehicleData.number_of_axles}
                  valueStyle={{ color: '#1890ff' }}
                />
              </Col>
            </Row>
            <Divider />
            <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
              <Col xs={24} sm={12}>
                <strong>السرعة القصوى:</strong> {vehicleData.max_speed ? `${vehicleData.max_speed} كم/س` : 'غير محددة'}
              </Col>
              <Col xs={24} sm={12}>
                <strong>المسافة الحالية:</strong> {Number(vehicleData.current_mileage).toLocaleString()} كم
              </Col>
            </Row>
          </Card>
        </Tabs.TabPane>

        {/* Tab 4: التواريخ المهمة */}
        <Tabs.TabPane tab="📅 التواريخ والصلاحيات" key="dates">
          <Card
            extra={
              <Button
                type="link"
                icon={<EditOutlined />}
                onClick={() => {
                  setEditMode(true);
                  form.setFieldsValue(vehicleData);
                }}
              >
                تعديل
              </Button>
            }
          >
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={12}>
                <strong>تاريخ الشراء:</strong>
                <p>{vehicleData.purchase_date ? new Date(vehicleData.purchase_date).toLocaleDateString('ar-EG') : 'غير محدد'}</p>
              </Col>
              <Col xs={24} sm={12}>
                <strong>انتهاء الترخيص:</strong>
                <p style={{
                  color: vehicleData.license_expiry && new Date(vehicleData.license_expiry) < new Date() ? '#f5222d' : '#000'
                }}>
                  {vehicleData.license_expiry ? new Date(vehicleData.license_expiry).toLocaleDateString('ar-EG') : 'غير محدد'}
                  {vehicleData.license_expiry && new Date(vehicleData.license_expiry) < new Date() && ' ⚠️ انتهت الصلاحية'}
                </p>
              </Col>
            </Row>
            <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
              <Col xs={24} sm={12}>
                <strong>انتهاء التأمين:</strong>
                <p style={{
                  color: vehicleData.insurance_expiry && new Date(vehicleData.insurance_expiry) < new Date() ? '#f5222d' : '#000'
                }}>
                  {vehicleData.insurance_expiry ? new Date(vehicleData.insurance_expiry).toLocaleDateString('ar-EG') : 'غير محدد'}
                  {vehicleData.insurance_expiry && new Date(vehicleData.insurance_expiry) < new Date() && ' ⚠️ انتهت الصلاحية'}
                </p>
              </Col>
            </Row>
          </Card>
        </Tabs.TabPane>

        {/* Tab 5: التفاصيل الإضافية */}
        <Tabs.TabPane tab="🔧 التفاصيل الإضافية" key="additional">
          {!editMode ? (
            <Card
              extra={
                <Button
                  type="link"
                  icon={<EditOutlined />}
                  onClick={() => {
                    setEditMode(true);
                    setActiveTab('additional');
                    form.setFieldsValue(vehicleData);
                  }}
                >
                  تعديل
                </Button>
              }
            >
              <Row gutter={[16, 16]}>
                <Col xs={24}>
                  <strong>ملاحظات إضافية:</strong>
                  <p>{vehicleData.notes || 'لا توجد ملاحظات'}</p>
                </Col>
              </Row>
            </Card>
          ) : (
            <Card
              extra={
                <Space>
                  <Button
                    type="primary"
                    icon={<SaveOutlined />}
                    onClick={() => form.submit()}
                    loading={loading}
                  >
                    حفظ
                  </Button>
                  <Button
                    danger
                    icon={<CloseOutlined />}
                    onClick={() => {
                      setEditMode(false);
                      setActiveTab('additional');
                      setVehicleImage(null);
                      form.setFieldsValue(vehicleData);
                    }}
                  >
                    إلغاء
                  </Button>
                </Space>
              }
            >
              <Form
                form={form}
                layout="vertical"
                onFinish={handleSaveChanges}
              >
                <Form.Item label="صورة المركبة">
                  <Input
                    type="file"
                    accept="image/*"
                    onChange={(event) => setVehicleImage(event.target.files?.[0] || null)}
                  />
                </Form.Item>
                <Form.Item
                  name="current_mileage"
                  label="المسافة الحالية (كم)"
                  rules={[
                    {
                      required: true,
                      message: 'الرجاء إدخال المسافة الحالية',
                    },
                  ]}
                >
                  <Input type="number" placeholder="المسافة الحالية" />
                </Form.Item>
                <Form.Item
                  name="condition_status"
                  label="حالة السيارة"
                >
                  <Select>
                    <Select.Option value="excellent">ممتازة</Select.Option>
                    <Select.Option value="good">جيدة</Select.Option>
                    <Select.Option value="fair">متوسطة</Select.Option>
                    <Select.Option value="poor">سيئة</Select.Option>
                  </Select>
                </Form.Item>
                <Form.Item
                  name="fuel_tank_capacity"
                  label="سعة خزان الوقود (لتر)"
                >
                  <Input type="number" placeholder="100" />
                </Form.Item>
                <Form.Item name="oil_type" label="نوع الزيت الخاص بالسيارة">
                  <Select allowClear placeholder="اختر نوع الزيت">
                    {oilTypes.map((oilType) => (
                      <Select.Option key={oilType.id} value={oilType.id}>
                        {oilType.emoji} {oilType.name}
                      </Select.Option>
                    ))}
                  </Select>
                </Form.Item>
                <Form.Item
                  name="load_capacity"
                  label="سعة الحمولة (طن)"
                >
                  <Input type="number" placeholder="5" step="0.5" />
                </Form.Item>
                <Form.Item
                  name="branch"
                  label="الفرع"
                  rules={[
                    { required: true, message: 'الرجاء اختيار الفرع' },
                  ]}
                >
                  <Select placeholder="اختر الفرع">
                    {branches.map((branch) => (
                      <Select.Option key={branch.id} value={branch.id}>
                        {branch.name}
                      </Select.Option>
                    ))}
                  </Select>
                </Form.Item>
                <Form.Item name="notes" label="ملاحظات">
                  <Input.TextArea
                    placeholder="أي ملاحظات إضافية"
                    rows={4}
                  />
                </Form.Item>
              </Form>
            </Card>
          )}
        </Tabs.TabPane>

        {/* Tab 3: سجل الحالة */}
        <Tabs.TabPane tab="📋 سجل الحالة" key="history">
          <Table
            columns={[
              {
                title: 'الحالة',
                dataIndex: 'status',
                key: 'status',
                render: (status) => (
                  <Tag color={getStatusColor(status)}>
                    {getStatusText(status)}
                  </Tag>
                ),
              },
              {
                title: 'التاريخ',
                dataIndex: 'changed_at',
                key: 'changed_at',
                render: (date) => new Date(date).toLocaleString('ar-EG'),
              },
              {
                title: 'المسؤول',
                dataIndex: 'changed_by_name',
                key: 'changed_by_name',
              },
              {
                title: 'ملاحظات',
                dataIndex: 'notes',
                key: 'notes',
              },
            ]}
            dataSource={vehicleData.status_history || []}
            rowKey="id"
            pagination={false}
          />
        </Tabs.TabPane>

        {/* Tab 4: الصيانة */}
        <Tabs.TabPane tab="🔧 الصيانة والإصلاحات" key="maintenance">
          <Card>
            {maintenanceLoading ? <p>جاري تحميل سجل الصيانة...</p> : (
              <>
                <Row gutter={[16, 16]}>
                  <Col xs={24} sm={12}>
                    <Statistic title="تغييرات الزيت" value={maintenanceHistory?.oil_changes?.length || 0} />
                  </Col>
                  <Col xs={24} sm={12}>
                    <Statistic title="سجلات الصيانة" value={maintenanceHistory?.maintenance_records?.length || 0} />
                  </Col>
                </Row>
                <Divider />
                <Table
                  size="small"
                  rowKey="id"
                  pagination={{ pageSize: 5 }}
                  dataSource={maintenanceHistory?.maintenance_records || []}
                  locale={{ emptyText: 'لا توجد سجلات صيانة' }}
                  columns={[
                    { title: 'النوع', dataIndex: 'maintenance_type_display', key: 'maintenance_type_display' },
                    { title: 'التاريخ', dataIndex: 'maintenance_date', key: 'maintenance_date' },
                    { title: 'الوصف', dataIndex: 'description', key: 'description' },
                    { title: 'التكلفة', dataIndex: 'cost', key: 'cost', render: (value) => `${value || 0} ج.م` },
                  ]}
                />
              </>
            )}
          </Card>
        </Tabs.TabPane>
      </Tabs>
      <Modal
        title={`تسجيل تزويد زيت - ${vehicleData.plate_number}`}
        open={oilTopUpModalVisible}
        onCancel={() => setOilTopUpModalVisible(false)}
        onOk={() => oilTopUpForm.submit()}
        confirmLoading={oilTopUpSaving}
      >
        <Form form={oilTopUpForm} layout="vertical" onFinish={handleOilTopUp}>
          <Form.Item name="oil_type" label="نوع الزيت" rules={[{ required: true, message: 'اختر نوع الزيت' }]}>
            <Select
              options={oilTypes.map((oilType) => ({ value: oilType.id, label: `${oilType.emoji || ''} ${oilType.name}` }))}
            />
          </Form.Item>
          <Form.Item name="refill_date" label="تاريخ التزويد" rules={[{ required: true, message: 'اختر تاريخ التزويد' }]}>
            <DatePicker showTime style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="odometer_at_refill" label="العداد عند التزويد (كم)" rules={[{ required: true, message: 'أدخل قراءة العداد' }]}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="liters" label="الكمية المضافة (لتر)" rules={[{ required: true, message: 'أدخل كمية الزيت' }]}>
            <InputNumber min={0.01} step={0.1} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="cost" label="التكلفة (ج.م)">
            <InputNumber min={0} step={0.01} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="performed_by" label="تم بواسطة">
            <Input />
          </Form.Item>
          <Form.Item name="invoice_number" label="رقم الفاتورة">
            <Input />
          </Form.Item>
          <Form.Item name="notes" label="ملاحظات">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </Modal>
  );
};

export default VehicleCard;
