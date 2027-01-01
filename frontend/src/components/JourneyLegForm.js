import React, { useEffect } from 'react';
import { Button, Col, DatePicker, Form, Input, InputNumber, Row, Select, Space } from 'antd';
import moment from 'moment';

const JourneyLegForm = ({
  form,
  journey,
  branches = [],
  companies = [],
  routes = [],
  loading = false,
  onFinish,
  onCancel,
}) => {
  const tripType = Form.useWatch('trip_type', form) || 'company';
  const selectedCompany = Form.useWatch('company', form);
  const selectedRouteId = Form.useWatch('route', form);
  const salaryType = Form.useWatch('salary_type', form) || 'ton';
  const filteredRoutes = routes.filter(
    (route) => Number(route.company_id ?? route.company) === Number(selectedCompany)
  );
  const selectedRoute = filteredRoutes.find(
    (route) => Number(route.id) === Number(selectedRouteId)
  );
  const routeSelected = tripType === 'company' && Boolean(selectedRoute);
  const sequenceNumber = (journey?.legs?.length || 0) + 1;
  const branchValue = journey?.branch && typeof journey.branch === 'object'
    ? journey.branch?.id
    : journey?.branch_id ?? journey?.branch;

  useEffect(() => {
    form.resetFields();
    form.setFieldsValue({
      sequence_number: sequenceNumber,
      leg_date: moment(),
      branch: branchValue || undefined,
      trip_type: 'company',
      salary_type: 'ton',
      advance_amount: 0,
      nollon: 0,
      fuel_liters: 0,
    });
  }, [form, sequenceNumber, branchValue]);

  const handleTripTypeChange = () => {
    form.setFieldsValue({
      company: undefined,
      route: undefined,
      from_location: '',
      to_location: '',
      distance_km: undefined,
      salary: undefined,
      nollon: 0,
      cargo_type: undefined,
      salary_type: 'ton',
      loading_location: '',
    });
  };

  const handleCompanyChange = () => {
    form.setFieldsValue({
      route: undefined,
      from_location: '',
      to_location: '',
      distance_km: undefined,
      salary: undefined,
      nollon: 0,
    });
  };

  const handleRouteChange = (routeId) => {
    const route = filteredRoutes.find((item) => Number(item.id) === Number(routeId));
    if (!route) return;

    const salaryMap = {
      ton: route.salary_per_ton,
      pallet_24: route.salary_24_pallet,
      pallet_26: route.salary_26_pallet,
      pallet_28: route.salary_28_pallet,
    };
    form.setFieldsValue({
      from_location: route.from_location,
      to_location: route.to_location,
      distance_km: route.distance_km,
      salary: salaryMap[salaryType] ?? route.salary_per_ton ?? route.fixed_salary,
      nollon: journey?.legs?.length ? 0 : (Number(route.nollon) || 0),
    });
  };

  const handleSalaryTypeChange = (value) => {
    if (!selectedRoute) return;
    const salaryMap = {
      ton: selectedRoute.salary_per_ton,
      pallet_24: selectedRoute.salary_24_pallet,
      pallet_26: selectedRoute.salary_26_pallet,
      pallet_28: selectedRoute.salary_28_pallet,
    };
    form.setFieldValue('salary', salaryMap[value] ?? selectedRoute.salary_per_ton ?? selectedRoute.fixed_salary);
  };

  return (
    <Form form={form} layout="vertical" onFinish={onFinish} initialValues={{ trip_type: 'company', salary_type: 'ton' }}>
      <Row gutter={16}>
        <Col xs={12} md={6}>
          <Form.Item name="sequence_number" label="ترتيب المشوار">
            <Input readOnly />
          </Form.Item>
        </Col>
        <Col xs={12} md={6}>
          <Form.Item
            name="leg_date"
            label="تاريخ المشوار"
            rules={[{ required: true, message: 'اختار تاريخ المشوار' }]}
          >
            <DatePicker format="YYYY-MM-DD" style={{ width: '100%' }} />
          </Form.Item>
        </Col>
        <Col xs={12} md={6}>
          <Form.Item
            name="branch"
            label="الفرع"
            rules={[{ required: true, message: 'اختار الفرع' }]}
          >
            <Select placeholder="اختار الفرع" disabled={Boolean(branchValue)}>
              {branches.map((branch) => (
                <Select.Option key={branch.id} value={Number(branch.id)}>
                  {branch.name}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
        </Col>
        <Col xs={12} md={6}>
          <Form.Item
            name="trip_type"
            label="نوع المشوار"
            rules={[{ required: true, message: 'اختار نوع المشوار' }]}
          >
            <Select onChange={handleTripTypeChange}>
              <Select.Option value="company">مشوار شركة</Select.Option>
              <Select.Option value="private">مشوار خاص</Select.Option>
            </Select>
          </Form.Item>
        </Col>
      </Row>

      {tripType === 'company' && (
        <Row gutter={16}>
          <Col xs={24} md={12}>
            <Form.Item
              name="company"
              label="الشركة"
              rules={[{ required: true, message: 'اختار الشركة' }]}
            >
              <Select placeholder="اختار الشركة" onChange={handleCompanyChange}>
                {companies.map((company) => (
                  <Select.Option key={company.id} value={Number(company.id)}>
                    {company.name}
                  </Select.Option>
                ))}
              </Select>
            </Form.Item>
          </Col>
          <Col xs={24} md={12}>
            <Form.Item
              name="route"
              label="خط السير"
              rules={[{ required: true, message: 'اختار خط السير' }]}
            >
              <Select
                placeholder="اختار خط السير"
                disabled={!selectedCompany}
                onChange={handleRouteChange}
              >
                {filteredRoutes.map((route) => (
                  <Select.Option key={route.id} value={Number(route.id)}>
                    {route.from_location} → {route.to_location}
                  </Select.Option>
                ))}
              </Select>
            </Form.Item>
          </Col>
        </Row>
      )}

      <Row gutter={16}>
        <Col xs={24} md={12}>
          <Form.Item
            name="salary_type"
            label="نوع المرتب"
            initialValue="ton"
            rules={[{ required: true, message: 'اختار نوع المرتب' }]}
          >
            <Select onChange={handleSalaryTypeChange}>
              <Select.Option value="ton">حمولة بالطن</Select.Option>
              <Select.Option value="pallet_24">بالتة 24</Select.Option>
              <Select.Option value="pallet_26">بالتة 26</Select.Option>
              <Select.Option value="pallet_28">بالتة 28</Select.Option>
            </Select>
          </Form.Item>
        </Col>
      </Row>

      {tripType === 'private' && (
        <Row gutter={16}>
          <Col xs={24} md={12}>
            <Form.Item
              name="cargo_type"
              label="نوع الحمولة"
              preserve={false}
              rules={[{ required: true, message: 'اختار نوع الحمولة' }]}
            >
              <Select placeholder="اختار نوع الحمولة">
                <Select.Option value="ton">طن</Select.Option>
                <Select.Option value="pallet">بالة</Select.Option>
              </Select>
            </Form.Item>
          </Col>
          <Col xs={24} md={12}>
            <Form.Item
              name="loading_location"
              label="مكان التحميل"
              preserve={false}
              rules={[{ required: true, message: 'اكتب مكان التحميل' }]}
            >
              <Input placeholder="مكان تحميل البضاعة" />
            </Form.Item>
          </Col>
        </Row>
      )}

      <Row gutter={16}>
        <Col xs={24} md={6}>
          <Form.Item
            name="from_location"
            label="من"
            rules={[{ required: true, message: 'اكتب مكان بداية المشوار' }]}
          >
            <Input
              placeholder="مثال: القاهرة"
              readOnly={routeSelected}
            />
          </Form.Item>
        </Col>
        <Col xs={24} md={6}>
          <Form.Item
            name="to_location"
            label="لحد"
            rules={[{ required: true, message: 'اكتب مكان نهاية المشوار' }]}
          >
            <Input
              placeholder="مثال: الجيزة"
              readOnly={routeSelected}
            />
          </Form.Item>
        </Col>
        <Col xs={12} md={4}>
          <Form.Item
            name="distance_km"
            label="المسافة (كم)"
            rules={[{ required: true, message: 'اكتب المسافة' }]}
          >
            <Input type="number" min={1} placeholder="0" readOnly={routeSelected} />
          </Form.Item>
        </Col>
        <Col xs={12} md={4}>
          <Form.Item
            name="salary"
            label="أجرة السواق (ج.م)"
            rules={[{ required: true, message: 'اكتب أجرة السواق' }]}
          >
            <Input type="number" min={0} placeholder="0" readOnly />
          </Form.Item>
        </Col>
        <Col xs={12} md={4}>
          <Form.Item name="nollon" label="النولون (ج.م)">
            <Input type="number" min={0} placeholder="0" readOnly />
          </Form.Item>
        </Col>
      </Row>

      <Row gutter={16}>
        <Col xs={12} md={8}>
          <Form.Item
            name="advance_amount"
            label="عهدة المشوار (ج.م)"
            rules={[{ required: true, message: 'اكتب قيمة العهدة، أو صفر لو مفيش' }]}
          >
            <InputNumber min={0} step={0.01} precision={2} placeholder="0.00" style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item
            name="fuel_liters"
            label="استهلاك فعلي للمشوار (لتر)"
            tooltip="الكمية المستهلكة في هذا المشوار الفرعي، وليست كمية مشتراة من فاتورة."
          >
            <InputNumber min={0} step={0.01} precision={2} placeholder="0.00" style={{ width: '100%' }} />
          </Form.Item>
        </Col>
      </Row>

      <Form.Item className="journey-leg-form__actions">
        <Space wrap>
          <Button type="primary" htmlType="submit" loading={loading}>
            إضافة المشوار
          </Button>
          <Button onClick={onCancel} disabled={loading}>
            إلغاء
          </Button>
        </Space>
      </Form.Item>
    </Form>
  );
};

export default JourneyLegForm;
