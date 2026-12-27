import React, { useEffect, useState } from 'react';
import { Card, Row, Col, Spin, Tag, Typography, List, Empty, Table, Select, message, Switch, Button } from 'antd';
import { BarChartOutlined, FileTextOutlined, BellOutlined, AuditOutlined, ReloadOutlined } from '@ant-design/icons';
import { reportAPI, authAPI } from '../services/api';

const { Title, Text } = Typography;

const ControlCenter = ({ user }) => {
  const [loading, setLoading] = useState(true);
  const [users, setUsers] = useState([]);
  const [data, setData] = useState({
    kpis: {},
    recent_notifications: [],
    recent_audit: [],
  });

  const load = async () => {
      try {
        const [reportResponse, usersResponse] = await Promise.all([
          reportAPI.getControlCenter(),
          authAPI.getUsers(),
        ]);
        setData(reportResponse.data || { kpis: {}, recent_notifications: [], recent_audit: [] });
        setUsers(usersResponse.data.results || usersResponse.data);
      } catch (error) {
        console.error('Failed to load control center data:', error);
      } finally {
        setLoading(false);
      }
  };

  useEffect(() => {
    load();
  }, []);

  const handleRoleChange = async (record, role) => {
    if (record.id === user?.id) {
      message.warning('لا يمكن تغيير دور حسابك الإداري من هذه الصفحة');
      return;
    }
    try {
      const response = await authAPI.updateUserRole(record.id, { role });
      setUsers((current) => current.map((item) => item.id === record.id ? (response.data || { ...item, role }) : item));
      message.success('تم تحديث دور المستخدم وصلاحياته');
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحديث صلاحية المستخدم');
    }
  };

  const kpis = data.kpis || {};
  const metricCards = [
    { label: 'التقارير', value: kpis.total_reports ?? 0, icon: <FileTextOutlined />, color: '#4f46e5' },
    { label: 'الوثائق', value: kpis.total_documents ?? 0, icon: <BarChartOutlined />, color: '#0ea5e9' },
    { label: 'التنبيهات غير المقروءة', value: kpis.unread_notifications ?? 0, icon: <BellOutlined />, color: '#f59e0b' },
    { label: 'أحداث التدقيق/24h', value: kpis.audit_events_24h ?? 0, icon: <AuditOutlined />, color: '#10b981' },
  ];

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 300 }}>
        <Spin size="large" tip="جاري تحميل لوحة التحكم المركزية..." />
      </div>
    );
  }

  return (
    <div dir="rtl" style={{ padding: 16 }}>
      <div className="control-center-header">
        <div>
          <Title level={2}>لوحة التحكم المركزية</Title>
          <Text type="secondary">الملخص التنفيذي للعمليات والوثائق والتنبيهات والتدقيق</Text>
        </div>
        <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>تحديث</Button>
      </div>

      <Row gutter={[16, 16]} style={{ marginTop: 18 }}>
        {metricCards.map((item) => (
          <Col xs={24} sm={12} md={6} key={item.label}>
            <Card style={{ borderRadius: 12, border: `1px solid ${item.color}22`, boxShadow: '0 8px 24px rgba(0,0,0,0.04)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <div style={{ fontSize: 24, color: item.color }}>{item.icon}</div>
                <Tag color={item.color}>{item.label}</Tag>
              </div>
              <div style={{ fontSize: 30, fontWeight: 800 }}>{item.value}</div>
            </Card>
          </Col>
        ))}
      </Row>

      {user?.role === 'manager' && (
        <Card title="صلاحيات الموظفين والأدوار" style={{ marginTop: 24 }}>
          <Table
            size="middle"
            rowKey="id"
            dataSource={users}
            pagination={{ pageSize: 10 }}
            scroll={{ x: 800 }}
            columns={[
              { title: 'المستخدم', key: 'username', render: (_, record) => record.full_name || record.username || record.first_name || '—' },
              { title: 'اسم الدخول', dataIndex: 'username', key: 'login' },
              { title: 'الدور الحالي', dataIndex: 'role', key: 'role', render: (value) => <Tag color={value === 'manager' ? 'red' : value === 'staff' ? 'blue' : 'default'}>{value === 'manager' ? 'مدير' : value === 'staff' ? 'موظف' : 'سائق'}</Tag> },
              { title: 'الدور الجديد', key: 'change', render: (_, record) => (
                <Select
                  value={record.role}
                  style={{ width: 180 }}
                  disabled={record.id === user?.id}
                  onChange={(role) => handleRoleChange(record, role)}
                  options={[
                    { value: 'manager', label: 'مدير' },
                    { value: 'staff', label: 'موظف' },
                    { value: 'driver', label: 'سائق' },
                  ]}
                />
              ) },
            ]}
          />
        </Card>
      )}

      <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
        <Col xs={24} lg={12}>
          <Card title="التنبيهات الأخيرة" style={{ borderRadius: 12 }}>
            {data.recent_notifications?.length ? (
              <List
                dataSource={data.recent_notifications}
                renderItem={(item) => (
                  <List.Item>
                    <List.Item.Meta
                      title={item.title || 'تنبيه'}
                      description={item.message || item.body || 'لا يوجد وصف'}
                    />
                    {!item.read_at && <Tag color="gold">جديد</Tag>}
                  </List.Item>
                )}
              />
            ) : (
              <Empty description="لا توجد تنبيهات جديدة" />
            )}
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card title="النشاط الأخير" style={{ borderRadius: 12 }}>
            {data.recent_audit?.length ? (
              <List
                dataSource={data.recent_audit}
                renderItem={(item) => (
                  <List.Item>
                    <List.Item.Meta
                      title={item.action || 'إجراء'}
                      description={`${item.entity_type || 'كيان'} • ${item.device || 'غير محدد'}`}
                    />
                  </List.Item>
                )}
              />
            ) : (
              <Empty description="لا توجد سجلات تدقيق حديثة" />
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default ControlCenter;
