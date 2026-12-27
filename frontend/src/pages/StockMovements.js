import React, { useCallback, useEffect, useState } from 'react';
import { Card, Input, Table, Tag, message, Button, Statistic, Row, Col } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { sparePartsAPI, fetchAllPages } from '../services/api';

const StockMovements = () => {
  const [movements, setMovements] = useState([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try { setMovements(await fetchAllPages(sparePartsAPI.getStockMovements)); }
    catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل حركات المخزون'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const filtered = movements.filter((item) => `${item.spare_part_code} ${item.spare_part_name} ${item.warehouse_name} ${item.created_by}`.toLowerCase().includes(search.toLowerCase()));
  const inwardCount = movements.filter((item) => Number(item.quantity_delta) > 0).length;
  const outwardCount = movements.filter((item) => Number(item.quantity_delta) < 0).length;

  return (
    <div dir="rtl">
      <div className="maintenance-page-header">
        <div><h1 style={{ margin: 0 }}>حركة المخزون</h1><small>سجل غير قابل للحذف لجميع عمليات الوارد والمنصرف والتحويل والهالك</small></div>
        <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>تحديث</Button>
      </div>
      <Row gutter={[12, 12]} className="maintenance-metrics">
        <Col xs={12} md={8}><Card><Statistic title="إجمالي الحركات" value={movements.length} /></Card></Col>
        <Col xs={12} md={8}><Card><Statistic title="حركات الوارد" value={inwardCount} /></Card></Col>
        <Col xs={12} md={8}><Card><Statistic title="حركات المنصرف" value={outwardCount} /></Card></Col>
      </Row>
      <Card>
        <Input.Search value={search} onChange={(event) => setSearch(event.target.value)} placeholder="بحث بالقطعة أو المخزن أو المستخدم" allowClear style={{ maxWidth: 420, marginBottom: 16 }} />
        <Table rowKey="id" loading={loading} dataSource={filtered} pagination={{ pageSize: 15 }} columns={[
          { title: 'التاريخ', dataIndex: 'created_at', render: (v) => v ? new Date(v).toLocaleString('ar-EG') : '—' },
          { title: 'الكود', dataIndex: 'spare_part_code' },
          { title: 'القطعة', dataIndex: 'spare_part_name' },
          { title: 'المخزن', dataIndex: 'warehouse_name' },
          { title: 'الفرع', dataIndex: 'branch_name' },
          { title: 'نوع الحركة', dataIndex: 'source_type_display', render: (v, r) => <Tag>{v || r.source_type}</Tag> },
          { title: 'الكمية', dataIndex: 'quantity_delta', render: (v) => <b style={{ color: Number(v) >= 0 ? '#52c41a' : '#cf1322' }}>{Number(v) >= 0 ? '+' : ''}{v}</b> },
          { title: 'الرصيد بعد الحركة', dataIndex: 'balance_after' },
          { title: 'المستخدم', dataIndex: 'created_by' },
        ]} />
      </Card>
    </div>
  );
};

export default StockMovements;
