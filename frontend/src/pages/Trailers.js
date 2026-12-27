import React, { useState, useEffect, useCallback } from 'react';
import {
  Button,
  Space,
  Form,
  Input,
  InputNumber,
  Select,
  Card,
  Tag,
  message,
  Popconfirm,
  Row,
  Col,
  Table,
  Descriptions,
  Spin,
  Empty,
  Tooltip,
  Image,
} from 'antd';
import Modal from '../components/AppModal';
import {
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
  EyeOutlined,
} from '@ant-design/icons';
import { vehicleAPI, branchAPI } from '../services/api';
import '../styles/professional.css';

const { Option } = Select;

const Trailers = ({ user }) => {
  const [trailers, setTrailers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [initialDataLoading, setInitialDataLoading] = useState(true);
  const [viewMode, setViewMode] = useState('cards');
  const [modalVisible, setModalVisible] = useState(false);
  const [detailModalVisible, setDetailModalVisible] = useState(false);
  const [selectedTrailer, setSelectedTrailer] = useState(null);
  const [form] = Form.useForm();
  const [branches, setBranches] = useState([]);
  const [editingId, setEditingId] = useState(null);
  const [trailerImage, setTrailerImage] = useState(null);
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  // Fetch trailers
  const fetchTrailers = useCallback(async () => {
    setLoading(true);
    try {
      const response = await vehicleAPI.getTrailers();
      setTrailers(response.data.results || response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في جلب المقاطير';
      message.error(errorMsg);
      console.error('Failed to fetch trailers:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Fetch initial data
  const fetchInitialData = useCallback(async () => {
    setInitialDataLoading(true);
    try {
      const [branchesRes, trailersRes] = await Promise.all([
        branchAPI.getBranches(),
        vehicleAPI.getTrailers(),
      ]);
      
      setBranches(branchesRes.data.results || branchesRes.data);
      setTrailers(trailersRes.data.results || trailersRes.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب البيانات';
      message.error(errorMsg);
      console.error('Failed to fetch initial data:', error);
    } finally {
      setInitialDataLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchInitialData();
  }, [fetchInitialData]);

  // Add or update trailer
  const handleSaveTrailer = useCallback(async (values) => {
    try {
      const trailerData = trailerImage ? { ...values, image: trailerImage } : values;
      if (editingId) {
        // Update existing trailer
        await vehicleAPI.updateTrailer(editingId, trailerData);
        message.success('تم تحديث المقطورة بنجاح ✅');
      } else {
        // Create new trailer
        await vehicleAPI.createTrailer(trailerData);
        message.success('تم إضافة المقطورة بنجاح ✅');
      }
      setModalVisible(false);
      form.resetFields();
      setEditingId(null);
      setTrailerImage(null);
      fetchTrailers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في حفظ المقطورة';
      message.error(errorMsg);
      console.error('Error saving trailer:', error);
    }
  }, [editingId, trailerImage, form, fetchTrailers]);

  // Show edit modal
  const handleEdit = (trailer) => {
    setEditingId(trailer.id);
    setTrailerImage(null);
    form.setFieldsValue(trailer);
    setModalVisible(true);
  };

  // Show detail modal
  const handleShowDetail = (trailer) => {
    setSelectedTrailer(trailer);
    setDetailModalVisible(true);
  };

  // Delete trailer
  const handleDelete = useCallback(async (id) => {
    try {
      await vehicleAPI.deleteTrailer(id);
      message.success('تم حذف المقطورة بنجاح');
      fetchTrailers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || 'فشل في حذف المقطورة';
      message.error(errorMsg);
      console.error('Error deleting trailer:', error);
    }
  }, [fetchTrailers]);

  const getStatusColor = (status) => {
    const colorMap = {
      'available': 'success',
      'in_journey': 'processing',
      'in_maintenance': 'warning',
      'broken': 'error',
    };
    return colorMap[status] || 'default';
  };

  const getStatusDisplay = (status) => {
    const displayMap = {
      'available': 'متاحة',
      'in_journey': 'في رحلة',
      'in_maintenance': 'في الصيانة',
      'broken': 'معطلة',
    };
    return displayMap[status] || status;
  };

  const columns = [
    {
      title: 'رقم اللوحة',
      dataIndex: 'plate_number',
      key: 'plate_number',
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: 'النوع',
      dataIndex: 'trailer_type',
      key: 'trailer_type',
    },
    {
      title: 'السعة (طن)',
      dataIndex: 'capacity_tons',
      key: 'capacity_tons',
      render: (value) => value || 'غير محدد',
    },
    {
      title: 'الفرع',
      dataIndex: 'branch_name',
      key: 'branch_name',
      render: (text) => text || 'بدون فرع',
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      render: (status) => (
        <Tag color={getStatusColor(status)}>
          {getStatusDisplay(status)}
        </Tag>
      ),
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, trailer) => (
        <Space size="small">
          <Tooltip title="عرض التفاصيل">
            <Button type="primary" size="small" icon={<EyeOutlined />} onClick={() => handleShowDetail(trailer)} />
          </Tooltip>
          <Tooltip title="تعديل">
            <Button type="dashed" size="small" icon={<EditOutlined />} onClick={() => handleEdit(trailer)} />
          </Tooltip>
          <Popconfirm
            title="تأكيد الحذف"
            description="هل تريد حذف هذه المقطورة؟"
            okText="نعم"
            cancelText="لا"
            onConfirm={() => handleDelete(trailer.id)}
          >
            <Tooltip title="حذف">
              <Button type="primary" danger size="small" icon={<DeleteOutlined />} />
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const filteredTrailers = trailers.filter((trailer) => {
    const search = searchText.trim().toLowerCase();
    const matchesSearch = !search || [
      trailer.plate_number,
      trailer.trailer_type,
      trailer.branch_name,
    ].some((value) => String(value || '').toLowerCase().includes(search));
    return matchesSearch && (statusFilter === 'all' || trailer.status === statusFilter);
  });

  return (
    <div>
      <div className="page-header">
        <h1>إدارة المقاطير</h1>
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
            onClick={() => {
              setEditingId(null);
              setTrailerImage(null);
              form.resetFields();
              setModalVisible(true);
            }}
          >
            مقطورة جديدة
          </Button>
        </Space>
      </div>

      <Card className="entity-filter-card" style={{ marginBottom: 16 }}>
        <div className="entity-filter-bar">
          <Input
            allowClear
            prefix="🔎"
            placeholder="ابحث برقم المقطورة أو النوع أو الفرع"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
          />
          <Select value={statusFilter} onChange={setStatusFilter} style={{ minWidth: 170 }}>
            <Option value="all">كل الحالات</Option>
            <Option value="available">متاحة</Option>
            <Option value="in_journey">في رحلة</Option>
            <Option value="in_maintenance">في الصيانة</Option>
            <Option value="broken">معطلة</Option>
          </Select>
          <Tag color="blue">{filteredTrailers.length} مقطورة</Tag>
        </div>
      </Card>

      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap', marginBottom: 16 }}>
          <h2 style={{ margin: 0 }}>قائمة المقاطير</h2>
          <Space.Compact>
            <Button type={viewMode === 'cards' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('cards')}>
              أيقونات
            </Button>
            <Button type={viewMode === 'table' ? 'primary' : 'default'} size="small" onClick={() => setViewMode('table')}>
              جدول
            </Button>
          </Space.Compact>
        </div>
        {initialDataLoading || loading ? (
          <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
        ) : filteredTrailers.length === 0 ? (
          <Empty description="لا توجد مقاطير" />
        ) : viewMode === 'table' ? (
          <Table
            columns={columns}
            dataSource={filteredTrailers}
            rowKey="id"
            pagination={false}
            size="small"
            scroll={{ x: true }}
          />
        ) : (
          <Row gutter={[16, 16]}>
            {filteredTrailers.map((trailer) => (
              <Col key={trailer.id} xs={24} sm={12} md={8} lg={6}>
                <Card
                  hoverable
                  style={{
                    borderRadius: '12px',
                    boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
                    transition: 'all 0.3s',
                    height: '100%',
                    display: 'flex',
                    flexDirection: 'column'
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.boxShadow = '0 8px 16px rgba(0,0,0,0.2)';
                    e.currentTarget.style.transform = 'translateY(-4px)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.boxShadow = '0 2px 8px rgba(0,0,0,0.1)';
                    e.currentTarget.style.transform = 'translateY(0)';
                  }}
                >
                  <div style={{ textAlign: 'center', marginBottom: 12 }}>
                    {trailer.image ? (
                      <Image
                        src={trailer.image}
                        alt={`المقطورة ${trailer.plate_number}`}
                        width="100%"
                        height={150}
                        style={{ objectFit: 'cover', borderRadius: 8, marginBottom: 8 }}
                      />
                    ) : (
                      <div style={{ fontSize: '48px', marginBottom: 8 }}>🚛</div>
                    )}
                    <h3 style={{ margin: '0 0 8px 0', fontSize: '18px', fontWeight: 'bold' }}>
                      {trailer.plate_number}
                    </h3>
                    <Tag color={getStatusColor(trailer.status)} style={{ marginBottom: 12 }}>
                      {getStatusDisplay(trailer.status)}
                    </Tag>
                  </div>

                  <div style={{ flex: 1 }}>
                    <div style={{ marginBottom: 8, fontSize: '13px' }}>
                      <strong style={{ color: '#1890ff' }}>
                        {trailer.trailer_type || 'نوع عام'}
                      </strong>
                    </div>

                    <div style={{ marginBottom: 8, fontSize: '12px', color: '#666' }}>
                      📦 السعة: {trailer.capacity_tons} طن
                    </div>

                    <div style={{ marginBottom: 12, fontSize: '12px', color: '#666' }}>
                      📍 الفرع: {trailer.branch_name || 'بدون فرع'}
                    </div>

                    {trailer.notes && (
                      <div style={{ marginBottom: 8, fontSize: '12px', color: '#999', overflow: 'hidden', textOverflow: 'ellipsis', maxHeight: '40px' }}>
                        📝 {trailer.notes}
                      </div>
                    )}
                  </div>

                  <Space style={{ marginTop: 12 }}>
                    <Tooltip title="عرض">
                      <Button
                        type="primary"
                        size="small"
                        icon={<EyeOutlined />}
                        onClick={() => handleShowDetail(trailer)}
                      />
                    </Tooltip>
                    <Tooltip title="تعديل">
                      <Button
                        type="dashed"
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => handleEdit(trailer)}
                      />
                    </Tooltip>
                    <Popconfirm
                      title="تأكيد الحذف"
                      description="هل تريد حذف هذه المقطورة؟"
                      okText="نعم"
                      cancelText="لا"
                      onConfirm={() => handleDelete(trailer.id)}
                    >
                      <Tooltip title="حذف">
                        <Button
                          type="primary"
                          danger
                          size="small"
                          icon={<DeleteOutlined />}
                        />
                      </Tooltip>
                    </Popconfirm>
                  </Space>
                </Card>
              </Col>
            ))}
          </Row>
        )}
      </div>

      {/* Add/Edit Trailer Modal */}
      <Modal
        title={editingId ? 'تعديل المقطورة' : 'مقطورة جديدة'}
        open={modalVisible}
        onCancel={() => {
          setModalVisible(false);
          form.resetFields();
          setEditingId(null);
          setTrailerImage(null);
        }}
        footer={null}
        width={600}
        maskClosable={false}
        keyboard={false}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSaveTrailer}
        >
          <Form.Item label="صورة المقطورة">
            {editingId && trailers.find((trailer) => trailer.id === editingId)?.image && (
              <div style={{ marginBottom: 12 }}>
                <Image
                  src={trailers.find((trailer) => trailer.id === editingId).image}
                  alt="صورة المقطورة الحالية"
                  width={160}
                />
              </div>
            )}
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setTrailerImage(event.target.files?.[0] || null)}
            />
          </Form.Item>
          {/* Row 1: Basic Info */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="plate_number"
                label="رقم لوحة المقطورة"
                rules={[
                  { required: true, message: 'الرجاء إدخال رقم اللوحة' },
                {
                  pattern: /^[\u0600-\u06FFa-zA-Z0-9]+(?:[ -][\u0600-\u06FFa-zA-Z0-9]+)*$/,
                  message: 'يجب أن يتكون رقم لوحة المقطورة من حروف وأرقام فقط',
                }
                ]}
              >
                <Input placeholder="مثال: أ ب ج 123 أو TR-123" />
              </Form.Item>
            </Col>
          </Row>

          {/* Row 2: Type and Manufacture Year */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="trailer_type"
                label="نوع المقطورة"
                rules={[{ required: true, message: 'الرجاء اختيار النوع' }]}
              >
                <Select placeholder="اختر نوع المقطورة">
                  <Option value="flatbed">منصة مسطحة</Option>
                  <Option value="container">حاوية</Option>
                  <Option value="tanker">صهريج</Option>
                  <Option value="refrigerated">مبردة</Option>
                  <Option value="platform">رافعة منصة</Option>
                  <Option value="tipper">قالبة</Option>
                  <Option value="enclosed">مغلقة</Option>
                  <Option value="livestock">نقل حيوانات</Option>
                  <Option value="other">أخرى</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                name="manufacture_year"
                label="سنة التصنيع"
                rules={[
                  { required: true, message: 'الرجاء إدخال سنة التصنيع' },
                  {
                    type: 'number',
                    min: 1980,
                    max: 2050,
                    message: 'يجب أن تكون سنة التصنيع بين 1980 و2050',
                  },
                ]}
              >
                <InputNumber
                  placeholder="مثال: 2021"
                  min={1980}
                  max={2050}
                  precision={0}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            </Col>
          </Row>

          {/* Row 3: Color and Capacity */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="color"
                label="اللون"
              >
                <Input placeholder="مثال: أحمر، أزرق" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                name="capacity_tons"
                label="السعة (طن)"
                rules={[{ required: true, message: 'الرجاء إدخال السعة' }]}
              >
                <Input type="number" placeholder="0" step="0.01" />
              </Form.Item>
            </Col>
          </Row>

          {/* Row 4: Weights */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="tare_weight"
                label="وزن الجسم الفارغ (طن)"
                rules={[{ required: true, message: 'الرجاء إدخال الوزن الفارغ' }]}
              >
                <Input type="number" placeholder="0" step="0.01" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                name="gross_weight"
                label="الوزن الإجمالي الأقصى (طن)"
                rules={[{ required: true, message: 'الرجاء إدخال الوزن الإجمالي' }]}
              >
                <Input type="number" placeholder="0" step="0.01" />
              </Form.Item>
            </Col>
          </Row>

          {/* Row 5: Tires */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="number_of_tyres"
                label="عدد الإطارات"
                rules={[{ required: true, message: 'الرجاء إدخال عدد الإطارات' }]}
              >
                <Input type="number" placeholder="8" min="2" max="20" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                name="tyre_condition"
                label="حالة الإطارات"
                rules={[{ required: true, message: 'الرجاء اختيار الحالة' }]}
              >
                <Select placeholder="اختر حالة الإطارات">
                  <Option value="excellent">ممتازة</Option>
                  <Option value="good">جيدة</Option>
                  <Option value="fair">متوسطة</Option>
                  <Option value="poor">سيئة</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>

          {/* Row 6: Condition Status */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="condition_status"
                label="حالة المقطورة"
                rules={[{ required: true, message: 'الرجاء اختيار الحالة' }]}
                initialValue="good"
              >
                <Select placeholder="اختر حالة المقطورة">
                  <Option value="excellent">ممتازة</Option>
                  <Option value="good">جيدة</Option>
                  <Option value="fair">متوسطة</Option>
                  <Option value="poor">سيئة</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                name="status"
                label="الحالة الحالية"
                initialValue="available"
                rules={[{ required: true, message: 'الرجاء اختيار الحالة' }]}
              >
                <Select placeholder="اختر الحالة">
                  <Option value="available">متاحة</Option>
                  <Option value="in_journey">في رحلة</Option>
                  <Option value="in_maintenance">في الصيانة</Option>
                  <Option value="broken">معطلة</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>

          {/* Row 7: Branch */}
          <Row gutter={16}>
            <Col xs={24}>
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
          </Row>

          {/* Row 8: Notes and Expiry Dates */}
          <Row gutter={16}>
            <Col xs={24} sm={12}>
              <Form.Item
                name="insurance_expiry"
                label="انتهاء التأمين"
              >
                <Input type="date" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                name="license_expiry"
                label="انتهاء الترخيص"
              >
                <Input type="date" />
              </Form.Item>
            </Col>
          </Row>

          {/* Row 9: Notes */}
          <Row gutter={16}>
            <Col xs={24}>
              <Form.Item
                name="notes"
                label="ملاحظات"
              >
                <Input.TextArea placeholder="أضف ملاحظات إضافية..." rows={3} />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {editingId ? 'تحديث' : 'إضافة'}
              </Button>
              <Button onClick={() => {
                setModalVisible(false);
                form.resetFields();
                setEditingId(null);
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      {/* Trailer Details Modal */}
      <Modal
        title={`تفاصيل المقطورة ${selectedTrailer?.plate_number}`}
        open={detailModalVisible}
        onCancel={() => {
          setDetailModalVisible(false);
          setSelectedTrailer(null);
        }}
        footer={null}
        width={760}
        maskClosable={false}
        keyboard={false}
      >
        {selectedTrailer && (
          <>
          {selectedTrailer.image && (
            <div style={{ textAlign: 'center', marginBottom: 16 }}>
              <Image src={selectedTrailer.image} alt={`المقطورة ${selectedTrailer.plate_number}`} width={240} />
            </div>
          )}
          <Descriptions bordered column={2}>
            <Descriptions.Item label="رقم اللوحة">
              {selectedTrailer.plate_number}
            </Descriptions.Item>
            <Descriptions.Item label="النوع">
              {selectedTrailer.trailer_type_display || selectedTrailer.trailer_type || '-'}
            </Descriptions.Item>
            <Descriptions.Item label="سنة التصنيع">{selectedTrailer.manufacture_year || '-'}</Descriptions.Item>
            <Descriptions.Item label="اللون">{selectedTrailer.color || '-'}</Descriptions.Item>
            <Descriptions.Item label="السعة">
              {selectedTrailer.capacity_tons} طن
            </Descriptions.Item>
            <Descriptions.Item label="وزن الجسم الفارغ">{selectedTrailer.tare_weight || 0} طن</Descriptions.Item>
            <Descriptions.Item label="الوزن الإجمالي الأقصى">{selectedTrailer.gross_weight || 0} طن</Descriptions.Item>
            <Descriptions.Item label="عدد الإطارات">{selectedTrailer.number_of_tyres || '-'}</Descriptions.Item>
            <Descriptions.Item label="حالة الإطارات">{selectedTrailer.tyre_condition_display || selectedTrailer.tyre_condition || '-'}</Descriptions.Item>
            <Descriptions.Item label="حالة المقطورة">{selectedTrailer.condition_status_display || selectedTrailer.condition_status || '-'}</Descriptions.Item>
            <Descriptions.Item label="الحالة">
              <Tag color={
                selectedTrailer.status === 'available' ? 'green' :
                selectedTrailer.status === 'in_journey' ? 'blue' :
                selectedTrailer.status === 'in_maintenance' ? 'orange' : 'red'
              }>
                {selectedTrailer.status_display}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="الفرع">
              {selectedTrailer.branch_name || '-'}
            </Descriptions.Item>
            <Descriptions.Item label="رقم بوليصة التأمين">{selectedTrailer.insurance_number || '-'}</Descriptions.Item>
            <Descriptions.Item label="انتهاء التأمين">{selectedTrailer.insurance_expiry || '-'}</Descriptions.Item>
            <Descriptions.Item label="انتهاء الترخيص">{selectedTrailer.license_expiry || '-'}</Descriptions.Item>
            <Descriptions.Item label="آخر صيانة">{selectedTrailer.last_maintenance_date || '-'}</Descriptions.Item>
            <Descriptions.Item label="الصيانة التالية">{selectedTrailer.next_maintenance_date || '-'}</Descriptions.Item>
            <Descriptions.Item label="آخر فحص">{selectedTrailer.last_inspection_date || '-'}</Descriptions.Item>
            <Descriptions.Item label="الملاحظات" span={2}>
              {selectedTrailer.notes || '-'}
            </Descriptions.Item>
            <Descriptions.Item label="تاريخ الإنشاء">
              {new Date(selectedTrailer.created_at).toLocaleDateString('ar-EG')}
            </Descriptions.Item>
          </Descriptions>
          </>
        )}
      </Modal>
    </div>
  );
};

export default Trailers;
