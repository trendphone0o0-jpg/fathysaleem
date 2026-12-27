import React, { useState, useEffect, useCallback } from 'react';
import {
  Table,
  Button,
  Space,
  Card,
  Row,
  Col,
  DatePicker,
  Select,
  Tag,
  message,
  Modal,
  Spin,
} from 'antd';
import {
  EyeOutlined,
  DeleteOutlined,
  DownloadOutlined,
  ReloadOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import 'dayjs/locale/ar';
import { downloadExport, journeyAPI } from '../services/api';
import TripCardPreview from '../components/TripCardPreview';

dayjs.locale('ar');

const TripCardArchive = ({ user }) => {
  const [tripCards, setTripCards] = useState([]);
  const [loading, setLoading] = useState(false);
  const [previewVisible, setPreviewVisible] = useState(false);
  const [selectedCard, setSelectedCard] = useState(null);
  const [filterStatus, setFilterStatus] = useState(null);
  const [filterDriver, setFilterDriver] = useState(null);
  const [filterDateRange, setFilterDateRange] = useState(null);
  const [drivers, setDrivers] = useState([]);
  const [journeyData, setJourneyData] = useState(null);

  // جلب الكروت
  const fetchTripCards = useCallback(async () => {
    setLoading(true);
    try {
      // جلب جميع الرحلات لإنشاء أرشيف الكروت
      const response = await journeyAPI.getJourneys({});
      const journeys = response.data.results || response.data;
      
      // تحويل الرحلات إلى كروت
      const cards = journeys.map((journey) => ({
        id: journey.id,
        journey_id: journey.id,
        journey_number: journey.journey_number,
        driver_name: journey.driver_name,
        vehicle_plate: journey.vehicle_info?.plate_number,
        vehicle_model: journey.vehicle_info?.model,
        status: journey.status === 'completed' ? 'completed' : 'draft',
        legs_count: journey.legs?.length || 0,
        start_date: journey.start_date,
        end_date: journey.end_date,
        created_at: journey.created_at,
        total_distance: journey.total_distance || 0,
        total_salaries: journey.total_salaries || 0,
        calculated_final_salary: journey.calculated_final_salary || 0,
        journey_data: journey,
      }));

      setTripCards(cards);
      
      // استخراج قائمة السائقين
      const uniqueDrivers = [...new Set(journeys.map(j => j.driver_name))];
      setDrivers(uniqueDrivers.map((name, index) => ({
        id: index,
        name,
      })));
    } catch (error) {
      console.error('Error fetching trip cards:', error);
      message.error('فشل في جلب أرشيف الكروت');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTripCards();
  }, [fetchTripCards]);

  // الفلترة
  const filteredCards = tripCards.filter((card) => {
    if (filterStatus && card.status !== filterStatus) return false;
    if (filterDriver && card.driver_name !== filterDriver) return false;
    if (filterDateRange && filterDateRange.length === 2) {
      const cardDate = dayjs(card.start_date);
      if (
        cardDate.isBefore(dayjs(filterDateRange[0])) ||
        cardDate.isAfter(dayjs(filterDateRange[1]))
      ) {
        return false;
      }
    }
    return true;
  });

  // عرض المعاينة
  const handlePreview = async (card) => {
    try {
      const response = await journeyAPI.getJourney(card.journey_id);
      setJourneyData(response.data);
      setSelectedCard(card);
      setPreviewVisible(true);
    } catch (error) {
      message.error('فشل في تحميل بيانات الكارت');
    }
  };

  // حذف
  const handleDelete = async (cardId) => {
    Modal.confirm({
      title: 'تأكيد الحذف',
      content: 'هل تريد حذف هذا الكارت من الأرشيف؟',
      okText: 'نعم، احذف',
      cancelText: 'إلغاء',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          // حذف الجولة (يحذف الكارت أيضا)
          await journeyAPI.deleteJourney(cardId);
          message.success('✅ تم حذف الكارت بنجاح');
          fetchTripCards();
        } catch (error) {
          message.error('❌ فشل في حذف الكارت');
        }
      },
    });
  };

  const handleDownloadCard = async (card, format) => {
    try {
      await downloadExport(
        `/journeys/${card.journey_id}/export-card/`,
        format,
        `كارت_جولة_${card.journey_number}`,
      );
      message.success(`تم تحميل الكارت بصيغة ${format.toUpperCase()}`);
    } catch (error) {
      message.error(error.response?.data?.detail || 'تعذر تصدير الكارت');
    }
  };

  const columns = [
    {
      title: 'رقم الجولة',
      dataIndex: 'journey_number',
      key: 'journey_number',
      render: (text) => <strong style={{ color: '#1890ff' }}>{text}</strong>,
      width: 100,
      sorter: (a, b) => a.journey_number - b.journey_number,
    },
    {
      title: 'السائق',
      dataIndex: 'driver_name',
      key: 'driver_name',
      width: 150,
    },
    {
      title: 'المركبة',
      dataIndex: 'vehicle_plate',
      key: 'vehicle_plate',
      render: (text, record) => (
        <span>
          {text} <br />
          <small style={{ color: '#999' }}>{record.vehicle_model}</small>
        </span>
      ),
      width: 130,
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      key: 'status',
      render: (status) => (
        <Tag color={status === 'completed' ? 'green' : 'blue'}>
          {status === 'completed' ? '✅ مكتمل' : '📝 قيد الملء'}
        </Tag>
      ),
      width: 110,
      filters: [
        { text: 'مكتمل', value: 'completed' },
        { text: 'قيد الملء', value: 'draft' },
      ],
      filterMultiple: false,
    },
    {
      title: 'عدد الرحلات',
      dataIndex: 'legs_count',
      key: 'legs_count',
      align: 'center',
      width: 90,
      render: (count) => (
        <Tag color="blue">{count}</Tag>
      ),
      sorter: (a, b) => a.legs_count - b.legs_count,
    },
    {
      title: 'التاريخ',
      dataIndex: 'start_date',
      key: 'start_date',
      render: (date) => dayjs(date).format('DD/MM/YYYY'),
      width: 110,
      sorter: (a, b) => dayjs(a.start_date).unix() - dayjs(b.start_date).unix(),
    },
    {
      title: 'إجمالي المسافة',
      dataIndex: 'total_distance',
      key: 'total_distance',
      render: (distance) => <span style={{ color: '#1890ff', fontWeight: 'bold' }}>{distance} كم</span>,
      width: 110,
      align: 'right',
      sorter: (a, b) => a.total_distance - b.total_distance,
    },
    {
      title: 'الراتب النهائي',
      dataIndex: 'calculated_final_salary',
      key: 'calculated_final_salary',
      render: (salary) => <span style={{ color: '#52c41a', fontWeight: 'bold' }}>{salary} ج.م</span>,
      width: 110,
      align: 'right',
      sorter: (a, b) => a.calculated_final_salary - b.calculated_final_salary,
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      render: (_, record) => (
        <Space>
          <Button
            type="primary"
            size="small"
            icon={<EyeOutlined />}
            onClick={() => handlePreview(record)}
          >
            معاينة
          </Button>
          <Button size="small" icon={<DownloadOutlined />} onClick={() => handleDownloadCard(record, 'pdf')}>PDF</Button>
          <Button size="small" icon={<DownloadOutlined />} onClick={() => handleDownloadCard(record, 'xlsx')}>Excel</Button>
          <Button size="small" icon={<DownloadOutlined />} onClick={() => handleDownloadCard(record, 'csv')}>CSV</Button>
          <Button
            danger
            size="small"
            icon={<DeleteOutlined />}
            onClick={() => handleDelete(record.journey_id)}
          >
            حذف
          </Button>
        </Space>
      ),
      width: 200,
      fixed: 'right',
    },
  ];

  return (
    <div style={{ padding: '24px' }}>
      <Card
        title="🗂️ أرشيف الكروت"
        extra={
          <Button
            icon={<ReloadOutlined />}
            onClick={fetchTripCards}
            loading={loading}
          >
            تحديث
          </Button>
        }
        style={{ marginBottom: 24 }}
      >
        <Row gutter={[16, 16]}>
          <Col span={6}>
            <div style={{ background: '#e6f7ff', padding: 16, borderRadius: 8 }}>
              <p style={{ margin: '0 0 8px 0', color: '#666', fontSize: 12 }}>
                📊 إجمالي الكروت
              </p>
              <p style={{ margin: 0, fontSize: 24, fontWeight: 'bold', color: '#1890ff' }}>
                {tripCards.length}
              </p>
            </div>
          </Col>
          <Col span={6}>
            <div style={{ background: '#f6ffed', padding: 16, borderRadius: 8 }}>
              <p style={{ margin: '0 0 8px 0', color: '#666', fontSize: 12 }}>
                ✅ مكتملة
              </p>
              <p style={{ margin: 0, fontSize: 24, fontWeight: 'bold', color: '#52c41a' }}>
                {tripCards.filter(c => c.status === 'completed').length}
              </p>
            </div>
          </Col>
          <Col span={6}>
            <div style={{ background: '#e6e6ff', padding: 16, borderRadius: 8 }}>
              <p style={{ margin: '0 0 8px 0', color: '#666', fontSize: 12 }}>
                📝 قيد الملء
              </p>
              <p style={{ margin: 0, fontSize: 24, fontWeight: 'bold', color: '#722ed1' }}>
                {tripCards.filter(c => c.status === 'draft').length}
              </p>
            </div>
          </Col>
          <Col span={6}>
            <div style={{ background: '#fff1f0', padding: 16, borderRadius: 8 }}>
              <p style={{ margin: '0 0 8px 0', color: '#666', fontSize: 12 }}>
                📍 إجمالي الرحلات
              </p>
              <p style={{ margin: 0, fontSize: 24, fontWeight: 'bold', color: '#ff4d4f' }}>
                {tripCards.reduce((sum, c) => sum + c.legs_count, 0)}
              </p>
            </div>
          </Col>
        </Row>
      </Card>

      {/* الفلاتر */}
      <Card style={{ marginBottom: 24 }}>
        <Row gutter={16}>
          <Col span={6}>
            <div>
              <label style={{ fontWeight: 'bold', display: 'block', marginBottom: 8 }}>
                🚗 السائق
              </label>
              <Select
                placeholder="جميع السائقين"
                allowClear
                value={filterDriver}
                onChange={setFilterDriver}
                style={{ width: '100%' }}
              >
                {drivers.map(driver => (
                  <Select.Option key={driver.id} value={driver.name}>
                    {driver.name}
                  </Select.Option>
                ))}
              </Select>
            </div>
          </Col>
          <Col span={6}>
            <div>
              <label style={{ fontWeight: 'bold', display: 'block', marginBottom: 8 }}>
                📋 الحالة
              </label>
              <Select
                placeholder="جميع الحالات"
                allowClear
                value={filterStatus}
                onChange={setFilterStatus}
                style={{ width: '100%' }}
              >
                <Select.Option value="completed">✅ مكتملة</Select.Option>
                <Select.Option value="draft">📝 قيد الملء</Select.Option>
              </Select>
            </div>
          </Col>
          <Col span={6}>
            <div>
              <label style={{ fontWeight: 'bold', display: 'block', marginBottom: 8 }}>
                📅 التاريخ
              </label>
              <DatePicker.RangePicker
                style={{ width: '100%' }}
                onChange={(dates) => setFilterDateRange(dates ? [dates[0], dates[1]] : null)}
                format="DD/MM/YYYY"
              />
            </div>
          </Col>
          <Col span={6} style={{ display: 'flex', alignItems: 'flex-end' }}>
            <Button
              danger
              onClick={() => {
                setFilterDriver(null);
                setFilterStatus(null);
                setFilterDateRange(null);
              }}
              style={{ width: '100%' }}
            >
              🔄 إعادة تعيين الفلاتر
            </Button>
          </Col>
        </Row>
      </Card>

      {/* الجدول */}
      <Card loading={loading}>
        <Spin spinning={loading}>
          <Table
            dataSource={filteredCards}
            columns={columns}
            rowKey="id"
            pagination={{
              pageSize: 10,
              showSizeChanger: true,
              showTotal: (total) => `إجمالي: ${total} كارت`,
              position: ['topRight', 'bottomRight'],
              locale: {
                items_per_page: '/ صفحة',
                jump_to: 'اذهب إلى',
                jump_to_confirm: 'تأكيد',
                page: '',
              },
            }}
            scroll={{ x: 1200 }}
            locale={{
              emptyText: '❌ لا توجد كروت',
            }}
          />
        </Spin>
      </Card>

      {/* معاينة الكارت */}
      {journeyData && (
        <TripCardPreview
          open={previewVisible}
          journey={journeyData}
          onCancel={() => setPreviewVisible(false)}
          onPrint={() => {
            window.print();
            setPreviewVisible(false);
          }}
          loading={false}
        />
      )}
    </div>
  );
};

export default TripCardArchive;
