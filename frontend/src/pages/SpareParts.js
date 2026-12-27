import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Form, Input, InputNumber, Modal, Radio, Row, Select, Space, Statistic, Table, Tabs, Tag, message } from 'antd';
import { PlusOutlined, ReloadOutlined, ToolOutlined } from '@ant-design/icons';
import { branchAPI, maintenanceAPI, sparePartsAPI, vehicleAPI, fetchAllPages } from '../services/api';

const statusLabels = { available: 'متاحة', in_transit: 'بالطريق', missing: 'مفقودة', maintenance: 'تحتاج صيانة', scrap: 'هالك', installed: 'مركبة' };

const SpareParts = () => {
  const [parts, setParts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [units, setUnits] = useState([]);
  const [maintenances, setMaintenances] = useState([]);
  const [loading, setLoading] = useState(false);
  const [partVisible, setPartVisible] = useState(false);
  const [categoryVisible, setCategoryVisible] = useState(false);
  const [installVisible, setInstallVisible] = useState(false);
  const [selectedUnit, setSelectedUnit] = useState(null);
  const [partForm] = Form.useForm();
  const [categoryForm] = Form.useForm();
  const [installForm] = Form.useForm();
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [partFilter, setPartFilter] = useState('all');
  const [searchText, setSearchText] = useState('');
  const [unitViewMode, setUnitViewMode] = useState('table');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allParts, allCategories, allSuppliers, allUnits, allMaintenances] = await Promise.all([
        fetchAllPages(sparePartsAPI.getSpareParts),
        fetchAllPages(sparePartsAPI.getCategories),
        fetchAllPages(sparePartsAPI.getSuppliers),
        fetchAllPages(sparePartsAPI.getPartUnits),
        fetchAllPages((params) => maintenanceAPI.getMaintenance(params)),
      ]);
      setParts(allParts); setCategories(allCategories); setSuppliers(allSuppliers); setUnits(allUnits);
      setMaintenances(allMaintenances.filter((item) => !['completed', 'cancelled'].includes(item.status)));
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل قطع الغيار');
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const savePart = async (values) => {
    try { await sparePartsAPI.createSparePart(values); message.success('تمت إضافة قطعة الغيار'); setPartVisible(false); partForm.resetFields(); load(); }
    catch (error) { message.error(error.response?.data?.detail || 'تعذر حفظ القطعة'); }
  };

  const saveCategory = async (values) => {
    try { await sparePartsAPI.createCategory(values); message.success('تمت إضافة التصنيف'); setCategoryVisible(false); categoryForm.resetFields(); load(); }
    catch (error) { message.error(error.response?.data?.detail || 'تعذر حفظ التصنيف'); }
  };

  const openInstall = (unit) => {
    setSelectedUnit(unit);
    installForm.resetFields();
    installForm.setFieldsValue({
      is_replacement: false,
      spare_unit: unit?.id,
    });
    setInstallVisible(true);
  };

  const install = async (values) => {
    try {
      let unitId = selectedUnit?.id || values.spare_unit;
      if (!unitId) {
        message.error('اختر قطعة بديلة أو وحدة من المخزون');
        return;
      }
      await sparePartsAPI.installPartUnit(unitId, {
        target_type: 'vehicle',
        maintenance: values.maintenance,
        replaced_unit: values.replaced_unit || undefined,
        replaced_spare_part: values.replaced_spare_part || undefined,
        replaced_outcome: values.replaced_outcome,
        removal_reason: values.removal_reason,
        notes: values.notes,
      });
      message.success('تم تركيب الوحدة وتسجيل القطعة المستبدلة');
      setInstallVisible(false);
      load();
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تركيب القطعة'); }
  };

  const availableUnits = units.filter((unit) => unit.status === 'available');
  const maintenanceUnits = units.filter((unit) => unit.status === 'maintenance');
  const scrapUnits = units.filter((unit) => unit.status === 'scrap');
  const filteredUnits = useMemo(() => units.filter((unit) => {
    const matchesCategory = categoryFilter === 'all' || String(unit.category) === String(categoryFilter);
    const matchesPart = partFilter === 'all' || String(unit.spare_part) === String(partFilter);
    const search = searchText.trim().toLowerCase();
    const matchesSearch = !search || [
      unit.serial_number,
      unit.spare_part_name,
      unit.spare_part_code,
      unit.vehicle_plate,
      unit.warehouse_name,
    ].some((value) => String(value || '').toLowerCase().includes(search));
    return matchesCategory && matchesPart && matchesSearch;
  }), [units, categoryFilter, partFilter, searchText]);

  return (
    <div dir="rtl">
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <div><h1 style={{ margin: 0 }}>قطع الغيار والوحدات المادية</h1><small>دليل رقمي، حالة نوعية، توزيع بالفرع والمخزن</small></div>
        <Space wrap>
          <Button icon={<ReloadOutlined />} onClick={load}>تحديث</Button>
          <Button onClick={() => setCategoryVisible(true)}>تصنيف جديد</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setPartVisible(true)}>قطعة جديدة</Button>
          <Button onClick={() => openInstall(null)}>إضافة قطعة إلى سيارة</Button>
        </Space>
      </div>
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={12} sm={6}><Card><Statistic title="الأصناف" value={parts.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="الوحدات المتاحة" value={availableUnits.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="تحتاج صيانة" value={maintenanceUnits.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="هالك" value={scrapUnits.length} /></Card></Col>
      </Row>
      <Tabs items={[
        { key: 'parts', label: 'دليل القطع', children: <Card><Table rowKey="id" loading={loading} dataSource={parts} pagination={{ pageSize: 12 }} columns={[
          { title: 'الكود', dataIndex: 'code' }, { title: 'اسم القطعة', dataIndex: 'name' },
          { title: 'التصنيف', dataIndex: 'category_name' }, { title: 'المصنع', dataIndex: 'manufacturer', render: (v) => v || '—' },
          { title: 'سعر الوحدة', dataIndex: 'unit_price', render: (v) => `${Number(v || 0).toLocaleString('ar-EG')} ج.م` },
          { title: 'التتبع', dataIndex: 'tracking_mode', render: (v) => v === 'serialized' ? <Tag color="blue">مسلسل</Tag> : <Tag>بالكمية</Tag> },
          { title: 'الحالة', dataIndex: 'is_active', render: (v) => <Tag color={v ? 'green' : 'default'}>{v ? 'نشط' : 'معطل'}</Tag> },
        ]} /></Card> },
        { key: 'units', label: 'الوحدات المادية', children: <Card>
          <div className="maintenance-filter-bar">
            <Input allowClear prefix="🔎" placeholder="ابحث بالكود أو الاسم أو الرقم التسلسلي" value={searchText} onChange={(event) => setSearchText(event.target.value)} />
            <Select value={categoryFilter} onChange={setCategoryFilter} style={{ minWidth: 180 }} options={[{ value: 'all', label: 'كل التصنيفات' }, ...categories.map((category) => ({ value: category.id, label: category.name }))]} />
            <Select value={partFilter} onChange={setPartFilter} style={{ minWidth: 180 }} options={[{ value: 'all', label: 'كل القطع' }, ...parts.map((part) => ({ value: part.id, label: `${part.code} - ${part.name}` }))]} />
            <Space.Compact>
              <Button type={unitViewMode === 'table' ? 'primary' : 'default'} onClick={() => setUnitViewMode('table')}>جدول</Button>
              <Button type={unitViewMode === 'cards' ? 'primary' : 'default'} onClick={() => setUnitViewMode('cards')}>بطاقات</Button>
            </Space.Compact>
            <Tag color="blue">{filteredUnits.length} وحدة</Tag>
          </div>
          {unitViewMode === 'table' ? <Table rowKey="id" loading={loading} dataSource={filteredUnits} pagination={{ pageSize: 12 }} scroll={{ x: 900 }} columns={[
          { title: 'الرقم التسلسلي', dataIndex: 'serial_number' }, { title: 'القطعة', dataIndex: 'spare_part_name' },
          { title: 'المخزن', dataIndex: 'warehouse_name', render: (v) => v || '—' },
          { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'available' ? 'green' : v === 'scrap' ? 'red' : 'gold'}>{statusLabels[v] || v}</Tag> },
          { title: 'النوع', dataIndex: 'condition', render: (v) => v === 'recycled' ? 'مجددة' : 'جديدة' },
          { title: 'مركبة على', dataIndex: 'vehicle_plate', render: (v, r) => v || r.trailer_plate || '—' },
          { title: 'إجراء', render: (_, record) => record.status === 'available' ? <Button size="small" icon={<ToolOutlined />} onClick={() => openInstall(record)}>تركيب في سيارة</Button> : null },
          ]} /> : <Row gutter={[12, 12]}>{filteredUnits.map((unit) => <Col xs={24} sm={12} lg={8} key={unit.id}><Card size="small" title={unit.serial_number || unit.spare_part_name}><div>{unit.spare_part_name}</div><Tag>{unit.condition === 'recycled' ? 'مجددة' : 'جديدة'}</Tag><Tag color={unit.status === 'available' ? 'green' : 'gold'}>{statusLabels[unit.status] || unit.status}</Tag>{unit.status === 'available' && <div style={{ marginTop: 10 }}><Button size="small" onClick={() => openInstall(unit)}>إضافة إلى سيارة</Button></div>}</Card></Col>)}</Row>}
        </Card> },
      ]} />

      <Modal open={partVisible} title="إضافة قطعة غيار" onCancel={() => setPartVisible(false)} onOk={() => partForm.submit()} destroyOnHidden>
        <Form form={partForm} layout="vertical" onFinish={savePart}>
          <Form.Item name="code" label="الكود"><Input placeholder="يولد تلقائيا عند تركه فارغا" /></Form.Item>
          <Form.Item name="name" label="اسم القطعة" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="category" label="التصنيف" rules={[{ required: true }]}><Select>{categories.map((item) => <Select.Option key={item.id} value={item.id}>{item.name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="supplier" label="المورد"><Select allowClear>{suppliers.map((item) => <Select.Option key={item.id} value={item.id}>{item.name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="tracking_mode" label="طريقة التتبع" initialValue="quantity"><Select options={[{ value: 'quantity', label: 'بالكمية' }, { value: 'serialized', label: 'بالكمية والرقم التسلسلي' }]} /></Form.Item>
          <Form.Item name="manufacturer" label="المصنع"><Input /></Form.Item>
          <Form.Item name="model" label="الموديل"><Input /></Form.Item>
          <Form.Item name="unit_price" label="سعر الوحدة" initialValue={0}><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="min_stock_level" label="حد التنبيه" initialValue={5}><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={categoryVisible} title="تصنيف جديد" onCancel={() => setCategoryVisible(false)} onOk={() => categoryForm.submit()} destroyOnHidden>
        <Form form={categoryForm} layout="vertical" onFinish={saveCategory}>
          <Form.Item name="code" label="الكود"><Input /></Form.Item>
          <Form.Item name="name" label="اسم التصنيف" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="parent" label="تصنيف أعلى"><Select allowClear>{categories.map((item) => <Select.Option key={item.id} value={item.id}>{item.name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="description" label="الوصف"><Input.TextArea /></Form.Item>
        </Form>
      </Modal>

      <Modal open={installVisible} title={`تركيب الوحدة ${selectedUnit?.serial_number || ''}`} onCancel={() => setInstallVisible(false)} onOk={() => installForm.submit()} destroyOnHidden>
        <Alert
          type="info"
          showIcon
          message="اختر الاستبدال فقط إذا كانت القطعة القديمة مادية لها بديل. لا تستخدم الاستبدال للزيوت والسولار أو المواد الاستهلاكية."
          style={{ marginBottom: 16 }}
        />
        <Form form={installForm} layout="vertical" onFinish={install} initialValues={{ is_replacement: false }}>
          {!selectedUnit && (
            <Form.Item name="spare_unit" label="القطعة البديلة أو الوحدة المراد إضافتها" rules={[{ required: true, message: 'اختر القطعة' }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={[...availableUnits]
                  .sort((left, right) => Number(left.condition === 'recycled') - Number(right.condition === 'recycled'))
                  .map((unit) => ({
                    value: unit.id,
                    label: `${unit.condition === 'recycled' ? 'مجددة' : 'جديدة'} — ${unit.spare_part_name} — ${unit.serial_number || 'بدون رقم تسلسلي'} — ${unit.warehouse_name || 'بدون مخزن'}`,
                  }))}
              />
            </Form.Item>
          )}
          <Form.Item name="maintenance" label="السيارة ونوع العطل" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={maintenances.map((item) => ({
                value: item.id,
                label: `${item.vehicle_plate || item.vehicle_info?.plate_number || 'سيارة غير محددة'} — ${item.type_display || item.type || 'نوع عطل غير محدد'} — ${item.description || 'بدون وصف'}`,
              }))}
            />
          </Form.Item>
          <Form.Item name="is_replacement" label="هل تُستبدل قطعة مادية قديمة؟" rules={[{ required: true }]}>
            <Radio.Group>
              <Radio value={false}>لا، استهلاك أو صنف جديد دون بديل</Radio>
              <Radio value={true}>نعم، توجد قطعة قديمة لها بديل</Radio>
            </Radio.Group>
          </Form.Item>
          <Form.Item noStyle shouldUpdate={(prev, curr) => prev.is_replacement !== curr.is_replacement}>
            {() => installForm.getFieldValue('is_replacement') === true && (
              <>
                <Form.Item name="replaced_spare_part" label="قطعة قديمة من نفس الصنف" rules={[{ required: true, message: 'حدد القطعة المستبدلة' }]}><Select allowClear>{parts.map((item) => <Select.Option key={item.id} value={item.id}>{item.code} - {item.name}</Select.Option>)}</Select></Form.Item>
                <Form.Item name="replaced_outcome" label="قرار مصير القطعة المستبدلة" rules={[{ required: true, message: 'اختر الهالك أو الصيانة والإصلاح' }]}><Select options={[{ value: 'reconditioning', label: 'إرسال للصيانة والإصلاح' }, { value: 'scrapped', label: 'تصنيفها هالكًا' }]} /></Form.Item>
                <Form.Item name="removal_reason" label="سبب الاستبدال" initialValue="استبدال عند الصيانة"><Input /></Form.Item>
              </>
            )}
          </Form.Item>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const AlertInstallHelp = () => null;

export default SpareParts;
