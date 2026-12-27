import React, { useState, useEffect, useCallback } from 'react';
import {
  Button,
  Space,
  Form,
  Input,
  Select,
  Card,
  Tag,
  message,
  Row,
  Col,
  Statistic,
  Spin,
  Empty,
  Tooltip,
  Table,
  Tabs,
  Descriptions,
  List,
  Avatar,
  Image,
} from 'antd';
import Modal from '../components/AppModal';
import {
  PlusOutlined,
  EditOutlined,
  EyeOutlined,
} from '@ant-design/icons';
import { authAPI, accountingAPI, getMediaUrl } from '../services/api';

const { Option } = Select;

const Drivers = ({ user }) => {
  const [drivers, setDrivers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [selectedDriver, setSelectedDriver] = useState(null);
  const [viewMode, setViewMode] = useState('cards');
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [driverProfileVisible, setDriverProfileVisible] = useState(false);
  const [selectedDriverProfile, setSelectedDriverProfile] = useState(null);
  const [driverAccounting, setDriverAccounting] = useState(null);
  const [driverAccountingLoading, setDriverAccountingLoading] = useState(false);
  const [driverImage, setDriverImage] = useState(null);
  const [licenseImage, setLicenseImage] = useState(null);
  const [nationalIdImage, setNationalIdImage] = useState(null);
  const [form] = Form.useForm();

  // Fetch drivers with error handling
  const fetchDrivers = useCallback(async () => {
    setLoading(true);
    try {
      const response = await authAPI.getDrivers();
      const driversData = response.data.results || response.data;
      setDrivers(driversData);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب السائقين';
      message.error(errorMsg);
      console.error('Error fetching drivers:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDrivers();
  }, [fetchDrivers]);

  // Handle creating or updating driver
  const handleCreateOrUpdateDriver = useCallback(async (values) => {
    try {
      if (selectedDriver) {
        const driverData = {
          ...values,
          phone_numbers: (values.phone_numbers || []).filter(Boolean),
        };
        if (driverImage) driverData.image = driverImage;
        if (licenseImage) driverData.license_image = licenseImage;
        if (nationalIdImage) driverData.national_id_image = nationalIdImage;
        await authAPI.updateDriver(selectedDriver.id, driverData);
        message.success('تم تحديث بيانات السائق بنجاح');
        setModalVisible(false);
        form.resetFields();
        setSelectedDriver(null);
        setDriverImage(null);
        setLicenseImage(null);
        setNationalIdImage(null);
        await fetchDrivers();
      } else {
        const driverData = {
          ...values,
          role: 'driver',
          phone_numbers: (values.phone_numbers || []).filter(Boolean),
        };
        if (driverImage) driverData.image = driverImage;
        if (licenseImage) driverData.license_image = licenseImage;
        if (nationalIdImage) driverData.national_id_image = nationalIdImage;
        await authAPI.register(driverData);
        message.success('تم إضافة السائق بنجاح');
        setModalVisible(false);
        form.resetFields();
        setSelectedDriver(null);
        setDriverImage(null);
        setLicenseImage(null);
        setNationalIdImage(null);
        await fetchDrivers();
      }
    } catch (error) {
      console.error('Driver creation error:', error);
      
      let errorMessage = 'فشل في حفظ بيانات السائق';
      if (error.response?.data) {
        const data = error.response.data;
        if (data.non_field_errors?.[0]) errorMessage = data.non_field_errors[0];
        else if (data.first_name?.[0]) errorMessage = data.first_name[0];
        else if (data.last_name?.[0]) errorMessage = data.last_name[0];
        else if (data.license_number?.[0]) errorMessage = data.license_number[0];
        else if (data.license_expiry?.[0]) errorMessage = data.license_expiry[0];
        else if (data.hire_date?.[0]) errorMessage = data.hire_date[0];
        else if (data.password?.[0]) errorMessage = data.password[0];
        else if (typeof data === 'string') errorMessage = data;
        else errorMessage = JSON.stringify(data);
      }
      message.error(errorMessage);
    }
  }, [selectedDriver, driverImage, licenseImage, nationalIdImage, form, fetchDrivers]);

  // Update driver status
  const handleUpdateDriverStatus = useCallback(async (driverId, status, driver) => {
    try {
      // التحقق من الرحلات النشطة
      if (driver.status === 'on_journey') {
        message.warning('السائق في مشوار؛ يجب إغلاق المشوار أولًا قبل تغيير حالته');
        return;
      }
      
      await authAPI.updateDriverStatus(driverId, status);
      message.success('تم تحديث حالة السائق بنجاح');
      await fetchDrivers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في تحديث حالة السائق';
      message.error(errorMsg);
    }
  }, [fetchDrivers]);

  // Show driver modal
  const showDriverModal = useCallback((driverData = null) => {
    setSelectedDriver(driverData);
    setDriverImage(null);
    setLicenseImage(null);
    setNationalIdImage(null);
    if (driverData) {
      form.resetFields();
      form.setFieldsValue({
        first_name: driverData.user?.first_name,
        last_name: driverData.user?.last_name,
        email: driverData.user?.email,
        national_id: driverData.user?.national_id,
        phone_numbers: driverData.user?.phone_numbers?.length
          ? driverData.user.phone_numbers.map(({ phone_number }) => phone_number)
          : driverData.user?.phone ? [driverData.user.phone] : [''],
        license_number: driverData.license_number,
        license_expiry: driverData.license_expiry,
        status: driverData.status,
        hire_date: driverData.hire_date,
        base_salary: driverData.base_salary,
      });
    } else {
      form.resetFields();
      form.setFieldsValue({ phone_numbers: [''] });
    }
    setModalVisible(true);
  }, [form]);

  const showDriverProfile = useCallback(async (driverData) => {
    setSelectedDriverProfile(driverData);
    setDriverAccounting(null);
    setDriverProfileVisible(true);

    const driverId = driverData.user?.id;
    if (!driverId) return;

    const now = new Date();
    const month = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    setDriverAccountingLoading(true);
    try {
      const response = await accountingAPI.getAccountingDetail(driverId, month);
      setDriverAccounting(response.data);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل حساب السائق');
    } finally {
      setDriverAccountingLoading(false);
    }
  }, []);

  const getStatusColor = (status) => {
    const statusMap = {
      available: 'success',
      on_journey: 'warning',
      leave: 'processing',
      sick_leave: 'error',
    };
    return statusMap[status] || 'default';
  };

  const getStatusText = (status) => {
    const statusMap = {
      available: 'متاح',
      on_journey: 'في مشوار',
      leave: 'إجازة',
      sick_leave: 'إجازة مرضية',
    };
    return statusMap[status] || status;
  };

  const driverTabs = [
    {
      key: 'data',
      label: 'البيانات',
      children: (
        <Descriptions column={2} bordered size="small" style={{ marginTop: 12 }}>
          <Descriptions.Item label="اسم السائق">{selectedDriverProfile?.user?.first_name || ''} {selectedDriverProfile?.user?.last_name || ''}</Descriptions.Item>
          <Descriptions.Item label="كود السائق">DR-{selectedDriverProfile?.id || '001'}</Descriptions.Item>
          <Descriptions.Item label="الحالة">{getStatusText(selectedDriverProfile?.status)}</Descriptions.Item>
          <Descriptions.Item label="الراتب الأساسي">{selectedDriverProfile?.base_salary || 0} ج.م</Descriptions.Item>
          <Descriptions.Item label="الرقم القومي">{selectedDriverProfile?.user?.national_id || '-'}</Descriptions.Item>
          <Descriptions.Item label="أرقام الهاتف">
            {selectedDriverProfile?.user?.phone_numbers?.length
              ? selectedDriverProfile.user.phone_numbers.map(({ phone_number }) => phone_number).join('، ')
              : selectedDriverProfile?.user?.phone || '-'}
          </Descriptions.Item>
          <Descriptions.Item label="البريد الإلكتروني">{selectedDriverProfile?.user?.email || '-'}</Descriptions.Item>
          <Descriptions.Item label="رقم الرخصة">{selectedDriverProfile?.license_number || '-'}</Descriptions.Item>
          <Descriptions.Item label="تاريخ التوظيف">{selectedDriverProfile?.hire_date ? new Date(selectedDriverProfile.hire_date).toLocaleDateString('ar-EG') : '-'}</Descriptions.Item>
        </Descriptions>
      ),
    },
    {
      key: 'licenses',
      label: 'الرخص',
      children: (
        <List
          size="small"
          dataSource={[
            { title: 'رخصة القيادة', value: selectedDriverProfile?.license_number || '-' },
            { title: 'بطاقة الهوية', value: selectedDriverProfile?.user?.national_id || '-' },
            { title: 'تاريخ انتهاء الرخصة', value: selectedDriverProfile?.license_expiry ? new Date(selectedDriverProfile.license_expiry).toLocaleDateString('ar-EG') : '-' },
          ]}
          renderItem={(item) => (
            <List.Item>
              <List.Item.Meta title={item.title} description={item.value} />
            </List.Item>
          )}
        />
      ),
    },
    {
      key: 'documents',
      label: 'المستندات',
      children: (
        <List
          size="small"
          style={{ marginTop: 12 }}
          dataSource={[
        { title: 'صورة السائق', image: selectedDriverProfile?.image },
        { title: 'صورة رخصة القيادة', image: selectedDriverProfile?.license_image },
        { title: 'صورة البطاقة', image: selectedDriverProfile?.national_id_image },
          ]}
          renderItem={(item) => (
        <List.Item>
          {item.image ? <Image src={getMediaUrl(item.image)} width={120} /> : `${item.title}: لم تُرفع صورة`}
        </List.Item>
          )}
        />
      ),
    },
    {
      key: 'journeys',
      label: 'الرحلات',
      children: (
        <Spin spinning={driverAccountingLoading}>
          {driverAccounting?.journeys?.length ? (
            <Table
              size="small"
              rowKey="journey_id"
              pagination={false}
              dataSource={driverAccounting.journeys}
              columns={[
                { title: 'رقم الرحلة', dataIndex: 'journey_number', key: 'journey_number' },
                { title: 'العهدة', dataIndex: 'total_custody', key: 'total_custody', render: (value) => `${Number(value || 0).toFixed(2)} ج.م` },
                { title: 'المصروفات', dataIndex: 'total_expenses', key: 'total_expenses', render: (value) => `${Number(value || 0).toFixed(2)} ج.م` },
                { title: 'الراتب', dataIndex: 'total_salary', key: 'total_salary', render: (value) => `${Number(value || 0).toFixed(2)} ج.م` },
              ]}
            />
          ) : <Empty description="لا توجد رحلات لهذا الشهر" />}
        </Spin>
      ),
    },
    {
      key: 'custody',
      label: 'العهد',
      children: (
        <Descriptions size="small" column={1} bordered>
          <Descriptions.Item label="عهدة بداية الشهر">{Number(driverAccounting?.opening_custody_balance || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="عهدة الرحلات">{Number(driverAccounting?.total_advance || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="إجمالي العهدة المتاحة">{Number(driverAccounting?.total_available_custody || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="مصروفات الرحلات">{Number(driverAccounting?.total_expenses || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="باقي العهدة">{Number(driverAccounting?.remaining_custody || 0).toFixed(2)} ج.م</Descriptions.Item>
        </Descriptions>
      ),
    },
    {
      key: 'finance',
      label: 'الحساب المالي',
      children: (
        <Descriptions size="small" column={1} bordered>
          <Descriptions.Item label="الراتب">{Number(driverAccounting?.total_salary || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="بدل الليالي">{Number(driverAccounting?.total_night_allowance || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="باقي العهدة المخصوم">{Number(driverAccounting?.remaining_custody || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="السلف المنفصلة">{Number(driverAccounting?.total_advances_given || 0).toFixed(2)} ج.م</Descriptions.Item>
          <Descriptions.Item label="صافي الحساب النهائي">{Number(driverAccounting?.final_salary || 0).toFixed(2)} ج.م</Descriptions.Item>
        </Descriptions>
      ),
    },
    { key: 'violations', label: 'المخالفات', children: <div style={{ paddingTop: 12 }}>لا توجد مخالفات مسجلة.</div> },
    { key: 'contracts', label: 'العقود', children: <div style={{ paddingTop: 12 }}>لا توجد عقود نشطة.</div> },
    { key: 'timeline', label: 'السجل الزمني', children: <div style={{ paddingTop: 12 }}>- تم تسجيل السائق في النظام<br />- تم تحديث الحالة الأخيرة</div> },
    { key: 'reports', label: 'التقارير', children: <div style={{ paddingTop: 12 }}>لا توجد تقارير متاحة.</div> },
  ];

  const filteredDrivers = drivers.filter((driver) => {
    const user = driver.user || {};
    const search = searchText.trim().toLowerCase();
    const name = `${user.first_name || ''} ${user.last_name || ''} ${user.username || ''}`;
    const matchesSearch = !search || [name, driver.license_number, user.phone]
      .some((value) => String(value || '').toLowerCase().includes(search));
    return matchesSearch && (statusFilter === 'all' || driver.status === statusFilter);
  });

  const columns = [
    {
      title: 'اسم السائق',
      dataIndex: ['user', 'username'],
      key: 'username',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'البريد الإلكتروني',
      dataIndex: ['user', 'email'],
      key: 'email',
    },
    {
      title: 'رقم الهوية',
      dataIndex: 'license_number',
      key: 'license_number',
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
      title: 'الراتب الأساسي',
      dataIndex: 'base_salary',
      key: 'base_salary',
      render: (salary) => `${salary} ج.م`,
    },
    {
      title: 'تاريخ التوظيف',
      dataIndex: 'hire_date',
      key: 'hire_date',
      render: (date) => new Date(date).toLocaleDateString('ar-EG'),
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, record) => (
        <Space>
          <Button
            type="link"
            icon={<EditOutlined />}
            onClick={() => showDriverModal(record)}
          >
            تعديل
          </Button>
          {record.status === 'available' && (
            <Select
              defaultValue={record.status}
              style={{ width: 120 }}
              onChange={(value) => handleUpdateDriverStatus(record.id, value)}
              size="small"
            >
              <Option value="on_journey">في مشوار</Option>
              <Option value="leave">إجازة</Option>
              <Option value="sick_leave">إجازة مرضية</Option>
            </Select>
          )}
          {record.status !== 'available' && (
            <Button
              type="link"
              size="small"
              onClick={() => handleUpdateDriverStatus(record.id, 'available')}
            >
              جعل متاح
            </Button>
          )}
        </Space>
      ),
    },
  ];

  const availableCount = drivers.filter(d => d.status === 'available').length;
  const onJourneyCount = drivers.filter(d => d.status === 'on_journey').length;
  const leaveCount = drivers.filter(d => d.status === 'leave').length;

  return (
    <>
      <div className="page-header">
        <h1>السائقون</h1>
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
            onClick={() => showDriverModal()}
          >
            إضافة سائق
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
            placeholder="ابحث باسم السائق أو الرخصة أو الهاتف"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            style={{ minWidth: 280 }}
          />
          <Select value={statusFilter} onChange={setStatusFilter} style={{ minWidth: 170 }}>
            <Option value="all">كل الحالات</Option>
            <Option value="available">متاح</Option>
            <Option value="on_journey">في مشوار</Option>
            <Option value="leave">إجازة</Option>
            <Option value="sick_leave">إجازة مرضية</Option>
          </Select>
          <Tag color="blue">{filteredDrivers.length} سائق</Tag>
        </div>
      </Card>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} md={12} lg={8}>
          <Card className="garage-metric-card">
            <Statistic
              title="السائقون المتاحون"
              value={availableCount}
              suffix="👤"
            />
          </Card>
        </Col>
        <Col xs={24} md={12} lg={8}>
          <Card className="garage-metric-card">
            <Statistic
              title="السائقون في مشوار"
              value={onJourneyCount}
              suffix="🛣️"
            />
          </Card>
        </Col>
        <Col xs={24} md={12} lg={8}>
          <Card className="garage-metric-card">
            <Statistic
              title="السائقون في إجازة"
              value={leaveCount}
              suffix="📅"
            />
          </Card>
        </Col>
      </Row>

      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap', marginBottom: 16 }}>
          <h2 style={{ margin: 0 }}>السائقون المسجلون</h2>
          <Space.Compact>
            <Button type={viewMode === 'cards' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('cards')}>
              عرض أيقونات
            </Button>
            <Button type={viewMode === 'table' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('table')}>
              عرض جدول
            </Button>
          </Space.Compact>
        </div>
        {loading ? (
          <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
        ) : filteredDrivers.length === 0 ? (
          <Empty description="لا يوجد سائقون مسجلون" />
        ) : viewMode === 'table' ? (
          <Table
            columns={columns}
            dataSource={filteredDrivers}
            rowKey="id"
            pagination={false}
            size="small"
            scroll={{ x: true }}
          />
        ) : (
          <>
            {drivers.some(d => d.status === 'on_journey') && (
              <Card style={{ marginBottom: 16, background: '#fffbe6', border: '1px solid #ffe58f' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <span style={{ fontSize: '20px' }}>ℹ️</span>
                  <div>
                    <strong>ملاحظة مهمة:</strong> السائقون في الرحلات الحالية لا يمكن تغيير حالتهم أو تعديلهم. 
                    <br />
                    يجب إغلاق الرحلة أولاً من صفحة "الرحلات" لتحرير السائق.
                  </div>
                </div>
              </Card>
            )}
            <Row gutter={[16, 16]}>
              {filteredDrivers.map((driver) => (
              <Col key={driver.id} xs={24} sm={12} md={8} lg={6}>
                <Card
                  className="garage-entity-card garage-driver-card"
                  hoverable
                >
                  <div className="garage-driver-card__identity">
                    <Avatar
                      src={getMediaUrl(driver.image)}
                      size={76}
                      className="garage-driver-card__avatar"
                    >
                      {driver.user?.first_name?.[0] || 'س'}
                    </Avatar>
                    <div className="garage-driver-card__name">
                      <h3 onClick={() => showDriverProfile(driver)}>
                        {[driver.user?.first_name, driver.user?.last_name].filter(Boolean).join(' ') || driver.user?.username || `سائق ${driver.id}`}
                      </h3>
                      <span>{driver.user?.username || 'من غير اسم مستخدم'}</span>
                    </div>
                    <Tag color={getStatusColor(driver.status)}>
                      <span className="status-label">{getStatusText(driver.status)}</span>
                    </Tag>
                  </div>

                  <div className="garage-entity-card__details">
                    <div>
                      <span>رقم الموبايل</span>
                      <strong>
                        {driver.user?.phone_numbers?.length
                          ? driver.user.phone_numbers.map(({ phone_number }) => phone_number).join('، ')
                          : driver.user?.phone || '—'}
                      </strong>
                    </div>
                    <div><span>رقم الرخصة</span><strong>{driver.license_number || '—'}</strong></div>
                    <div><span>الأجر الأساسي</span><strong>{Number(driver.base_salary || 0).toLocaleString('ar-EG')} ج.م</strong></div>
                    <div><span>تاريخ التعيين</span><strong>{driver.hire_date ? new Date(driver.hire_date).toLocaleDateString('ar-EG') : '—'}</strong></div>
                  </div>

                  <Space className="garage-entity-card__actions" wrap>
                    <Tooltip title="عرض ملف السائق">
                      <Button
                        size="small"
                        icon={<EyeOutlined />}
                        onClick={() => showDriverProfile(driver)}
                      />
                    </Tooltip>
                    <Tooltip title={driver.status === 'on_journey' ? 'السائق في مشوار وغير متاح للتعديل' : 'تعديل'}>
                      <Button
                        type="primary"
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => showDriverModal(driver)}
                        disabled={driver.status === 'on_journey'}
                      />
                    </Tooltip>
                    {driver.status === 'available' ? (
                      <Select
                        defaultValue={driver.status}
                        style={{ width: 85, fontSize: '12px' }}
                        onChange={(value) => handleUpdateDriverStatus(driver.id, value, driver)}
                        size="small"
                      >
                        <Option value="leave">إجازة</Option>
                        <Option value="sick_leave">مريض</Option>
                      </Select>
                    ) : driver.status === 'on_journey' ? (
                      <Tooltip title="السائق في مشوار - أغلق المشوار أولًا">
                        <Button
                          type="dashed"
                          size="small"
                          disabled
                          title="السائق في مشوار"
                        >
                          ⏳ في مشوار
                        </Button>
                      </Tooltip>
                    ) : (
                      <Button
                        type="link"
                        size="small"
                        onClick={() => handleUpdateDriverStatus(driver.id, 'available', driver)}
                      >
                        ← متاح
                      </Button>
                    )}
                  </Space>
                </Card>
              </Col>
            ))}
          </Row>
          </>
        )}
      </div>

      {/* Create/Edit Driver Modal */}
      <Modal
        title={selectedDriver ? 'تعديل بيانات السائق' : 'إضافة سائق جديد'}
        open={modalVisible}
        onCancel={() => {
          setModalVisible(false);
          form.resetFields();
          setSelectedDriver(null);
          setDriverImage(null);
          setLicenseImage(null);
          setNationalIdImage(null);
        }}
        footer={null}
        width={600}
        maskClosable={false}
        keyboard={false}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleCreateOrUpdateDriver}
        >
          <Form.Item label={selectedDriver?.image ? 'استبدال صورة السائق' : 'صورة السائق'}>
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setDriverImage(event.target.files?.[0] || null)}
            />
            {selectedDriver?.image && <Image src={getMediaUrl(selectedDriver.image)} width={48} height={48} style={{ objectFit: 'cover' }} />}
          </Form.Item>
          <Form.Item label={selectedDriver?.license_image ? 'استبدال صورة رخصة القيادة' : 'صورة رخصة القيادة'}>
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setLicenseImage(event.target.files?.[0] || null)}
            />
            {selectedDriver?.license_image && <Image src={getMediaUrl(selectedDriver.license_image)} width={48} height={48} style={{ objectFit: 'cover' }} />}
          </Form.Item>
          <Form.Item label={selectedDriver?.national_id_image ? 'استبدال صورة البطاقة' : 'صورة البطاقة'}>
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setNationalIdImage(event.target.files?.[0] || null)}
            />
            {selectedDriver?.national_id_image && <Image src={getMediaUrl(selectedDriver.national_id_image)} width={48} height={48} style={{ objectFit: 'cover' }} />}
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="first_name"
                label="الاسم الأول"
                rules={[{ required: true, message: 'الرجاء إدخال الاسم الأول' }]}
              >
                <Input placeholder="الاسم الأول" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="last_name"
                label="الاسم الأخير"
                rules={[{ required: true, message: 'الرجاء إدخال الاسم الأخير' }]}
              >
                <Input placeholder="الاسم الأخير" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={24}>
              <Form.Item
                name="national_id"
                label="الرقم القومي"
                rules={[
                  { required: true, message: 'الرجاء إدخال الرقم القومي' },
                  { pattern: /^[0-9]{14}$/, message: 'يجب أن يتكون الرقم القومي من 14 رقمًا صحيحًا' },
                ]}
              >
                <Input placeholder="14 رقمًا" maxLength={14} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={24}>
              <Form.Item name="email" label="البريد الإلكتروني">
                <Input type="email" placeholder="البريد الإلكتروني" />
              </Form.Item>
            </Col>
          </Row>
          <Form.List name="phone_numbers">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...restField }, index) => (
                  <Row gutter={8} key={key} align="middle">
                    <Col flex="auto">
                      <Form.Item
                        {...restField}
                        name={name}
                        label={index === 0 ? 'رقم الهاتف الأساسي' : `رقم هاتف إضافي ${index}`}
                        rules={[
                          { required: true, message: 'أدخل رقم الهاتف' },
                          { pattern: /^[0-9]{11}$/, message: 'يجب أن يتكون الهاتف من 11 رقمًا صحيحًا' },
                        ]}
                      >
                        <Input placeholder="11 رقمًا" maxLength={11} />
                      </Form.Item>
                    </Col>
                    {fields.length > 1 && (
                      <Col>
                        <Button danger onClick={() => remove(name)}>حذف</Button>
                      </Col>
                    )}
                  </Row>
                ))}
                <Button type="dashed" onClick={() => add('')} block icon={<PlusOutlined />}>
                  إضافة رقم هاتف
                </Button>
              </>
            )}
          </Form.List>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="license_number"
                label="رقم رخصة السائق"
                rules={[{ required: true, message: 'الرجاء إدخال رقم الرخصة' }]}
              >
                <Input placeholder="رقم الرخصة" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="license_expiry"
                label="تاريخ انتهاء الرخصة"
                rules={[{ required: true, message: 'الرجاء إدخال تاريخ انتهاء الرخصة' }]}
              >
                <Input type="date" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="hire_date"
                label="تاريخ التوظيف"
                rules={[{ required: true, message: 'الرجاء إدخال تاريخ التوظيف' }]}
              >
                <Input type="date" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="base_salary"
                label="الراتب الأساسي"
                rules={[{ required: true, message: 'الرجاء إدخال الراتب الأساسي' }]}
              >
                <Input type="number" addonAfter="ج.م" placeholder="الراتب الأساسي" />
              </Form.Item>
            </Col>
          </Row>
          {selectedDriver && (
            <Form.Item
              name="status"
              label="الحالة"
              rules={[{ required: true, message: 'الرجاء اختيار الحالة' }]}
            >
              <Select>
                <Option value="available">متاح</Option>
                <Option value="on_journey">في مشوار</Option>
                <Option value="leave">إجازة</Option>
                <Option value="sick_leave">إجازة مرضية</Option>
              </Select>
            </Form.Item>
          )}
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {selectedDriver ? 'تحديث' : 'إضافة'}
              </Button>
              <Button onClick={() => {
                setModalVisible(false);
                form.resetFields();
                setSelectedDriver(null);
                setDriverImage(null);
                setLicenseImage(null);
                setNationalIdImage(null);
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        width={900}
        title="ملف السائق"
        open={driverProfileVisible}
        onCancel={() => setDriverProfileVisible(false)}
        footer={null}
        maskClosable={false}
        keyboard={false}
      >
        {selectedDriverProfile && (
          <>
            <Row gutter={[16, 16]} align="middle" style={{ marginBottom: 16 }}>
              <Col span={6}>
                {selectedDriverProfile.image ? (
                  <Image
                    src={getMediaUrl(selectedDriverProfile.image)}
                    alt={`السائق ${selectedDriverProfile.user?.first_name || ''}`}
                    width={96}
                    height={96}
                    style={{ objectFit: 'cover', borderRadius: '50%' }}
                  />
                ) : (
                  <Avatar size={96} style={{ background: '#0f172a' }}>
                    {selectedDriverProfile.user?.first_name?.[0] || 'س'}
                  </Avatar>
                )}
              </Col>
              <Col span={18}>
                <div style={{ fontSize: 28, fontWeight: 800 }}>{selectedDriverProfile.user?.first_name || ''} {selectedDriverProfile.user?.last_name || ''}</div>
                <div style={{ color: '#64748b', marginTop: 4 }}>كود السائق: DR-{selectedDriverProfile.id || '001'}</div>
                <div style={{ marginTop: 8 }}><Tag color={getStatusColor(selectedDriverProfile.status)}>{getStatusText(selectedDriverProfile.status)}</Tag></div>
              </Col>
            </Row>

            <Tabs items={driverTabs} defaultActiveKey="data" />
          </>
        )}
      </Modal>
    </>
  );
};

export default Drivers;
