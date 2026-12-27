import React, { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, Table, Tag, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { sparePartsAPI } from '../services/api';

const StockAlerts = () => {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await sparePartsAPI.getActiveAlerts();
      setAlerts(response.data.results || response.data || []);
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل التنبيهات'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const acknowledge = async (id) => {
    try { await sparePartsAPI.acknowledgeAlert(id); message.success('تم اعتماد التنبيه'); load(); }
    catch (error) { message.error(error.response?.data?.detail || 'تعذر اعتماد التنبيه'); }
  };

  return (
    <div dir="rtl">
      <div className="maintenance-page-header">
        <div><h1 style={{ margin: 0 }}>تنبيهات جرد قطع الغيار</h1><small>تنبيه عند وصول الصنف إلى حد الحد الأدنى أو تحته</small></div>
        <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>تحديث</Button>
      </div>
      <Alert type="warning" showIcon message="اعتماد التنبيه لا يغير الرصيد؛ التوريد أو التحويل يحتاج حركات مخزنية منفصلة." style={{ marginBottom: 16 }} />
      <Card>
        <Table rowKey="id" loading={loading} dataSource={alerts} pagination={{ pageSize: 12 }} columns={[
          { title: 'الكود', dataIndex: 'spare_part_code' },
          { title: 'القطعة', dataIndex: 'spare_part_name' },
          { title: 'المخزن', dataIndex: 'warehouse_name' },
          { title: 'الكمية', dataIndex: 'current_quantity' },
          { title: 'الحد الأدنى', dataIndex: 'min_stock_level' },
          { title: 'الأولوية', dataIndex: 'severity', render: (v) => <Tag color={v === 'critical' ? 'red' : 'gold'}>{v === 'critical' ? 'حرج' : 'متوسط'}</Tag> },
          { title: 'إجراء', render: (_, record) => <Button size="small" onClick={() => acknowledge(record.id)}>اعتماد المراجعة</Button> },
        ]} />
      </Card>
    </div>
  );
};

export default StockAlerts;
