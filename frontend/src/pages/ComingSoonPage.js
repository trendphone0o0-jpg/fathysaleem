import React from 'react';
import { Card, Typography, Alert, Button, Space } from 'antd';
import { ArrowLeftOutlined, ToolOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

const { Title, Paragraph } = Typography;

const ComingSoonPage = ({ title = 'قيد التطوير', description = 'هذه الوحدة ستُضاف في المرحلة القادمة ضمن الهيكل الحالي للنظام.' }) => {
  const navigate = useNavigate();

  return (
    <div style={{ padding: 24 }}>
      <Card
        style={{
          maxWidth: 900,
          margin: '0 auto',
          borderRadius: 16,
          boxShadow: '0 8px 24px rgba(0,0,0,0.08)',
        }}
      >
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
          <div style={{ textAlign: 'center' }}>
            <ToolOutlined style={{ fontSize: 54, color: '#fa8c16', marginBottom: 16 }} />
            <Title level={2} style={{ marginBottom: 8 }}>{title}</Title>
            <Paragraph style={{ fontSize: 16, color: '#666', margin: 0 }}>
              {description}
            </Paragraph>
          </div>

          <Alert
            type="warning"
            showIcon
            message="الوحدة الحالية في مرحلة التخطيط / التطوير"
            description="تم تجهيز هيكل القائمة والتنقل، وسيتم ربط هذه الصفحة بالمنطق الكامل عند اكتمال الوحدة المطلوبة."
          />

          <div style={{ textAlign: 'center' }}>
            <Button type="primary" icon={<ArrowLeftOutlined />} onClick={() => navigate('/')}>
              العودة إلى لوحة التحكم
            </Button>
          </div>
        </Space>
      </Card>
    </div>
  );
};

export default ComingSoonPage;
