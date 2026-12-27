import React from 'react';
import { Card, Col, Row, Typography } from 'antd';
import {
  BarChartOutlined,
  CarOutlined,
  DollarOutlined,
  TeamOutlined,
  ToolOutlined,
  ApartmentOutlined,
  ArrowRightOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

const { Title, Text } = Typography;

const reportDomains = [
  {
    key: 'fleet',
    title: 'الأسطول',
    description: 'أداء السيارات والاستخدام والتكلفة',
    path: '/reports?type=vehicles',
    icon: <CarOutlined />,
    color: '#1677ff',
  },
  {
    key: 'drivers',
    title: 'السائقون',
    description: 'الرحلات والأجور والأداء',
    path: '/reports?type=drivers',
    icon: <TeamOutlined />,
    color: '#13a8a8',
  },
  {
    key: 'companies',
    title: 'الشركات والخطوط',
    description: 'الرحلات والمسافات ومستحقات الشركات',
    path: '/reports?type=summary',
    icon: <ApartmentOutlined />,
    color: '#d48806',
  },
  {
    key: 'finance',
    title: 'المالية',
    description: 'الإيرادات والتسويات والمصروفات',
    path: '/reports?type=financial',
    icon: <DollarOutlined />,
    color: '#389e0d',
  },
  {
    key: 'maintenance',
    title: 'الصيانة',
    description: 'أوامر الصيانة والقطع المستبدلة والورش الخارجية',
    path: '/maintenance',
    icon: <ToolOutlined />,
    color: '#cf1322',
  },
  {
    key: 'inventory',
    title: 'المخازن وقطع الغيار',
    description: 'التوريد والاستلام والجرد والحركات والتنبيهات',
    path: '/spare-parts-reports',
    icon: <BarChartOutlined />,
    color: '#1677ff',
  },
  {
    key: 'custody',
    title: 'العهد وقطع الغيار',
    description: 'حركة العهد والمخزون والمشتريات',
    path: '/custody-reports',
    icon: <BarChartOutlined />,
    color: '#722ed1',
  },
];

const ReportSelector = () => {
  const navigate = useNavigate();

  return (
    <div dir="rtl" style={{ maxWidth: 1180, margin: '0 auto' }}>
      <div style={{ marginBottom: 28 }}>
        <Text style={{ color: '#1677ff', fontWeight: 700 }}>مركز التقارير</Text>
        <Title level={1} style={{ margin: '8px 0' }}>ماذا تريد أن تعرف؟</Title>
        <Text type="secondary">اختر مجال العمل للوصول إلى التقرير المناسب.</Text>
      </div>
      <Row gutter={[18, 18]}>
        {reportDomains.map((domain) => (
          <Col xs={24} sm={12} lg={8} key={domain.key}>
            <Card
              hoverable
              role="button"
              tabIndex={0}
              onClick={() => navigate(domain.path)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault();
                  navigate(domain.path);
                }
              }}
              style={{ height: '100%', borderTop: `4px solid ${domain.color}` }}
              styles={{ body: { minHeight: 150, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' } }}
            >
              <div>
                <div style={{ fontSize: 30, color: domain.color, marginBottom: 16 }}>{domain.icon}</div>
                <Title level={3} style={{ margin: 0 }}>{domain.title}</Title>
                <Text type="secondary">{domain.description}</Text>
              </div>
              <div style={{ color: domain.color, marginTop: 18, fontWeight: 600 }}>
                فتح التقارير <ArrowRightOutlined />
              </div>
            </Card>
          </Col>
        ))}
      </Row>
    </div>
  );
};

export default ReportSelector;
