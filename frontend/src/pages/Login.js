import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Form, Input, Button, Card, message, Typography } from 'antd';
import { UserOutlined, LockOutlined } from '@ant-design/icons';
import { authAPI } from '../services/api';

const { Title } = Typography;

const Login = ({ onLogin }) => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const onFinish = async (values) => {
    setLoading(true);
    try {
      const response = await authAPI.login(values);
      console.log('Login success:', response.data);
      localStorage.setItem('token', response.data.token);
      onLogin(response.data.user);
      navigate('/', { replace: true });
      message.success('تم تسجيل الدخول بنجاح');
    } catch (error) {
      console.error('Login error:', error);
      console.error('Response data:', error.response?.data);
      console.error('Response status:', error.response?.status);
      
      let errorMsg = 'فشل تسجيل الدخول';
      if (error.response) {
        const data = error.response.data;
        if (typeof data === 'object') {
          if (Array.isArray(data.non_field_errors)) errorMsg = data.non_field_errors[0];
          else if (data.detail) errorMsg = data.detail;
          else if (data.username) errorMsg = data.username[0];
          else if (data.password) errorMsg = data.password[0];
          else errorMsg = JSON.stringify(data);
        } else {
          errorMsg = String(data);
        }
      } else if (error.message) {
        errorMsg = error.message;
      }
      message.error(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">
      <Card className="login-card">
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <Title level={2}>نظام إدارة الجراج</Title>
          <p>تسجيل الدخول</p>
        </div>
        
        <Form
          name="login"
          onFinish={onFinish}
          size="large"
          direction="rtl"
        >
          <Form.Item
            name="username"
            rules={[{ required: true, message: 'الرجاء إدخال اسم المستخدم' }]}
          >
            <Input
              prefix={<UserOutlined />}
              placeholder="اسم المستخدم"
              dir="rtl"
              autoComplete="username"
              allowClear
            />
          </Form.Item>

          <Form.Item
            name="password"
            rules={[{ required: true, message: 'الرجاء إدخال كلمة المرور' }]}
          >
            <Input.Password
              prefix={<LockOutlined />}
              placeholder="كلمة المرور"
              dir="rtl"
              autoComplete="current-password"
            />
          </Form.Item>

          <Form.Item>
            <Button
              type="primary"
              htmlType="submit"
              loading={loading}
              block
            >
              تسجيل الدخول
            </Button>
          </Form.Item>
        </Form>

      </Card>
    </div>
  );
};

export default Login;
