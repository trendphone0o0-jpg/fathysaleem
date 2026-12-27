import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Modal from '../components/AppModal';
import { Avatar, Badge, Card, Col, Descriptions, Empty, Input, Row, Select, Spin, Statistic, Table, Tag, message, Button } from 'antd';
import { ReloadOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import { authAPI } from '../services/api';

const roleLabels = { manager: 'مدير', staff: 'موظف', driver: 'سائق' };

const Employees = () => {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');
  const [selectedEmployee, setSelectedEmployee] = useState(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const response = await authAPI.getUsers();
      setUsers(response.data.results || response.data || []);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تحميل دليل الموظفين');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadUsers(); }, [loadUsers]);

  const employees = users.filter((user) => user.role !== 'driver');
  const filteredEmployees = useMemo(() => employees.filter((employee) => {
    const search = searchText.trim().toLowerCase();
    const name = `${employee.first_name || ''} ${employee.last_name || ''} ${employee.username || ''}`;
    const matchesSearch = !search || [name, employee.phone, employee.national_id].some((value) => String(value || '').toLowerCase().includes(search));
    return matchesSearch && (roleFilter === 'all' || employee.role === roleFilter);
  }), [employees, searchText, roleFilter]);

  const columns = [
    { title: 'الموظف', key: 'name', render: (_, record) => <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}><Avatar icon={<UserOutlined />} /> <div><strong>{`${record.first_name || ''} ${record.last_name || ''}`.trim() || record.username}</strong><div style={{ color: '#64748b', fontSize: 12 }}>@{record.username}</div></div></div> },
    { title: 'الدور', dataIndex: 'role_display', key: 'role', render: (value, record) => <Tag color={record.role === 'manager' ? 'gold' : 'blue'}>{value || roleLabels[record.role] || record.role}</Tag> },
    { title: 'الهاتف', dataIndex: 'phone', key: 'phone', render: (value) => value || '—' },
    { title: 'الرقم القومي', dataIndex: 'national_id', key: 'national_id', render: (value) => value || '—' },
    { title: 'الحالة', dataIndex: 'is_active', key: 'status', render: (active) => <Badge status={active ? 'success' : 'error'} text={active ? 'نشط' : 'غير نشط'} /> },
    { title: 'تاريخ التسجيل', dataIndex: 'created_at', key: 'created_at', render: (value) => value ? new Date(value).toLocaleDateString('ar-EG') : '—' },
    { title: 'الملف', key: 'profile', render: (_, record) => <Button size="small" type="link" onClick={() => setSelectedEmployee(record)}>عرض الملف</Button> },
  ];

  return (
    <div dir="rtl" className="admin-directory-page">
      <div className="page-header admin-directory-header" style={{ marginBottom: 20 }}><div><h1 style={{ marginBottom: 4 }}>دليل الموظفين</h1><span style={{ color: '#64748b' }}>الموظفون والمديرون والحسابات المرتبطة بالتشغيل</span></div><Button icon={<ReloadOutlined />} onClick={loadUsers} loading={loading}>تحديث</Button></div>
      <Row gutter={[16, 16]} style={{ marginBottom: 20 }}><Col xs={24} sm={8}><Card><Statistic title="إجمالي الموظفين" value={employees.length} prefix={<TeamOutlined />} /></Card></Col><Col xs={24} sm={8}><Card><Statistic title="المديرون" value={employees.filter((user) => user.role === 'manager').length} /></Card></Col><Col xs={24} sm={8}><Card><Statistic title="الحسابات النشطة" value={employees.filter((user) => user.is_active).length} valueStyle={{ color: '#389e0d' }} /></Card></Col></Row>
      <Card><Row gutter={[12, 12]} style={{ marginBottom: 16 }}><Col xs={24} md={16}><Input allowClear prefix="🔎" placeholder="ابحث بالاسم أو المستخدم أو الهاتف" value={searchText} onChange={(event) => setSearchText(event.target.value)} /></Col><Col xs={24} md={8}><Select value={roleFilter} onChange={setRoleFilter} style={{ width: '100%' }} options={[{ value: 'all', label: 'كل الأدوار' }, { value: 'staff', label: 'موظف' }, { value: 'manager', label: 'مدير' }]} /></Col></Row><Spin spinning={loading}>{filteredEmployees.length ? <Table columns={columns} dataSource={filteredEmployees} rowKey="id" pagination={{ pageSize: 15 }} scroll={{ x: 900 }} /> : <Empty description="لا يوجد موظفون مطابقون" />}</Spin></Card>
      <Modal title="ملف الموظف" open={Boolean(selectedEmployee)} onCancel={() => setSelectedEmployee(null)} footer={null} width={650}>
        {selectedEmployee && <>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 20 }}>
            <Avatar size={64} icon={<UserOutlined />} />
            <div><h2 style={{ margin: 0 }}>{`${selectedEmployee.first_name || ''} ${selectedEmployee.last_name || ''}`.trim() || selectedEmployee.username}</h2><div style={{ color: '#64748b' }}>@{selectedEmployee.username}</div></div>
          </div>
          <Descriptions bordered column={1} size="small">
            <Descriptions.Item label="الدور">{selectedEmployee.role_display || roleLabels[selectedEmployee.role] || selectedEmployee.role}</Descriptions.Item>
            <Descriptions.Item label="الهاتف">{selectedEmployee.phone || '—'}</Descriptions.Item>
            <Descriptions.Item label="الرقم القومي">{selectedEmployee.national_id || '—'}</Descriptions.Item>
            <Descriptions.Item label="الحالة"><Badge status={selectedEmployee.is_active ? 'success' : 'error'} text={selectedEmployee.is_active ? 'نشط' : 'غير نشط'} /></Descriptions.Item>
            <Descriptions.Item label="تاريخ التسجيل">{selectedEmployee.created_at ? new Date(selectedEmployee.created_at).toLocaleDateString('ar-EG') : '—'}</Descriptions.Item>
          </Descriptions>
        </>}
      </Modal>
    </div>
  );
};

export default Employees;
