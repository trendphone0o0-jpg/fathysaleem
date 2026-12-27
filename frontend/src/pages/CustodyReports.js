import React, { useState, useEffect } from 'react';
import {
  Card,
  Row,
  Col,
  Statistic,
  Table,
  Select,
  Button,
  Space,
  Spin,
  message,
  Empty,
  Tag,
  Progress,
} from 'antd';
import {
  FileExcelOutlined,
  PrinterOutlined,
} from '@ant-design/icons';
import { branchAPI, downloadExport } from '../services/api';

function CustodyReports() {
  const [branches, setBranches] = useState([]);
  const [selectedBranch, setSelectedBranch] = useState(null);
  const [loading, setLoading] = useState(false);
  const [statistics, setStatistics] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    fetchBranches();
    fetchSummary();
  }, []);

  const fetchBranches = async () => {
    try {
      setLoading(true);
      const response = await branchAPI.getBranches();
      const branchList = response.data.results || response.data;
      setBranches(branchList);
      if (branchList.length > 0) {
        setSelectedBranch(branchList[0].id);
        await fetchBranchData(branchList[0].id);
      }
    } catch (error) {
      console.error('خطأ في تحميل الفروع:', error);
      message.error('فشل تحميل الفروع');
    } finally {
      setLoading(false);
    }
  };

  const fetchSummary = async () => {
    try {
      const response = await branchAPI.getAllBranchesSummary();
      setSummary(response.data);
    } catch (error) {
      console.error('خطأ في تحميل الملخص:', error);
    }
  };

  const fetchBranchData = async (branchId) => {
    try {
      const [statsRes, transRes] = await Promise.all([
        branchAPI.getCustodyStatistics(branchId),
        branchAPI.getCustodyTransactions(branchId),
      ]);
      setStatistics(statsRes.data);
      setTransactions(transRes.data.results || transRes.data);
    } catch (error) {
      console.error('خطأ في تحميل البيانات:', error);
      message.error('فشل تحميل البيانات');
    }
  };

  const handleBranchChange = async (branchId) => {
    setSelectedBranch(branchId);
    await fetchBranchData(branchId);
  };

  const getCurrentBranch = () => {
    return branches.find(b => b.id === selectedBranch);
  };

  const transactionColumns = [
    {
      title: 'رقم الجولة',
      dataIndex: 'journey_number',
      key: 'journey_number',
      width: 120,
    },
    {
      title: 'نوع العملية',
      dataIndex: 'transaction_type_display',
      key: 'transaction_type_display',
      render: (text) => {
        const colors = {
          'خصم عهدة': 'red',
          'استرجاع عهدة': 'green',
          'إضافة عهدة': 'blue',
        };
        return <Tag color={colors[text]}>{text}</Tag>;
      },
      width: 120,
    },
    {
      title: 'المبلغ',
      dataIndex: 'amount',
      key: 'amount',
      render: (amount) => `${Number(amount).toFixed(2)} ج.م`,
      width: 100,
    },
    {
      title: 'التاريخ',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date) => new Date(date).toLocaleDateString('ar-EG'),
      width: 120,
    },
    {
      title: 'ملاحظات',
      dataIndex: 'notes',
      key: 'notes',
      width: 200,
    },
  ];

  const handleExportExcel = async () => {
    if (!transactions.length) {
      message.info('لا توجد حركات عهد للتصدير');
      return;
    }
    const headers = ['رقم الجولة', 'نوع العملية', 'المبلغ', 'التاريخ', 'ملاحظات'];
    const rows = transactions.map((item) => ({
      'رقم الجولة': item.journey_number || '',
      'نوع العملية': item.transaction_type_display || '',
      'المبلغ': item.amount,
      'التاريخ': item.created_at ? new Date(item.created_at).toLocaleDateString('ar-EG') : '',
      'ملاحظات': item.notes || '',
    }));
    try {
      await downloadExport('/reports/export/', 'xlsx', `تقرير_عهدة_${getCurrentBranch()?.code || 'الفرع'}`, { title: 'تقرير العهد', headers, rows });
      message.success('تم تصدير تقرير العهد');
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تصدير تقرير العهد');
    }
  };

  const handlePrint = () => {
    window.print();
  };

  return (
    <div style={{ padding: '24px' }}>
      <Card title="📊 تقارير العهد" style={{ marginBottom: '24px' }}>
        <Row gutter={16}>
          <Col span={12}>
            <Select
              style={{ width: '100%' }}
              placeholder="اختر الفرع"
              value={selectedBranch}
              onChange={handleBranchChange}
              options={branches.map(b => ({
                value: b.id,
                label: `${b.name} (${b.code})`,
              }))}
            />
          </Col>
          <Col span={12}>
            <Space>
              <Button
                icon={<FileExcelOutlined />}
                onClick={handleExportExcel}
              >
                تصدير Excel
              </Button>
              <Button
                icon={<PrinterOutlined />}
                onClick={handlePrint}
              >
                طباعة
              </Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Spin spinning={loading}>
        {statistics && getCurrentBranch() && (
          <>
            {/* ملخص الفرع */}
            <Card title="📈 ملخص الفرع" style={{ marginBottom: '24px' }}>
              <Row gutter={16}>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="العهدة الإجمالية"
                    value={statistics.custody.total}
                    precision={2}
                    suffix="ج.م"
                    valueStyle={{ color: '#1890ff' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="المستخدمة"
                    value={statistics.custody.used}
                    precision={2}
                    suffix="ج.م"
                    valueStyle={{ color: '#ff4d4f' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="الرصيد المتبقي"
                    value={statistics.custody.remaining}
                    precision={2}
                    suffix="ج.م"
                    valueStyle={{ color: '#52c41a' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="نسبة الاستخدام"
                    value={statistics.custody.usage_percentage}
                    precision={2}
                    suffix="%"
                    valueStyle={{ color: '#faad14' }}
                  />
                </Col>
              </Row>
              
              {/* شريط التقدم */}
              <div style={{ marginTop: '16px' }}>
                <Progress
                  percent={statistics.custody.usage_percentage}
                  status={
                    statistics.custody.usage_percentage >= 90
                      ? 'exception'
                      : statistics.custody.usage_percentage >= 70
                      ? 'normal'
                      : 'success'
                  }
                />
              </div>
            </Card>

            {/* إحصائيات العمليات */}
            <Card title="💰 إحصائيات العمليات" style={{ marginBottom: '24px' }}>
              <Row gutter={16}>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="إجمالي العمليات"
                    value={statistics.transactions.total}
                    valueStyle={{ color: '#1890ff' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="إجمالي الخصومات"
                    value={statistics.transactions.deducted}
                    precision={2}
                    suffix="ج.م"
                    valueStyle={{ color: '#ff4d4f' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="إجمالي الاسترجاعات"
                    value={statistics.transactions.refunded}
                    precision={2}
                    suffix="ج.م"
                    valueStyle={{ color: '#52c41a' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={6}>
                  <Statistic
                    title="إجمالي الإضافات"
                    value={statistics.transactions.added}
                    precision={2}
                    suffix="ج.م"
                    valueStyle={{ color: '#13c2c2' }}
                  />
                </Col>
              </Row>
            </Card>

            {/* إحصائيات التنبيهات */}
            <Card title="⚠️ إحصائيات التنبيهات" style={{ marginBottom: '24px' }}>
              <Row gutter={16}>
                <Col xs={24} sm={12} md={8}>
                  <Statistic
                    title="إجمالي التنبيهات"
                    value={statistics.alerts.total}
                    valueStyle={{ color: '#1890ff' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={8}>
                  <Statistic
                    title="تنبيهات معلقة"
                    value={statistics.alerts.unacknowledged}
                    valueStyle={{ color: '#ff4d4f' }}
                  />
                </Col>
                <Col xs={24} sm={12} md={8}>
                  <Statistic
                    title="تنبيهات حرجة"
                    value={statistics.alerts.critical}
                    valueStyle={{ color: '#ff7875' }}
                  />
                </Col>
              </Row>
            </Card>

            {/* جدول العمليات */}
            <Card title="📋 سجل العمليات" style={{ marginBottom: '24px' }}>
              {transactions.length > 0 ? (
                <Table
                  columns={transactionColumns}
                  dataSource={transactions}
                  rowKey="id"
                  pagination={{ pageSize: 10 }}
                  size="small"
                  scroll={{ x: 800 }}
                />
              ) : (
                <Empty description="لا توجد عمليات" />
              )}
            </Card>
          </>
        )}

        {/* ملخص جميع الفروع */}
        {summary && (
          <Card title="🏢 ملخص جميع الفروع" style={{ marginBottom: '24px' }}>
            <Row gutter={16} style={{ marginBottom: '24px' }}>
              <Col xs={24} sm={12} md={6}>
                <Statistic
                  title="إجمالي الفروع"
                  value={summary.total_branches}
                  valueStyle={{ color: '#1890ff' }}
                />
              </Col>
              <Col xs={24} sm={12} md={6}>
                <Statistic
                  title="إجمالي العهد"
                  value={summary.branches.reduce((sum, b) => sum + b.total_custody, 0)}
                  precision={2}
                  suffix="ج.م"
                  valueStyle={{ color: '#52c41a' }}
                />
              </Col>
              <Col xs={24} sm={12} md={6}>
                <Statistic
                  title="الرصيد المتبقي"
                  value={summary.branches.reduce((sum, b) => sum + b.remaining_custody, 0)}
                  precision={2}
                  suffix="ج.م"
                  valueStyle={{ color: '#13c2c2' }}
                />
              </Col>
              <Col xs={24} sm={12} md={6}>
                <Statistic
                  title="تنبيهات معلقة"
                  value={summary.branches.reduce((sum, b) => sum + b.unacknowledged_alerts, 0)}
                  valueStyle={{ color: summary.branches.reduce((sum, b) => sum + b.unacknowledged_alerts, 0) > 0 ? '#ff4d4f' : '#52c41a' }}
                />
              </Col>
            </Row>

            {/* جدول الفروع */}
            <Table
              columns={[
                {
                  title: 'الفرع',
                  dataIndex: 'name',
                  key: 'name',
                  render: (text, record) => `${text} (${record.code})`,
                },
                {
                  title: 'العهدة الإجمالية',
                  dataIndex: 'total_custody',
                  key: 'total_custody',
                  render: (value) => `${Number(value).toFixed(2)} ج.م`,
                },
                {
                  title: 'الرصيد المتبقي',
                  dataIndex: 'remaining_custody',
                  key: 'remaining_custody',
                  render: (value, record) => {
                    const numValue = Number(value);
                    const numTotal = Number(record.total_custody);
                    const percentage = (numValue / numTotal * 100).toFixed(1);
                    return (
                      <span>
                        {numValue.toFixed(2)} ج.م ({percentage}%)
                      </span>
                    );
                  },
                },
                {
                  title: 'نسبة الاستخدام',
                  dataIndex: 'usage_percentage',
                  key: 'usage_percentage',
                  render: (value) => (
                    <Progress
                      type="circle"
                      percent={Math.round(value)}
                      width={50}
                      strokeColor={
                        value >= 90
                          ? '#ff4d4f'
                          : value >= 70
                          ? '#faad14'
                          : '#52c41a'
                      }
                    />
                  ),
                },
                {
                  title: 'التنبيهات',
                  dataIndex: 'unacknowledged_alerts',
                  key: 'unacknowledged_alerts',
                  render: (value, record) => {
                    if (record.critical_alerts > 0) {
                      return <Tag color="red">🔴 {record.critical_alerts} حرجة</Tag>;
                    }
                    if (value > 0) {
                      return <Tag color="orange">⚠️ {value} معلقة</Tag>;
                    }
                    return <Tag color="green">✓ لا توجد</Tag>;
                  },
                },
              ]}
              dataSource={summary.branches}
              rowKey="id"
              pagination={{ pageSize: 10 }}
              size="small"
              scroll={{ x: 900 }}
            />
          </Card>
        )}
      </Spin>
    </div>
  );
}

export default CustodyReports;
