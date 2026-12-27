import React, { useCallback, useEffect, useState } from 'react';
import { Button, Card, Col, Form, Input, InputNumber, Modal, Row, Select, Space, Statistic, Table, Tag, message } from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { branchAPI, sparePartsAPI, fetchAllPages } from '../services/api';

const typeLabels = {
  new_parts: 'قطع جديدة',
  maintenance: 'تحتاج صيانة',
  refurbished: 'مجددة صالحة',
  scrap: 'هالك',
};

const Warehouses = () => {
  const [warehouses, setWarehouses] = useState([]);
  const [branches, setBranches] = useState([]);
  const [stocks, setStocks] = useState([]);
  const [loading, setLoading] = useState(false);
  const [visible, setVisible] = useState(false);
  const [selected, setSelected] = useState(null);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allWarehouses, allBranches, allStocks] = await Promise.all([
        fetchAllPages(sparePartsAPI.getWarehouses),
        fetchAllPages(branchAPI.getBranches),
        fetchAllPages(sparePartsAPI.getWarehouseStock),
      ]);
      setWarehouses(allWarehouses);
      setBranches(allBranches);
      setStocks(allStocks);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل بيانات المخازن');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const save = async (values) => {
    try {
      if (selected) await sparePartsAPI.updateWarehouse(selected.id, values);
      else await sparePartsAPI.createWarehouse(values);
      message.success('تم حفظ المخزن');
      setVisible(false);
      form.resetFields();
      setSelected(null);
      load();
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر حفظ المخزن');
    }
  };

  const open = (record = null) => {
    setSelected(record);
    form.setFieldsValue(record || { is_active: true, warehouse_type: 'new_parts' });
    setVisible(true);
  };

  const totalQuantity = stocks.reduce((sum, item) => sum + Number(item.quantity || 0), 0);

  return (
    <div dir="rtl">
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <div><h1 style={{ margin: 0 }}>المخازن والفروع</h1><small>تصنيف المخازن حسب النوع والفرع وحالة القطع</small></div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>تحديث</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => open()}>مخزن جديد</Button>
        </Space>
      </div>
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={24} sm={8}><Card><Statistic title="عدد المخازن" value={warehouses.length} /></Card></Col>
        <Col xs={24} sm={8}><Card><Statistic title="إجمالي الوحدات" value={totalQuantity} /></Card></Col>
        <Col xs={24} sm={8}><Card><Statistic title="الفروع" value={branches.length} /></Card></Col>
      </Row>
      <Card>
        <Table
          rowKey="id"
          loading={loading}
          dataSource={warehouses}
          pagination={{ pageSize: 12 }}
          columns={[
            { title: 'الكود', dataIndex: 'code' },
            { title: 'المخزن', dataIndex: 'name' },
            { title: 'الفرع', dataIndex: 'branch_name' },
            { title: 'النوع', dataIndex: 'warehouse_type', render: (value) => <Tag>{typeLabels[value] || value}</Tag> },
            { title: 'المسؤول', dataIndex: 'responsible_person_name', render: (value) => value || 'غير محدد' },
            { title: 'الحالة', dataIndex: 'is_active', render: (value) => <Tag color={value ? 'green' : 'default'}>{value ? 'نشط' : 'معطل'}</Tag> },
            { title: 'إجراءات', render: (_, record) => <Button size="small" onClick={() => open(record)}>تعديل</Button> },
          ]}
        />
      </Card>
      <Modal open={visible} title={selected ? 'تعديل المخزن' : 'إضافة مخزن'} onCancel={() => setVisible(false)} onOk={() => form.submit()} destroyOnHidden>
        <Form form={form} layout="vertical" onFinish={save}>
          <Form.Item name="branch" label="الفرع" rules={[{ required: true }]}><Select>{branches.map((item) => <Select.Option key={item.id} value={item.id}>{item.name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="name" label="اسم المخزن"><Input /></Form.Item>
          <Form.Item name="code" label="الكود"><Input placeholder="يولد تلقائيا عند تركه فارغا" /></Form.Item>
          <Form.Item name="warehouse_type" label="نوع المخزن" rules={[{ required: true }]}><Select>{Object.entries(typeLabels).map(([value, label]) => <Select.Option key={value} value={value}>{label}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="location" label="الموقع"><Input /></Form.Item>
          <Form.Item name="capacity" label="السعة"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="is_active" label="نشط"><Select options={[{ value: true, label: 'نشط' }, { value: false, label: 'معطل' }]} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Warehouses;
