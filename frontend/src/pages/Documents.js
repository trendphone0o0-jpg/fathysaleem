import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Badge, Card, Col, Empty, Input, Row, Select, Spin, Statistic, Table, Tag, message, Button } from 'antd';
import { CheckCircleOutlined, ExclamationCircleOutlined, FileTextOutlined, ReloadOutlined } from '@ant-design/icons';
import api, { downloadExport } from '../services/api';
import dayjs from 'dayjs';

const typeLabels = { license: 'ترخيص', insurance: 'تأمين', inspection: 'فحص', contract: 'عقد', invoice: 'فاتورة', photo: 'صورة', other: 'أخرى' };

const Documents = () => {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [typeFilter, setTypeFilter] = useState('all');

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get('/reports/documents/');
      setDocuments(response.data.results || response.data || []);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل المستندات');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadDocuments(); }, [loadDocuments]);

  const expiringDocuments = documents.filter((document) => document.expires_at && dayjs(document.expires_at).diff(dayjs(), 'day') <= 30 && dayjs(document.expires_at).diff(dayjs(), 'day') >= 0);
  const expiredDocuments = documents.filter((document) => document.expires_at && dayjs(document.expires_at).isBefore(dayjs(), 'day'));
  const filteredDocuments = useMemo(() => documents.filter((document) => {
    const search = searchText.trim().toLowerCase();
    const matchesSearch = !search || [document.title, document.document_number, document.entity_type, document.object_id, document.document_type_display].some((value) => String(value || '').toLowerCase().includes(search));
    return matchesSearch && (typeFilter === 'all' || document.document_type === typeFilter);
  }), [documents, searchText, typeFilter]);

  const handleExport = async (format) => {
    if (!filteredDocuments.length) {
      message.info('لا توجد مستندات للتصدير');
      return;
    }
    const headers = ['العنوان', 'النوع', 'الكيان المرتبط', 'رقم المستند', 'تاريخ الانتهاء'];
    const rows = filteredDocuments.map((document) => ({
      'العنوان': document.title,
      'النوع': document.document_type_display || typeLabels[document.document_type] || 'أخرى',
      'الكيان المرتبط': `${document.entity_type || '—'} #${document.object_id || '—'}`,
      'رقم المستند': document.document_number || '',
      'تاريخ الانتهاء': document.expires_at ? dayjs(document.expires_at).format('YYYY-MM-DD') : '',
    }));
    try {
      await downloadExport('/reports/export/', format, 'سجل_المستندات', { title: 'سجل المستندات', headers, rows });
      message.success(`تم تصدير المستندات بصيغة ${format.toUpperCase()}`);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تصدير المستندات');
    }
  };

  const columns = [
    { title: 'العنوان', dataIndex: 'title', key: 'title', render: (value) => <strong>{value || 'مستند بدون عنوان'}</strong> },
    { title: 'النوع', dataIndex: 'document_type_display', key: 'type', render: (value, record) => <Tag icon={<FileTextOutlined />}>{value || typeLabels[record.document_type] || 'أخرى'}</Tag> },
    { title: 'الكيان المرتبط', dataIndex: 'entity_type', key: 'entity_type', render: (value, record) => `${value || '—'} #${record.object_id || '—'}` },
    { title: 'رقم المستند', dataIndex: 'document_number', key: 'document_number', render: (value) => value || '—' },
    { title: 'ينتهي في', dataIndex: 'expires_at', key: 'expires_at', render: (value) => value ? dayjs(value).format('YYYY-MM-DD') : 'غير محدد' },
    { title: 'الحالة', key: 'status', render: (_, record) => { if (!record.expires_at) return <Badge status="default" text="بدون انتهاء" />; const days = dayjs(record.expires_at).diff(dayjs(), 'day'); return <Badge status={days < 0 ? 'error' : days <= 30 ? 'warning' : 'success'} text={days < 0 ? 'منتهي' : days <= 30 ? 'قريب الانتهاء' : 'ساري'} />; } },
    { title: 'المرفق', dataIndex: 'attachment', key: 'attachment', render: (value) => value ? <a href={value} target="_blank" rel="noreferrer">فتح الملف</a> : '—' },
  ];

  return (
    <div dir="rtl" className="documents-page">
      <div className="page-header documents-page-header" style={{ marginBottom: 20 }}>
        <div><h1 style={{ marginBottom: 4 }}>مركز المستندات</h1><span style={{ color: '#64748b' }}>المستندات المرتبطة بالسائقين والسيارات والصيانة والتشغيل</span></div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Button icon={<ReloadOutlined />} onClick={loadDocuments} loading={loading}>تحديث</Button>
          <Button onClick={() => handleExport('pdf')}>PDF</Button>
          <Button onClick={() => handleExport('xlsx')}>Excel</Button>
          <Button onClick={() => handleExport('csv')}>CSV</Button>
        </div>
      </div>
      <Row gutter={[16, 16]} style={{ marginBottom: 20 }}><Col xs={24} sm={8}><Card><Statistic title="إجمالي المستندات" value={documents.length} prefix={<FileTextOutlined />} /></Card></Col><Col xs={24} sm={8}><Card><Statistic title="قريبة الانتهاء" value={expiringDocuments.length} valueStyle={{ color: '#d46b08' }} prefix={<ExclamationCircleOutlined />} /></Card></Col><Col xs={24} sm={8}><Card><Statistic title="منتهية" value={expiredDocuments.length} valueStyle={{ color: '#cf1322' }} prefix={<CheckCircleOutlined />} /></Card></Col></Row>
      {expiredDocuments.length > 0 && <Alert type="error" showIcon message={`يوجد ${expiredDocuments.length} مستند منتهي`} style={{ marginBottom: 12 }} />}
      {expiringDocuments.length > 0 && <Alert type="warning" showIcon message={`يوجد ${expiringDocuments.length} مستند يقترب من الانتهاء`} style={{ marginBottom: 20 }} />}
      <Card><Row gutter={[12, 12]} style={{ marginBottom: 16 }}><Col xs={24} md={16}><Input allowClear prefix="🔎" placeholder="ابحث بعنوان المستند أو رقمه أو الكيان المرتبط" value={searchText} onChange={(event) => setSearchText(event.target.value)} /></Col><Col xs={24} md={8}><Select value={typeFilter} onChange={setTypeFilter} style={{ width: '100%' }} options={[{ value: 'all', label: 'كل الأنواع' }, ...Object.entries(typeLabels).map(([value, label]) => ({ value, label }))]} /></Col></Row><Spin spinning={loading}>{filteredDocuments.length ? <Table columns={columns} dataSource={filteredDocuments} rowKey="id" pagination={{ pageSize: 15 }} scroll={{ x: 1000 }} /> : <Empty description="لا توجد مستندات مطابقة" />}</Spin></Card>
    </div>
  );
};

export default Documents;
