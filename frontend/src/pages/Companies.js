import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import Modal from '../components/AppModal';
import {
  Button,
  Space,
  Form,
  Input,
  Card,
  message,
  Tabs,
  Row,
  Col,
  InputNumber,
  Select,
  Spin,
  Empty,
  Statistic,
  Tag,
  Tooltip,
  Image,
  Descriptions,
} from 'antd';
import {
  PlusOutlined,
  EditOutlined,
  EyeOutlined,
  SettingOutlined,
  SearchOutlined,
  MinusCircleOutlined,
} from '@ant-design/icons';
import { companyAPI, fetchAllPages } from '../services/api';
import './Companies.css';

const { TabPane } = Tabs;

const Companies = ({ user }) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedTab = searchParams.get('tab') === 'routes' ? 'routes' : 'companies';
  const [companies, setCompanies] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [companyModalVisible, setCompanyModalVisible] = useState(false);
  const [routeModalVisible, setRouteModalVisible] = useState(false);
  const [selectedCompany, setSelectedCompany] = useState(null);
  const [viewedCompany, setViewedCompany] = useState(null);
  const [expandedCompany, setExpandedCompany] = useState(null);
  const [expandedRoutes, setExpandedRoutes] = useState([]);
  const [expandedRoutesLoading, setExpandedRoutesLoading] = useState(false);
  const [selectedRoute, setSelectedRoute] = useState(null);
  const [companyImage, setCompanyImage] = useState(null);
  const [activeTab, setActiveTab] = useState(requestedTab);
  const [routeSearch, setRouteSearch] = useState('');
  const [routeCompanyFilter, setRouteCompanyFilter] = useState('all');
  const [routeFromFilter, setRouteFromFilter] = useState('all');
  const [routeStatusFilter, setRouteStatusFilter] = useState('all');
  const [routeDistanceSort, setRouteDistanceSort] = useState('desc');
  const [companyForm] = Form.useForm();
  const [routeForm] = Form.useForm();

  // Fetch companies
  const fetchCompanies = useCallback(async () => {
    setLoading(true);
    try {
      const response = await companyAPI.getCompanies();
      setCompanies(response.data.results || response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب الشركات';
      message.error(errorMsg);
      console.error('Error fetching companies:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Fetch routes
  const fetchRoutes = useCallback(async () => {
    setLoading(true);
    try {
      const allRoutes = await fetchAllPages((params) => companyAPI.getAllRoutes(params));
      setRoutes(allRoutes);
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في جلب الخطوط';
      message.error(errorMsg);
      console.error('Error fetching routes:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const tab = searchParams.get('tab') === 'routes' ? 'routes' : 'companies';
    setActiveTab(tab);
  }, [searchParams]);

  useEffect(() => {
    if (activeTab === 'companies') {
      fetchCompanies();
    } else {
      fetchRoutes();
    }
  }, [activeTab, fetchCompanies, fetchRoutes]);

  // Handle create or update company
  const handleCreateOrUpdateCompany = useCallback(async (values) => {
    try {
      const companyData = companyImage ? { ...values, image: companyImage } : values;
      if (selectedCompany) {
        await companyAPI.updateCompany(selectedCompany.id, companyData);
        message.success('تم تحديث بيانات الشركة بنجاح');
      } else {
        await companyAPI.createCompany(companyData);
        message.success('تم إضافة الشركة بنجاح');
      }
      setCompanyModalVisible(false);
      companyForm.resetFields();
      setSelectedCompany(null);
      setCompanyImage(null);
      await fetchCompanies();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في حفظ بيانات الشركة';
      message.error(errorMsg);
      console.error('Error saving company:', error);
    }
  }, [selectedCompany, companyImage, companyForm, fetchCompanies]);

  // Handle create or update route
  const handleCreateOrUpdateRoute = useCallback(async (values) => {
    try {
      if (selectedRoute) {
        await companyAPI.updateRoute(selectedRoute.id, values);
        message.success('تم تحديث بيانات الخط بنجاح');
      } else {
        await companyAPI.createRoute(values);
        message.success('تم إضافة الخط بنجاح');
      }
      setRouteModalVisible(false);
      routeForm.resetFields();
      setSelectedRoute(null);
      await fetchRoutes();
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'فشل في حفظ بيانات الخط';
      message.error(errorMsg);
      console.error('Error saving route:', error);
    }
  }, [selectedRoute, routeForm, fetchRoutes]);

  // Show company modal
  const showCompanyModal = useCallback((company = null) => {
    setSelectedCompany(company);
    setCompanyImage(null);
    if (company) {
      companyForm.setFieldsValue(company);
    } else {
      companyForm.resetFields();
    }
    setCompanyModalVisible(true);
  }, [companyForm]);

  // Show route modal
  const showRouteModal = useCallback((route = null) => {
    setSelectedRoute(route);
    if (route) {
      routeForm.setFieldsValue(route);
    } else {
      routeForm.resetFields();
    }
    setRouteModalVisible(true);
  }, [routeForm]);

  const toggleCompanyRoutes = useCallback(async (company) => {
    if (expandedCompany?.id === company.id) {
      setExpandedCompany(null);
      setExpandedRoutes([]);
      return;
    }
    setExpandedCompany(company);
    setExpandedRoutesLoading(true);
    try {
      const response = await companyAPI.getRoutes(company.id);
      setExpandedRoutes(response.data.results || response.data || []);
    } catch (error) {
      message.error('فشل في جلب خطوط الشركة');
      setExpandedRoutes([]);
    } finally {
      setExpandedRoutesLoading(false);
    }
  }, [expandedCompany]);

  const filteredRoutes = routes
    .filter((route) => {
      const searchTerm = routeSearch.trim().toLocaleLowerCase();
      const matchesSearch = !searchTerm || [
        route.company_name,
        route.from_location,
        route.to_location,
      ].some((value) => String(value || '').toLocaleLowerCase().includes(searchTerm));
      const matchesCompany = routeCompanyFilter === 'all' || route.company_name === routeCompanyFilter;
      const matchesStartLocation = routeFromFilter === 'all' || route.from_location === routeFromFilter;
      const matchesStatus = routeStatusFilter === 'all'
        || (routeStatusFilter === 'active' ? Boolean(route.is_active) : !route.is_active);

      return matchesSearch && matchesCompany && matchesStartLocation && matchesStatus;
    })
    .sort((left, right) => {
      const distanceDifference = (Number(left.distance_km) || 0) - (Number(right.distance_km) || 0);
      return routeDistanceSort === 'desc' ? -distanceDifference : distanceDifference;
    });
  const routeCompanies = [...new Set(routes.map((route) => route.company_name).filter(Boolean))].sort();
  const routeStartLocations = [...new Set(routes.map((route) => route.from_location).filter(Boolean))].sort();
  const totalRouteDistance = routes.reduce((sum, route) => sum + (Number(route.distance_km) || 0), 0);

  return (
    <div>
      <div className="page-header">
        <h1>🏢 إدارة الشركات والموردين</h1>
        <Space>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => showCompanyModal()}
          >
            إضافة شركة
          </Button>
          <Button
            icon={<PlusOutlined />}
            onClick={() => showRouteModal()}
          >
            إضافة خط
          </Button>
        </Space>
      </div>

      <Tabs activeKey={activeTab} onChange={(tab) => setSearchParams({ tab })}>
        {/* ========== COMPANIES TAB ========== */}
        <TabPane tab="🏢 الشركات" key="companies">
          {/* Statistics Cards */}
          <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
            <Col xs={24} md={12} lg={8}>
              <Card
                style={{
                  textAlign: 'center',
                  background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
                  color: '#fff',
                  borderRadius: '8px',
                }}
              >
                <Statistic
                  title={<span style={{ color: '#fff' }}>إجمالي الشركات</span>}
                  value={companies.length}
                  suffix="🏢"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
            <Col xs={24} md={12} lg={8}>
              <Card
                style={{
                  textAlign: 'center',
                  background: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)',
                  color: '#fff',
                  borderRadius: '8px',
                }}
              >
                <Statistic
                  title={<span style={{ color: '#fff' }}>الشركات النشطة</span>}
                  value={companies.filter(c => c.is_active).length}
                  suffix="✅"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
            <Col xs={24} md={12} lg={8}>
              <Card
                style={{
                  textAlign: 'center',
                  background: 'linear-gradient(135deg, #fa709a 0%, #fee140 100%)',
                  color: '#fff',
                  borderRadius: '8px',
                }}
              >
                <Statistic
                  title={<span style={{ color: '#fff' }}>إجمالي الخطوط</span>}
                  value={routes.length}
                  suffix="🛣️"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
          </Row>

          {/* Companies Cards */}
          {loading ? (
            <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
          ) : companies.length === 0 ? (
            <Empty description="لا توجد شركات" />
          ) : (
            <Row gutter={[16, 16]}>
              {companies.map((company) => (
                <Col key={company.id} xs={24} sm={12} md={8} lg={6}>
                  <Card
                    hoverable
                    style={{
                      borderRadius: '12px',
                      boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
                      transition: 'all 0.3s',
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      border: company.is_active ? '2px solid #52c41a' : '2px solid #f5222d',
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
                      {company.image ? (
                        <Image
                          src={company.image}
                          alt={`شعار ${company.name}`}
                          width={96}
                          height={96}
                          style={{ objectFit: 'contain', marginBottom: 8 }}
                          preview={false}
                        />
                      ) : (
                        <div style={{ fontSize: '48px', marginBottom: 8 }}>🏢</div>
                      )}
                      <h3 style={{ margin: '0 0 8px 0', fontSize: '18px', fontWeight: 'bold' }}>
                        {company.name}
                      </h3>
                      <Tag color={company.is_active ? 'success' : 'error'} style={{ marginBottom: 12 }}>
                        {company.is_active ? '✅ نشط' : '❌ غير نشط'}
                      </Tag>
                    </div>

                    <div style={{ flex: 1 }}>
                      <div style={{ marginBottom: 8, fontSize: '13px' }}>
                        <strong style={{ color: '#1890ff' }}>المسؤول:</strong> {company.contact_person}
                      </div>
                      <div style={{ marginBottom: 6, fontSize: '12px', color: '#666' }}>
                        📞 {company.phone}
                      </div>
                      <div style={{ marginBottom: 6, fontSize: '12px', color: '#666' }}>
                        📍 {company.address?.substring(0, 50) || 'N/A'}
                      </div>
                      <div style={{ marginBottom: 12, fontSize: '12px', color: '#666' }}>
                        🛣️ عدد الخطوط: <strong>{company.routes_count || 0}</strong>
                      </div>
                    </div>

                    <Space style={{ marginTop: 12 }}>
                      <Tooltip title="عرض بيانات الشركة">
                        <Button
                          size="small"
                          icon={<EyeOutlined />}
                          onClick={() => setViewedCompany(company)}
                        />
                      </Tooltip>
                      <Tooltip title="تعديل">
                        <Button
                          type="primary"
                          size="small"
                          icon={<EditOutlined />}
                          onClick={() => showCompanyModal(company)}
                        />
                      </Tooltip>
                      <Tooltip title="عرض الخطوط">
                        <Button
                          type="dashed"
                          size="small"
                          icon={<SettingOutlined />}
                          onClick={() => toggleCompanyRoutes(company)}
                        />
                      </Tooltip>
                    </Space>
                  </Card>
                </Col>
              ))}
            </Row>
          )}
          {expandedCompany && (
            <Card title={`خطوط ${expandedCompany.name}`} style={{ marginTop: 24 }}>
              {expandedRoutesLoading ? <Spin /> : expandedRoutes.length === 0 ? <Empty description="لا توجد خطوط لهذه الشركة" /> : (
                <Row gutter={[12, 12]}>
                  {expandedRoutes.map((route) => (
                    <Col xs={24} md={12} lg={8} key={route.id}>
                      <Card size="small" style={{ borderInlineStart: '4px solid #1677ff' }}>
                        <strong>{route.from_location} → {route.to_location}</strong>
                        <div style={{ color: '#666', marginTop: 8 }}>{route.distance_km} كم</div>
                        <div style={{ color: '#1677ff', marginTop: 4 }}>{route.fixed_salary} ج.م للسائق</div>
                      </Card>
                    </Col>
                  ))}
                </Row>
              )}
            </Card>
          )}
        </TabPane>

        {/* ========== ROUTES TAB ========== */}
        <TabPane tab="🛣️ الخطوط" key="routes">
          <div className="routes-content">
          {/* Routes Statistics */}
          <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
            <Col xs={24} md={12} lg={8}>
              <Card
                style={{
                  textAlign: 'center',
                  background: 'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)',
                  color: '#fff',
                  borderRadius: '8px',
                }}
              >
                <Statistic
                  title={<span style={{ color: '#fff' }}>إجمالي الخطوط</span>}
                  value={routes.length}
                  suffix="🛣️"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
            <Col xs={24} md={12} lg={8}>
              <Card
                style={{
                  textAlign: 'center',
                  background: 'linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)',
                  color: '#fff',
                  borderRadius: '8px',
                }}
              >
                <Statistic
                  title={<span style={{ color: '#fff' }}>الخطوط النشطة</span>}
                  value={routes.filter(r => r.is_active).length}
                  suffix="✅"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
            <Col xs={24} md={12} lg={8}>
              <Card
                style={{
                  textAlign: 'center',
                  background: 'linear-gradient(135deg, #fa709a 0%, #fee140 100%)',
                  color: '#fff',
                  borderRadius: '8px',
                }}
              >
                <Statistic
                  title={<span style={{ color: '#fff' }}>المسافة الإجمالية</span>}
                  value={totalRouteDistance}
                  suffix="كم"
                  valueStyle={{ color: '#fff', fontSize: '32px' }}
                />
              </Card>
            </Col>
          </Row>

          <div className="routes-toolbar">
            <Input
              allowClear
              className="routes-toolbar__search"
              prefix={<SearchOutlined />}
              placeholder="ابحث عن شركة أو نقطة انطلاق أو وجهة"
              value={routeSearch}
              onChange={(event) => setRouteSearch(event.target.value)}
            />
            <Select
              className="routes-toolbar__filter"
              value={routeCompanyFilter}
              onChange={setRouteCompanyFilter}
              aria-label="تصفية حسب الشركة"
              options={[
                { value: 'all', label: 'كل الشركات' },
                ...routeCompanies.map((companyName) => ({ value: companyName, label: companyName })),
              ]}
            />
            <Select
              className="routes-toolbar__filter"
              value={routeFromFilter}
              onChange={setRouteFromFilter}
              aria-label="تصفية حسب نقطة بداية المسار"
              options={[
                { value: 'all', label: 'كل نقاط البداية' },
                ...routeStartLocations.map((location) => ({ value: location, label: location })),
              ]}
            />
            <Select
              className="routes-toolbar__filter"
              value={routeStatusFilter}
              onChange={setRouteStatusFilter}
              aria-label="تصفية حسب حالة الخط"
              options={[
                { value: 'all', label: 'كل الحالات' },
                { value: 'active', label: 'الخطوط النشطة' },
                { value: 'inactive', label: 'الخطوط غير النشطة' },
              ]}
            />
            <Select
              className="routes-toolbar__sort"
              value={routeDistanceSort}
              onChange={setRouteDistanceSort}
              aria-label="ترتيب حسب المسافة الإجمالية"
              options={[
                { value: 'desc', label: 'المسافة: من الأكبر للأصغر' },
                { value: 'asc', label: 'المسافة: من الأصغر للأكبر' },
              ]}
            />
            <span className="routes-toolbar__count">{filteredRoutes.length} من {routes.length} خط</span>
          </div>

          {/* Routes Cards */}
          {loading ? (
            <Spin style={{ display: 'flex', justifyContent: 'center', padding: '40px 0' }} />
          ) : filteredRoutes.length === 0 ? (
            <Empty description={routes.length ? 'لا توجد خطوط تطابق عوامل التصفية' : 'لا توجد خطوط'} />
          ) : (
            <Row gutter={[16, 16]} className="routes-list">
              {filteredRoutes.map((route) => (
                <Col key={route.id} xs={24} sm={12} md={8} lg={6}>
                  <Card
                    hoverable
                    className={`route-card ${route.is_active ? 'route-card--active' : 'route-card--inactive'}`}
                  >
                    <div className="route-card__header">
                      <div className="route-card__icon">🛣️</div>
                      <h3 className="route-card__company">
                        {route.company_name}
                      </h3>
                      <Tag color={route.is_active ? 'success' : 'error'}>
                        {route.is_active ? '✅ نشط' : '❌ غير نشط'}
                      </Tag>
                    </div>

                    <div className="route-card__details">
                      <div className="route-card__path">
                        <strong>المسار</strong>
                        <span>{route.from_location} ← {route.to_location}</span>
                      </div>
                      <div className="route-card__metric route-card__metric--distance">
                        <span>المسافة الإجمالية</span>
                        <strong>{Number(route.distance_km) || 0} كم</strong>
                      </div>
                      <div className="route-card__metric">
                        <span>الراتب الثابت</span>
                        <strong>{route.fixed_salary} ج.م</strong>
                      </div>
                      <div className="route-card__metric">
                        <span>راتب الحمولة بالطن</span>
                        <strong>{route.salary_per_ton || 0} ج.م</strong>
                      </div>
                      <div className="route-card__metric">
                        <span>راتب 24 بالته</span>
                        <strong>{route.salary_24_pallet || 0} ج.م</strong>
                      </div>
                      <div className="route-card__metric">
                        <span>راتب 26 بالته</span>
                        <strong>{route.salary_26_pallet || 0} ج.م</strong>
                      </div>
                      <div className="route-card__metric">
                        <span>راتب 28 بالته</span>
                        <strong>{route.salary_28_pallet || 0} ج.م</strong>
                      </div>
                      <div className="route-card__metric">
                        <span>النولون</span>
                        <strong>{route.nollon || 0} ج.م</strong>
                      </div>
                    </div>

                    <Space className="route-card__actions">
                      <Tooltip title="تعديل">
                        <Button
                          type="primary"
                          size="small"
                          icon={<EditOutlined />}
                          onClick={() => showRouteModal(route)}
                        />
                      </Tooltip>
                    </Space>
                  </Card>
                </Col>
              ))}
            </Row>
          )}
          </div>
        </TabPane>
      </Tabs>

      <Modal
        title={`بيانات الشركة: ${viewedCompany?.name || ''}`}
        open={Boolean(viewedCompany)}
        onCancel={() => setViewedCompany(null)}
        footer={null}
        width={640}
        maskClosable={false}
        keyboard={false}
      >
        {viewedCompany && (
          <>
            <div style={{ textAlign: 'center', marginBottom: 20 }}>
              {viewedCompany.image ? (
                <Image
                  src={viewedCompany.image}
                  alt={`شعار ${viewedCompany.name}`}
                  width={180}
                  height={140}
                  style={{ objectFit: 'contain' }}
                />
              ) : (
                <div style={{ fontSize: 72 }}>🏢</div>
              )}
            </div>
            <Descriptions bordered column={1}>
              <Descriptions.Item label="اسم الشركة">{viewedCompany.name}</Descriptions.Item>
              <Descriptions.Item label="الشخص المسؤول">{viewedCompany.contact_person || '—'}</Descriptions.Item>
              <Descriptions.Item label="الهاتف">{viewedCompany.phone || '—'}</Descriptions.Item>
              <Descriptions.Item label="العنوان">{viewedCompany.address || '—'}</Descriptions.Item>
              <Descriptions.Item label="الحالة">{viewedCompany.is_active ? 'نشطة' : 'غير نشطة'}</Descriptions.Item>
              <Descriptions.Item label="عدد الخطوط">{viewedCompany.routes_count || 0}</Descriptions.Item>
            </Descriptions>
          </>
        )}
      </Modal>

      {/* Company Modal */}
      <Modal
        title={selectedCompany ? 'تعديل بيانات الشركة' : 'إضافة شركة جديدة'}
        open={companyModalVisible}
        onCancel={() => {
          setCompanyModalVisible(false);
          companyForm.resetFields();
          setSelectedCompany(null);
          setCompanyImage(null);
        }}
        footer={null}
        width={600}
      >
        <Form
          form={companyForm}
          layout="vertical"
          onFinish={handleCreateOrUpdateCompany}
        >
          <Form.Item label="شعار الشركة">
            {selectedCompany?.image && (
              <div style={{ marginBottom: 12 }}>
                <Image src={selectedCompany.image} alt={`شعار ${selectedCompany.name}`} width={120} />
              </div>
            )}
            <Input
              type="file"
              accept="image/*"
              onChange={(event) => setCompanyImage(event.target.files?.[0] || null)}
            />
          </Form.Item>
          <Form.Item
            name="name"
            label="اسم الشركة"
            rules={[{ required: true, message: 'الرجاء إدخال اسم الشركة' }]}
          >
            <Input placeholder="اسم الشركة" />
          </Form.Item>
          <Form.Item
            name="contact_person"
            label="الشخص المسؤول"
            rules={[{ required: true, message: 'الرجاء إدخال الشخص المسؤول' }]}
          >
            <Input placeholder="الشخص المسؤول" />
          </Form.Item>
          <Form.Item
            name="phone"
            label="هاتف الشركة"
            rules={[{ required: true, message: 'الرجاء إدخال هاتف الشركة' }]}
          >
            <Input placeholder="هاتف الشركة" />
          </Form.Item>
          <Form.List name="responsibles">
            {(fields, { add, remove }) => (
              <div style={{ marginBottom: 16 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <strong>مسؤولو الشركة الإضافيون</strong>
                  <Button type="dashed" icon={<PlusOutlined />} onClick={() => add({ is_primary: false, is_active: true })}>إضافة مسؤول</Button>
                </div>
                {fields.map(({ key, name, ...field }) => (
                  <Card key={key} size="small" style={{ marginBottom: 8, background: '#f8fbff' }} extra={<Button type="text" danger icon={<MinusCircleOutlined />} onClick={() => remove(name)} />}>
                    <Row gutter={12}>
                      <Col span={8}>
                        <Form.Item {...field} name={[name, 'name']} label="الاسم" rules={[{ required: true, message: 'اسم المسؤول مطلوب' }]}>
                          <Input placeholder="اسم المسؤول" />
                        </Form.Item>
                      </Col>
                      <Col span={8}>
                        <Form.Item {...field} name={[name, 'job_title']} label="الوظيفة" rules={[{ required: true, message: 'الوظيفة مطلوبة' }]}>
                          <Input placeholder="الوظيفة" />
                        </Form.Item>
                      </Col>
                      <Col span={8}>
                        <Form.Item {...field} name={[name, 'phone']} label="رقم التليفون" rules={[{ required: true, message: 'رقم التليفون مطلوب' }]}>
                          <Input placeholder="رقم التليفون" />
                        </Form.Item>
                      </Col>
                    </Row>
                  </Card>
                ))}
                {fields.length === 0 && <div style={{ color: '#8c8c8c', textAlign: 'center', padding: 12 }}>لا يوجد مسؤولون إضافيون</div>}
              </div>
            )}
          </Form.List>
          <Form.Item
            name="address"
            label="عنوان الشركة"
            rules={[{ required: true, message: 'الرجاء إدخال عنوان الشركة' }]}
          >
            <Input.TextArea rows={3} placeholder="عنوان الشركة" />
          </Form.Item>
          <Form.Item
            name="is_active"
            label="الحالة"
            valuePropName="checked"
            initialValue={true}
          >
            <Input type="checkbox" /> نشط
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {selectedCompany ? 'تحديث' : 'إضافة'}
              </Button>
              <Button onClick={() => {
                setCompanyModalVisible(false);
                companyForm.resetFields();
                setSelectedCompany(null);
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      {/* Route Modal */}
      <Modal
        title={selectedRoute ? 'تعديل بيانات الخط' : 'إضافة خط جديد'}
        open={routeModalVisible}
        onCancel={() => {
          setRouteModalVisible(false);
          routeForm.resetFields();
          setSelectedRoute(null);
        }}
        footer={null}
        width={600}
      >
        <Form
          form={routeForm}
          layout="vertical"
          onFinish={handleCreateOrUpdateRoute}
        >
          <Form.Item
            name="company"
            label="الشركة"
            rules={[{ required: true, message: 'الرجاء اختيار الشركة' }]}
          >
            <Select placeholder="اختر الشركة">
              {companies.map(company => (
                <Select.Option key={company.id} value={company.id}>
                  {company.name}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="from_location"
                label="من"
                rules={[{ required: true, message: 'الرجاء إدخال نقطة البداية' }]}
              >
                <Input placeholder="من" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="to_location"
                label="إلى"
                rules={[{ required: true, message: 'الرجاء إدخال نقطة النهاية' }]}
              >
                <Input placeholder="إلى" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="salary_per_ton"
                label="راتب الحمولة بالطن (ج.م)"
                initialValue={0}
              >
                <InputNumber style={{ width: '100%' }} min={0} step={0.01} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="salary_24_pallet"
                label="راتب 24 بالته (ج.م)"
                initialValue={0}
              >
                <InputNumber style={{ width: '100%' }} min={0} step={0.01} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="salary_26_pallet"
                label="راتب 26 بالته (ج.م)"
                initialValue={0}
              >
                <InputNumber style={{ width: '100%' }} min={0} step={0.01} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="salary_28_pallet"
                label="راتب 28 بالته (ج.م)"
                initialValue={0}
              >
                <InputNumber style={{ width: '100%' }} min={0} step={0.01} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="distance_km"
                label="المسافة (كم)"
                rules={[{ required: true, message: 'الرجاء إدخال المسافة' }]}
              >
                <InputNumber
                  style={{ width: '100%' }}
                  placeholder="المسافة"
                  min={0}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="fixed_salary"
                label="الراتب الثابت (ج.م)"
                rules={[{ required: true, message: 'الرجاء إدخال الراتب الثابت' }]}
              >
                <InputNumber
                  style={{ width: '100%' }}
                  placeholder="الراتب الثابت"
                  min={0}
                />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="nollon"
                label="النولون (ج.م)"
                initialValue={0}
                rules={[{ required: true, message: 'الرجاء إدخال النولون' }]}
              >
                <InputNumber
                  style={{ width: '100%' }}
                  placeholder="النولون"
                  min={0}
                  step={0.01}
                />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item
            name="is_active"
            label="الحالة"
            valuePropName="checked"
            initialValue={true}
          >
            <Input type="checkbox" /> نشط
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {selectedRoute ? 'تحديث' : 'إضافة'}
              </Button>
              <Button onClick={() => {
                setRouteModalVisible(false);
                routeForm.resetFields();
                setSelectedRoute(null);
              }}>
                إلغاء
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Companies;
