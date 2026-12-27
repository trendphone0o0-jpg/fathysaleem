import React, { useCallback, useEffect, useState } from 'react';
import { Card, Col, Progress, Row, Select, Statistic, Table, Tag, message } from 'antd';
import { sparePartsAPI, fetchAllPages } from '../services/api';

const InventoryDashboard = () => {
  const [warehouses, setWarehouses] = useState([]);
  const [stocks, setStocks] = useState([]);
  const [selected, setSelected] = useState(undefined);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allWarehouses, allStocks] = await Promise.all([
        fetchAllPages(sparePartsAPI.getWarehouses),
        fetchAllPages(sparePartsAPI.getWarehouseStock),
      ]);
      setWarehouses(allWarehouses); setStocks(allStocks);
      if (!selected && allWarehouses.length) setSelected(allWarehouses[0].id);
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل الجرد'); }
    finally { setLoading(false); }
  }, [selected]);

  useEffect(() => { load(); }, [load]);

  const filtered = selected ? stocks.filter((item) => String(item.warehouse) === String(selected)) : stocks;
  const quantity = filtered.reduce((sum, item) => sum + Number(item.quantity || 0), 0);
  const low = filtered.filter((item) => item.is_low_stock);

  return (
    <div dir="rtl">
      <div style={{ marginBottom: 16 }}><h1 style={{ margin: 0 }}>لوحة جرد المخازن</h1><small>متاح، حد تنبيه، أصناف منخفضة والقيمة التشغيلية</small></div>
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={24} sm={8}><Card><Statistic title="الوحدات في الجرد" value={quantity} /></Card></Col>
        <Col xs={24} sm={8}><Card><Statistic title="أصناف منخفضة" value={low.length} /></Card></Col>
        <Col xs={24} sm={8}><Card><Statistic title="عدد المخازن" value={warehouses.length} /></Card></Col>
      </Row>
      <Card style={{ marginBottom: 16 }}><Select value={selected} onChange={setSelected} style={{ width: 280 }} allowClear placeholder="جميع المخازن">{warehouses.map((warehouse) => <Select.Option key={warehouse.id} value={warehouse.id}>{warehouse.name} - {warehouse.branch_name}</Select.Option>)}</Select></Card>
      <Card>
        <Table rowKey="id" loading={loading} dataSource={filtered} pagination={{ pageSize: 12 }} columns={[
          { title: 'الكود', dataIndex: 'spare_part_code' },
          { title: 'الصنف', dataIndex: 'spare_part_name' },
          { title: 'المخزن', dataIndex: 'warehouse_name' },
          { title: 'الفرع', dataIndex: 'branch_name' },
          { title: 'الكمية', dataIndex: 'quantity' },
          { title: 'حد التنبيه', dataIndex: 'min_stock_level' },
          { title: 'الحالة', dataIndex: 'is_low_stock', render: (value) => <Tag color={value ? 'red' : 'green'}>{value ? 'منخفض' : 'متاح'}</Tag> },
        ]} />
      </Card>
    </div>
  );
};

export default InventoryDashboard;
