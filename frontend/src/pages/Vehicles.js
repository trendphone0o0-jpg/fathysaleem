import React, { useState, useEffect, useCallback } from 'react';
import { Button, Space, Form, Input, Select, Card, Tag, message, Row, Col, Statistic, Spin, Empty, Tooltip, Table, Image } from 'antd';
import Modal from '../components/AppModal';
import { PlusOutlined, EditOutlined, CarOutlined, ReloadOutlined } from '@ant-design/icons';
import { vehicleAPI, branchAPI, settingsAPI } from '../services/api';
import VehicleCard from '../components/VehicleCard';

const { Option } = Select;

const Vehicles = ({ user }) => {
  const [vehicles, setVehicles] = useState([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [selectedVehicle, setSelectedVehicle] = useState(null);
  const [viewMode, setViewMode] = useState('cards');
  const [branches, setBranches] = useState([]);
  const [oilTypes, setOilTypes] = useState([]);
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [branchFilter, setBranchFilter] = useState('all');
  const [form] = Form.useForm();
  const [cardVisible, setCardVisible] = useState(false);
  const [cardVehicle, setCardVehicle] = useState(null);
  const [vehicleImage, setVehicleImage] = useState(null);

  // Fetch vehicles
  const fetchVehicles = useCallback(async () => {
    setLoading(true);
    try {
      const response = await vehicleAPI.getVehicles();
      setVehicles(response.data.results || response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب المركبات';
      message.error(errorMsg);
      console.error('Error fetching vehicles:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Fetch branches
  const fetchBranches = useCallback(async () => {
    try {
      const response = await branchAPI.getBranches();
      setBranches(response.data.results || response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في جلب الفروع';
      message.error(errorMsg);
      console.error('Error fetching branches:', error);
    }
  }, []);

  const fetchOilTypes = useCallback(async () => {
    try {
      const response = await settingsAPI.getOilTypes();
      setOilTypes(response.data.results || response.data);
    } catch (error) {
      message.error('فشل في جلب أنواع الزيوت');
      console.error('Error fetching oil types:', error);
    }
  }, []);

  useEffect(() => {
    fetchVehicles();
    fetchBranches();
    fetchOilTypes();
  }, [fetchVehicles, fetchBranches, fetchOilTypes]);

  // Open vehicle card
  const openVehicleCard = useCallback((vehicle) => {
    setCardVehicle(vehicle);
    setCardVisible(true);
  }, []);

  // Handle vehicle updated from card
  const handleVehicleUpdatedFromCard = useCallback((updatedVehicle) => {
    setVehicles(vehicles.map(v => v.id === updatedVehicle.id ? { ...v, ...updatedVehicle } : v));
    setCardVehicle(updatedVehicle);
  }, [vehicles]);

  // Handle create or update vehicle
  const handleCreateOrUpdateVehicle = useCallback(async (values) => {
    try {
      const vehicleData = vehicleImage ? { ...values, image: vehicleImage } : values;
      if (selectedVehicle) {
        await vehicleAPI.updateVehicle(selectedVehicle.id, vehicleData);
        message.success('تم تحديث بيانات المركبة بنجاح');
      } else {
        await vehicleAPI.createVehicle(vehicleData);
        message.success('تم إضافة المركبة بنجاح');
      }
      setModalVisible(false);
      form.resetFields();
      setSelectedVehicle(null);
      setVehicleImage(null);
      await fetchVehicles();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في حفظ بيانات المركبة';
      message.error(errorMsg);
      console.error('Error saving vehicle:', error);
    }
  }, [selectedVehicle, vehicleImage, form, fetchVehicles]);

  // Update vehicle status
  const handleUpdateVehicleStatus = useCallback(async (vehicleId, status, vehicle) => {
    try {
      // التحقق من الرحلات النشطة
      if (vehicle.status === 'in_journey') {
        message.warning('السيارة في مشوار؛ يجب إغلاق المشوار أولًا قبل تغيير حالتها');
        return;
      }
      
      await vehicleAPI.updateVehicleStatus(vehicleId, status);
      message.success('تم تحديث حالة المركبة بنجاح');
      await fetchVehicles();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في تحديث حالة المركبة';
      message.error(errorMsg);
      console.error('Error updating vehicle status:', error);
    }
  }, [fetchVehicles]);

  // Show vehicle modal
  const showVehicleModal = useCallback((vehicle = null) => {
    setSelectedVehicle(vehicle);
    setVehicleImage(null);
    if (vehicle) {
      form.setFieldsValue(vehicle);
    } else {
      form.resetFields();
    }
    setModalVisible(true);
  }, [form]);

  const getStatusColor = (status) => {
    const statusMap = {
      in_garage: 'success',
      in_journey: 'warning',
      maintenance: 'error',
      in_maintenance: 'error',
      pending_license: 'warning',
      ready: 'success',
      active: 'success',
      retired: 'default',
      broken: 'default',
    };
    return statusMap[status] || 'default';
  };

  const getStatusText = (status) => {
    const statusMap = {
      in_garage: 'في الجراج',
      in_journey: 'في مشوار',
      maintenance: 'في الصيانة',
      in_maintenance: 'في الصيانة',
      pending_license: 'مستنية الترخيص',
      ready: 'جاهزة للشغل',
      active: 'شغالة',
      retired: 'خارج الخدمة',
      broken: 'معطلة',
    };
    return statusMap[status] || status;
  };

  const filteredVehicles = vehicles.filter((vehicle) => {
    const search = searchText.trim().toLowerCase();
    const matchesSearch = !search || [vehicle.plate_number, vehicle.make, vehicle.model]
      .some((value) => String(value || '').toLowerCase().includes(search));
    const matchesStatus = statusFilter === 'all' || vehicle.status === statusFilter;
    const matchesBranch = branchFilter === 'all' || Number(vehicle.branch) === Number(branchFilter);
    return matchesSearch && matchesStatus && matchesBranch;
  });

  const columns = [
    {
      title: 'رقم اللوحة',
      dataIndex: 'plate_number',
      key: 'plate_number',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'الماركة',
      dataIndex: 'make',
      key: 'make',
    },
    {
      title: 'الموديل',
      dataIndex: 'model',
      key: 'model',
    },
    {
      title: 'المقطورة',
      dataIndex: 'trailer_plate',
      key: 'trailer_plate',
      render: (plate) => plate || '—',
    },
    {
      title: 'السنة',
      dataIndex: 'year',
      key: 'year',
      width: 80,
    },
    {
      title: 'المسافة',
      dataIndex: 'current_mileage',
      key: 'current_mileage',
      render: (mileage) => `${mileage?.toLocaleString() || 0} كم`,
      width: 120,
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      render: (status) => (
        <Tag color={getStatusColor(status)}>
          <span className="status-label">{getStatusText(status)}</span>
        </Tag>
      ),
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, record) => (
        <Space size="small">
          <Tooltip title="عرض الكارت">
            <Button type="primary" size="small" icon={<CarOutlined />} onClick={() => openVehicleCard(record)} />
          </Tooltip>
          <Tooltip title="تعديل">
            <Button type="dashed" size="small" icon={<EditOutlined />} onClick={() => showVehicleModal(record)} disabled={record.status === 'in_journey'} />
          </Tooltip>
        </Space>
      ),
      width: 140,
    },
  ];

  const availableCount = vehicles.filter(v => v.status === 'in_garage').length;
  const inJourneyCount = vehicles.filter(v => v.status === 'in_journey').length;
  const inMaintenanceCount = vehicles.filter(
    (vehicle) => ['maintenance', 'in_maintenance'].includes(vehicle.status)
  ).length;

  return (
    <>
      <div className="page-header">
        <h1>السيارات</h1>
        <Space wrap>
          <Space.Compact>
            <Button type={viewMode === 'cards' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('cards')}>
              عرض أيقونات
            </Button>
            <Button type={viewMode === 'table' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('table')}>
              عرض جدول
            </Button>
          </Space.Compact>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => showVehicleModal()}
          >
            إضافة سيارة
          </Button>
        </Space>
      </div>

      <Card
        className="entity-filter-card"
        style={{ marginBottom: 20 }}
        styles={{ body: { padding: 16 } }}
      >
        <div className="entity-filter-bar">
          <Input
            allowClear
            prefix="🔎"
            placeholder="ابحث برقم اللوحة أو الماركة أو الموديل"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            style={{ minWidth: 280 }}
          />
          <Select value={statusFilter} onChange={setStatusFilter} style={{ minWidth: 170 }}>
            <Option value="all">كل الحالات</Option>
            <Option value="in_garage">متاحة</Option>
            <Option value="in_journey">في مشوار</Option>
            <Option value="maintenance">في الصيانة</Option>
            <Option value="ready">جاهزة</Option>
            <Option value="retired">خارج الخدمة</Option>
          </Select>
          <Select value={branchFilter} onChange={setBranchFilter} style={{ minWidth: 170 }}>
            <Option value="all">كل الفروع</Option>
            {branches.map((branch) => <Option key={branch.id} value={branch.id}>{branch.name}</Option>)}
          </Select>
          <Tag color="blue">{filteredVehicles.length} سيارة</Tag>
        </div>
      </Card>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} md={12} lg={8}>
          <Card className="garage-metric-card">
            <Statistic
              title="السيارات في الجراج"
              value={availableCount}
              suffix="🚚"
            />
          </Card>
        </Col>
        <Col xs={24} md={12} lg={8}>
          <Card className="garage-metric-card">
            <Statistic
              title="السيارات في مشوار"
              value={inJourneyCount}
              suffix="🛣️"
            />
          </Card>
        </Col>
        <Col xs={24} md={12} lg={8}>
          <Card className="garage-metric-card">
            <Statistic
              title="السيارات في الصيانة"
              value={inMaintenanceCount}
              suffix="🔧"
            />
          </Card>
        </Col>
      </Row>

      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap', marginBottom: 16 }}>
          <h2 style={{ margin: 0 }}>السيارات المسجلة</h2>
          <Space.Compact>
            <Button type={viewMode === 'cards' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('cards')}>
              أيقونات
            </Button>
            <Button type={viewMode === 'table' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('table')}>
              جدول
            </Button>
          </Space.Compact>
        </div>
        {loading ? (
          <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
        ) : vehicles.length === 0 ? (
          <Empty description="لا توجد سيارات مسجلة" />
        ) : viewMode === 'table' ? (
          <Table
            columns={columns}
            dataSource={filteredVehicles}
            rowKey="id"
            pagination={false}
            size="small"
            scroll={{ x: true }}
          />
        ) : (
          <>
            {vehicles.some(v => v.status === 'in_journey') && (
              <Card style={{ marginBottom: 16, background: '#fffbe6', border: '1px solid #ffe58f' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <span style={{ fontSize: '20px' }}>⚠️</span>
                  <div>
                    <strong>تنبيه:</strong> السيارة الموجودة في مشوار غير متاحة للتعديل.
                    <br />
                    يجب إغلاق المشوار من صفحة الرحلات حتى تعود السيارة للجراج.
                  </div>
                </div>
              </Card>
            )}
            <Row gutter={[16, 16]}>
              {filteredVehicles.map((vehicle) => (
              <Col key={vehicle.id} xs={24} sm={12} md={8} lg={6}>
                <Card
                  className="garage-entity-card garage-vehicle-card"
                  hoverable
                >
                  <div className="garage-entity-card__visual">
                    {vehicle.image ? (
                      <Image
                        src={vehicle.image}
                        alt={`المركبة ${vehicle.plate_number}`}
                        width="100%"
                        height={150}
                        className="garage-vehicle-card__image"
                        preview={false}
                      />
                    ) : (
                      <div className="garage-vehicle-card__placeholder">🚚</div>
                    )}
                    <h3 className="garage-entity-card__title">
                      {vehicle.plate_number}
                    </h3>
                    <Tag color={getStatusColor(vehicle.status)}>
                      <span className="status-label">{getStatusText(vehicle.status)}</span>
                    </Tag>
                  </div>

                  <div className="garage-entity-card__details">
                    <div><span>النوع والموديل</span><strong>{vehicle.make} {vehicle.model} · {vehicle.year}</strong></div>
                    <div><span>رقم الشاسيه</span><strong>{vehicle.chassis_number || '—'}</strong></div>
                    <div><span>رقم الموتور</span><strong>{vehicle.engine_number || '—'}</strong></div>
                    {vehicle.trailer_plate && (
                      <div><span>المقطورة المرتبطة</span><strong>{vehicle.trailer_plate}</strong></div>
                    )}
                    <div><span>الفرع</span><strong>{vehicle.branch_name || 'من غير فرع'}</strong></div>
                    <div><span>العداد</span><strong>{Number(vehicle.current_mileage || 0).toLocaleString('ar-EG')} كم</strong></div>
                  </div>

                  <Space className="garage-entity-card__actions" wrap>
                    <Tooltip title={vehicle.status === 'in_journey' ? 'السيارة في مشوار وغير متاحة للتعديل' : 'عرض كارت السيارة'}>
                      <Button
                        type="primary"
                        size="small"
                        icon={<CarOutlined />}
                        onClick={() => openVehicleCard(vehicle)}
                        disabled={false}
                      />
                    </Tooltip>
                    <Tooltip title={vehicle.status === 'in_journey' ? 'السيارة في مشوار وغير متاحة للتعديل' : 'تعديل'}>
                      <Button
                        type="dashed"
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => showVehicleModal(vehicle)}
                        disabled={vehicle.status === 'in_journey'}
                      />
                    </Tooltip>
                    {vehicle.status === 'in_garage' ? (
                      <Select
                        defaultValue={vehicle.status}
                        style={{ width: 90, fontSize: '12px' }}
                        onChange={(value) => handleUpdateVehicleStatus(vehicle.id, value, vehicle)}
                        size="small"
                      >
                        <Option value="in_journey">في مشوار</Option>
                      </Select>
                    ) : vehicle.status === 'in_journey' ? (
                      <Button
                        type="link"
                        size="small"
                        onClick={() => handleUpdateVehicleStatus(vehicle.id, 'in_garage', vehicle)}
                      >
                        ← الجراج
                      </Button>
                    ) : (
                      <Tag color={getStatusColor(vehicle.status)}>
                        {getStatusText(vehicle.status)}
                      </Tag>
                    )}
                  </Space>
                </Card>
              </Col>
            ))}
          </Row>
          </>
        )}
      </div>

      <Modal
        title={selectedVehicle ? 'تعديل بيانات السيارة' : 'إضافة سيارة جديدة'}
        open={modalVisible}
        onCancel={() => {
          setModalVisible(false);
          form.resetFields();
          setSelectedVehicle(null);
          setVehicleImage(null);
        }}
        footer={null}
        width={800}
        maskClosable={false}
        keyboard={false}
        style={{ maxHeight: '90vh', overflow: 'auto' }}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleCreateOrUpdateVehicle}
          scrollToFirstError
        >
          <Form.Item label="صورة السيارة">
            {selectedVehicle?.image && (
              <div style={{ marginBottom: 12 }}>
                <Image src={selectedVehicle.image} alt="صورة المركبة الحالية" width={160} />
              </div>
            )}
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setVehicleImage(event.target.files?.[0] || null)}
            />
          </Form.Item>
          {/* القسم 1: المعلومات الأساسية */}
          <h3 style={{ marginTop: 0, marginBottom: 16, color: '#1890ff' }}>📋 المعلومات الأساسية</h3>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="plate_number"
                label="رقم اللوحة"
                rules={[{ required: true, message: 'الرجاء إدخال رقم اللوحة' }]}
              >
                <Input placeholder="مثال: د ب ج 123" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="vehicle_type"
                label="نوع السيارة"
                initialValue="شاحنة نقل"
                rules={[{ required: true, message: 'اختر نوع السيارة' }]}
              >
                <Select>
                  <Option value="شاحنة نقل">شاحنة نقل</Option>
                  <Option value="شاحنة صغيرة">شاحنة صغيرة</Option>
                  <Option value="سيارة نقل">سيارة نقل</Option>
                  <Option value="سيارة صندوق">سيارة صندوق</Option>
                  <Option value="بيك آب">بيك آب</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="chassis_number" label="رقم الشاسيه">
                <Input placeholder="رقم الشاسيه" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="engine_number" label="رقم الموتور">
                <Input placeholder="رقم الموتور" />
              </Form.Item>
            </Col>
          </Row>
          
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item
                name="make"
                label="الماركة"
                rules={[{ required: true, message: 'اكتب ماركة السيارة' }]}
              >
                <Input placeholder="مثال: HINO" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item
                name="model"
                label="الموديل"
                rules={[{ required: true, message: 'الرجاء إدخال الموديل' }]}
              >
                <Input placeholder="مثال: 500" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item
                name="year"
                label="سنة الصنع"
                rules={[{ required: true, message: 'الرجاء إدخال سنة الصنع' }]}
              >
                <Input type="number" placeholder="مثال: 2020" />
              </Form.Item>
            </Col>
          </Row>

          {/* القسم 2: معلومات المحرك والوقود */}
          <h3 style={{ marginBottom: 16, color: '#1890ff' }}>⛽ المحرك والوقود</h3>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="fuel_type"
                label="نوع الوقود"
                initialValue="diesel"
              >
                <Select>
                  <Option value="diesel">ديزل</Option>
                  <Option value="petrol">بنزين</Option>
                  <Option value="gas">غاز</Option>
                  <Option value="electric">كهربائي</Option>
                  <Option value="hybrid">هجين</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="fuel_tank_capacity"
                label="سعة خزان الوقود (لتر)"
                initialValue={100}
              >
                <Input type="number" placeholder="100" />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="engine_type"
                label="نوع المحرك"
              >
                <Input placeholder="مثال: V6 Turbocharged" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="engine_power"
                label="قوة المحرك (حصان)"
              >
                <Input type="number" placeholder="مثال: 210" />
              </Form.Item>
            </Col>
          </Row>

          {/* القسم 3: القدرة والحمولة */}
          <h3 style={{ marginBottom: 16, color: '#1890ff' }}>📦 الحمولة والقدرة</h3>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="load_capacity"
                label="سعة الحمولة (طن)"
                initialValue={5}
              >
                <Input type="number" placeholder="5" step="0.5" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="number_of_axles"
                label="عدد المحاور"
                initialValue={2}
              >
                <Input type="number" placeholder="2" />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="max_speed"
                label="السرعة القصوى (كم/س)"
              >
                <Input type="number" placeholder="مثال: 160" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="condition_status"
                label="حالة السيارة"
                initialValue="good"
              >
                <Select>
                  <Option value="excellent">ممتازة</Option>
                  <Option value="good">جيدة</Option>
                  <Option value="fair">متوسطة</Option>
                  <Option value="poor">سيئة</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>

          {/* القسم 4: معلومات الصيانة والتواريخ */}
          <h3 style={{ marginBottom: 16, color: '#1890ff' }}>📅 الصيانة والتواريخ</h3>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="current_mileage"
                label="العداد الحالي (كم)"
                initialValue={0}
              >
                <Input type="number" placeholder="0" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="purchase_date"
                label="تاريخ الشراء"
              >
                <Input type="date" />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="oil_type" label="نوع الزيت الخاص بالسيارة">
                <Select allowClear placeholder="اختر نوع الزيت">
                  {oilTypes.map((oilType) => (
                    <Option key={oilType.id} value={oilType.id}>
                      {oilType.emoji} {oilType.name}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="license_expiry"
                label="انتهاء الترخيص"
              >
                <Input type="date" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="insurance_expiry"
                label="انتهاء التأمين"
              >
                <Input type="date" />
              </Form.Item>
            </Col>
          </Row>

          {/* القسم 5: المعلومات التنظيمية */}
          <h3 style={{ marginBottom: 16, color: '#1890ff' }}>🏢 المعلومات التنظيمية</h3>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="branch"
                label="الفرع"
                rules={[{ required: true, message: 'الرجاء اختيار الفرع' }]}
              >
                <Select placeholder="اختر الفرع">
                  {branches.map(branch => (
                    <Option key={branch.id} value={branch.id}>
                      {branch.name}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="notes"
                label="ملاحظات"
              >
                <Input.TextArea placeholder="أي ملاحظات إضافية" rows={2} />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {selectedVehicle ? 'تحديث' : 'إضافة'}
              </Button>
              <Button onClick={() => {
                setModalVisible(false);
                form.resetFields();
                setSelectedVehicle(null);
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      <VehicleCard
        vehicle={cardVehicle}
        open={cardVisible}
        onClose={() => setCardVisible(false)}
        onVehicleUpdated={handleVehicleUpdatedFromCard}
      />
    </>
  );
};

export default Vehicles;
