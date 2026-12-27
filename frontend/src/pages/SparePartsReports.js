import React, { useCallback, useEffect, useState } from 'react';
import { Card, Col, Row, Statistic, Table, Tag, message } from 'antd';
import { sparePartsAPI, fetchAllPages } from '../services/api';

const SparePartsReports = () => {
  const [stocks, setStocks] = useState([]);
  const [movements, setMovements] = useState([]);
  const [repairs, setRepairs] = useState([]);
  const [removed, setRemoved] = useState([]);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allStocks, allMovements, allRepairs, allRemoved] = await Promise.all([
        fetchAllPages(sparePartsAPI.getWarehouseStock),
        fetchAllPages(sparePartsAPI.getStockMovements),
        fetchAllPages(sparePartsAPI.getPartRepairOrders),
        fetchAllPages(sparePartsAPI.getRemovedParts),
      ]);
      setStocks(allStocks); setMovements(allMovements); setRepairs(allRepairs); setRemoved(allRemoved);
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل تقارير المخازن'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const low = stocks.filter((item) => item.is_low_stock);
  const activeRepairs = repairs.filter((item) => item.status === 'in_progress');

  return (
    <div dir="rtl">
      <div style={{ marginBottom: 16 }}><h1 style={{ margin: 0 }}>تقارير المخازن والصيانة والقطع</h1><small>المخزون المنخفض، حركات التوريد والصرف، القطع المستبدلة والإصلاحات الخارجية</small></div>
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={12} sm={6}><Card><Statistic title="أصناف المخزون" value={stocks.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="منخفضة المخزون" value={low.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="إصلاحات نشطة" value={activeRepairs.length} /></Card></Col>
        <Col xs={12} sm={6}><Card><Statistic title="قطع مستبدلة" value={removed.length} /></Card></Col>
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}><Card title="الأصناف المنخفضة"><Table rowKey="id" size="small" loading={loading} dataSource={low} pagination={{ pageSize: 8 }} columns={[
          { title: 'الكود', dataIndex: 'spare_part_code' }, { title: 'القطعة', dataIndex: 'spare_part_name' },
          { title: 'المخزن', dataIndex: 'warehouse_name' }, { title: 'الكمية', dataIndex: 'quantity' },
          { title: 'الحد', dataIndex: 'min_stock_level' },
        ]} /></Card></Col>
        <Col xs={24} lg={12}><Card title="آخر حركات المخزون"><Table rowKey="id" size="small" loading={loading} dataSource={[...movements].sort((a, b) => new Date(b.created_at) - new Date(a.created_at)).slice(0, 20)} pagination={{ pageSize: 8 }} columns={[
          { title: 'القطعة', dataIndex: 'spare_part_name' },
          { title: 'المخزن', dataIndex: 'warehouse_name' },
          { title: 'الحركة', dataIndex: 'source_type_display', render: (v, r) => <Tag>{v || r.source_type}</Tag> },
          { title: 'الكمية', dataIndex: 'quantity_delta' },
        ]} /></Card></Col>
      </Row>
    </div>
  );
};

export default SparePartsReports;
