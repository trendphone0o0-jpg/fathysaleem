import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Badge, Card, Col, Empty, Input, Row, Select, Spin, Statistic, Table, Tag, message } from 'antd';
import { CheckCircleOutlined, ExclamationCircleOutlined, FileTextOutlined, ReloadOutlined } from '@ant-design/icons';
import { Button } from 'antd';
import api from '../services/api';
import dayjs from 'dayjs';

const documentTypeLabels = {
  license: 'رخصة قيادة',
  vehicle_license: 'رخصة سيارة',
  insurance: 'تأمين',
  inspection: 'فحص ملاءمة',
  registration: 'تسجيل مركبة',
  pollution: 'شهادة انبعاثات',
  other: 'أخرى',
};

const statusConfig = {
  valid: { label: 'سارية', color: 'green', badge: 'success' },
  expiring_soon: { label: 'تنتهي قريبًا', color: 'orange', badge: 'warning' },
  expired: { label: 'منتهية', color: 'red', badge: 'error' },
};

const Licenses = () => {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get('/traffic/documents/');
      setDocuments(response.data.results || response.data || []);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل وثائق التراخيص');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const counts = useMemo(() => ({
    total: documents.length,
    valid: documents.filter((item) => item.status === 'valid').length,
    expiring: documents.filter((item) => item.status === 'expiring_soon').length,
    expired: documents.filter((item) => item.status === 'expired').length,
  }), [documents]);

  const filteredDocuments = documents.filter((document) => {
    const search = searchText.trim().toLowerCase();
    const matchesSearch = !search || [
      document.document_number,
      document.vehicle_plate,
      document.driver_name,
      document.license_number,
      documentTypeLabels[document.document_type],
    ].some((value) => String(value || '').toLowerCase().includes(search));
    return matchesSearch && (statusFilter === 'all' || document.status === statusFilter);
  });

  const columns = [
    { title: 'نوع الوثيقة', dataIndex: 'document_type', key: 'document_type', render: (value) => <Tag icon={<FileTextOutlined />}>{documentTypeLabels[value] || value || 'أخرى'}</Tag> },
    { title: 'رقم الوثيقة', dataIndex: 'document_number', key: 'document_number', render: (value) => value || '—' },
    { title: 'المركبة', dataIndex: 'vehicle_plate', key: 'vehicle_plate', render: (value) => value || '—' },
    { title: 'السائق', dataIndex: 'driver_name', key: 'driver_name', render: (value) => value || '—' },
    { title: 'تاريخ الانتهاء', dataIndex: 'expiry_date', key: 'expiry_date', render: (value) => value ? dayjs(value).format('YYYY-MM-DD') : '—' },
    { title: 'الأيام المتبقية', dataIndex: 'days_until_expiry', key: 'days_until_expiry', render: (value) => value == null ? '—' : <strong style={{ color: value < 0 ? '#cf1322' : value <= 30 ? '#d46b08' : '#389e0d' }}>{value}</strong> },
    { title: 'الحالة', dataIndex: 'status', key: 'status', render: (value) => { const config = statusConfig[value] || { label: value || 'غير محددة', color: 'default', badge: 'default' }; return <Badge status={config.badge} text={config.label} />; } },
  ];

  return (
    <div dir="rtl" className="licenses-page">
      <div className="page-header licenses-page-header" style={{ marginBottom: 20 }}>
        <div><h1 style={{ marginBottom: 4 }}>التراخيص والوثائق</h1><span style={{ color: '#64748b' }}>متابعة صلاحية رخص السيارات والسائقين والتأمين والفحص</span></div>
        <Button icon={<ReloadOutlined />} onClick={loadData}>تحديث</Button>
      </div>

      <Row gutter={[16, 16]} style={{ marginBottom: 20 }}>
        <Col xs={24} sm={12} lg={6}><Card><Statistic title="إجمالي الوثائق" value={counts.total} prefix={<FileTextOutlined />} /></Card></Col>
        <Col xs={24} sm={12} lg={6}><Card><Statistic title="وثائق سارية" value={counts.valid} valueStyle={{ color: '#389e0d' }} prefix={<CheckCircleOutlined />} /></Card></Col>
        <Col xs={24} sm={12} lg={6}><Card><Statistic title="تنتهي خلال 30 يومًا" value={counts.expiring} valueStyle={{ color: '#d46b08' }} prefix={<ExclamationCircleOutlined />} /></Card></Col>
        <Col xs={24} sm={12} lg={6}><Card><Statistic title="منتهية" value={counts.expired} valueStyle={{ color: '#cf1322' }} prefix={<ExclamationCircleOutlined />} /></Card></Col>
      </Row>

      {counts.expired > 0 && <Alert type="error" showIcon message={`يوجد ${counts.expired} وثيقة منتهية الصلاحية`} description="لا تعتمد المركبة أو السائق في جولة جديدة قبل تحديث الوثيقة." style={{ marginBottom: 20 }} />}
      {counts.expiring > 0 && <Alert type="warning" showIcon message={`يوجد ${counts.expiring} وثيقة تقترب من الانتهاء`} style={{ marginBottom: 20 }} />}

      <Card>
        <Row gutter={[12, 12]} style={{ marginBottom: 16 }}>
          <Col xs={24} md={16}><Input allowClear prefix="🔎" placeholder="ابحث برقم الوثيقة أو السيارة أو السائق" value={searchText} onChange={(event) => setSearchText(event.target.value)} /></Col>
          <Col xs={24} md={8}><Select value={statusFilter} onChange={setStatusFilter} style={{ width: '100%' }} options={[{ value: 'all', label: 'كل الحالات' }, { value: 'valid', label: 'سارية' }, { value: 'expiring_soon', label: 'تنتهي قريبًا' }, { value: 'expired', label: 'منتهية' }]} /></Col>
        </Row>
        <Spin spinning={loading}>
          {filteredDocuments.length ? <Table columns={columns} dataSource={filteredDocuments} rowKey="id" pagination={{ pageSize: 15 }} scroll={{ x: 1000 }} /> : <Empty description="لا توجد وثائق مطابقة" />}
        </Spin>
      </Card>
    </div>
  );
};

export default Licenses;
