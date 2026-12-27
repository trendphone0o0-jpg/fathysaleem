import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Avatar, Badge, Button, Dropdown, Empty, Spin, Table, Tag, Tooltip, message } from 'antd';
import {
  BellOutlined,
  CalendarOutlined,
  CarOutlined,
  InboxOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  PlusOutlined,
  ReloadOutlined,
  ShopOutlined,
  ToolOutlined,
  UserOutlined,
  WarningOutlined,
} from '@ant-design/icons';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useNavigate } from 'react-router-dom';
import {
  alertAPI,
  fetchAllPages,
  maintenanceAPI,
  reportAPI,
  sparePartsAPI,
  vehicleAPI,
} from '../services/api';
import './Dashboard.css';

const TRUCK_IMAGE = require('../styles/logo/dashboard-truck.png');
const COMPANY_LOGO = require('../styles/logo/logo.png');
const TECHNICIAN_IMAGE = require('../styles/logo/dashboard-mechanic.png');

const formatNumber = (value) => Number(value).toLocaleString('ar-EG');
const formatDate = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('ar-EG', { day: 'numeric', month: 'short' }).format(date);
};
const formatDateParam = (date) => (
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
);
const monthKey = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;

const maintenanceTypes = [
  { key: 'oil_change', label: 'تغيير زيت', color: '#155eab' },
  { key: 'repair', label: 'إصلاح', color: '#c91520' },
  { key: 'inspection', label: 'فحص', color: '#e5a331' },
  { key: 'electrical', label: 'كهرباء', color: '#4b9b79' },
  { key: 'engine', label: 'محرك', color: '#7856a6' },
  { key: 'brakes', label: 'فرامل', color: '#5e7187' },
  { key: 'painting', label: 'دهان', color: '#db7860' },
  { key: 'other', label: 'أخرى', color: '#8a9aab' },
];

const Dashboard = ({ user, onLogout, onToggleMenu, collapsed, isMobile }) => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [dashboardData, setDashboardData] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [loadError, setLoadError] = useState('');

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    const now = new Date();
    const startDate = formatDateParam(new Date(now.getFullYear(), now.getMonth() - 5, 1));
    const endDate = formatDateParam(now);

    const results = await Promise.allSettled([
      vehicleAPI.getVehicleLifecycleStats(),
      reportAPI.getDashboardStats(),
      sparePartsAPI.getLowStockItems({ page_size: 1 }),
      fetchAllPages((params) => sparePartsAPI.getStockMovements(params), {
        start_date: startDate,
        end_date: endDate,
        page_size: 100,
      }),
      fetchAllPages((params) => maintenanceAPI.getMaintenance(params), { page_size: 100 }),
      alertAPI.getDashboard(),
    ]);

    const labels = [
      'إحصائيات السيارات',
      'إحصائيات التشغيل',
      'الأصناف منخفضة المخزون',
      'حركة المخزون',
      'سجل الصيانة',
      'التنبيهات',
    ];
    const failures = results
      .map((result, index) => result.status === 'rejected' ? labels[index] : null)
      .filter(Boolean);

    const vehicleStats = results[0].status === 'fulfilled' ? results[0].value.data : null;
    const fleetStats = results[1].status === 'fulfilled' ? results[1].value.data : null;
    const lowStockResponse = results[2].status === 'fulfilled' ? results[2].value : null;
    const stockMovements = results[3].status === 'fulfilled' ? results[3].value : [];
    const maintenanceRecords = results[4].status === 'fulfilled' ? results[4].value : [];
    const alertResponse = results[5].status === 'fulfilled' ? results[5].value.data : null;

    let lowStockCount = null;
    if (lowStockResponse) {
      const payload = lowStockResponse.data;
      if (Number.isFinite(payload?.count)) lowStockCount = payload.count;
      else if (Array.isArray(payload)) lowStockCount = payload.length;
      else if (Array.isArray(payload?.results)) lowStockCount = payload.results.length;
      else failures.push('عدد الأصناف منخفضة المخزون');
    }
    if (lowStockCount === null && fleetStats) {
      const fleetLowStock = Number(fleetStats.low_stock_alerts ?? fleetStats.active_stock_alerts);
      if (Number.isFinite(fleetLowStock)) lowStockCount = fleetLowStock;
    }

    const months = Array.from({ length: 6 }, (_, index) => {
      const date = new Date(now.getFullYear(), now.getMonth() - 5 + index, 1);
      return {
        key: monthKey(date),
        month: new Intl.DateTimeFormat('ar-EG', { month: 'short' }).format(date),
        additions: 0,
        withdrawals: 0,
      };
    });
    const monthIndex = new Map(months.map((month, index) => [month.key, index]));
    stockMovements.forEach((movement) => {
      const date = new Date(movement.created_at);
      const index = monthIndex.get(monthKey(date));
      if (index === undefined) return;
      const quantity = Number(movement.quantity_delta || 0);
      if (quantity > 0) months[index].additions += quantity;
      if (quantity < 0) months[index].withdrawals += Math.abs(quantity);
    });

    const maintenanceCounts = maintenanceTypes
      .map((type) => ({
        ...type,
        value: maintenanceRecords.filter((record) => record.type === type.key).length,
      }))
      .filter((type) => type.value > 0);

    const operations = [
      ...stockMovements.map((movement) => ({
        key: `stock-${movement.id}`,
        kind: 'stock',
        title: movement.spare_part_name || 'قطعة غيار',
        reference: movement.spare_part_code || movement.warehouse_name || '—',
        date: movement.created_at,
        quantity: Number(movement.quantity_delta || 0),
        status: 'مسجلة',
      })),
      ...maintenanceRecords.map((record) => ({
        key: `maintenance-${record.id}`,
        kind: 'maintenance',
        title: record.type_display || record.description || 'أمر صيانة',
        reference: record.vehicle_plate || '—',
        date: record.created_at || record.start_date,
        quantity: null,
        status: record.status_display || '—',
      })),
    ]
      .sort((left, right) => new Date(right.date || 0) - new Date(left.date || 0))
      .slice(0, 6);

    setDashboardData({
      vehicleStats,
      fleetStats,
      lowStockCount,
      months,
      maintenanceCounts,
      operations,
      alerts: [...(alertResponse?.recent_alerts || [])].sort((left, right) => {
        const priorityRank = { urgent: 4, high: 3, medium: 2, low: 1, normal: 0 };
        return (priorityRank[right.priority] || 0) - (priorityRank[left.priority] || 0);
      }),
      activeAlertCount: Number(alertResponse?.total_active || 0),
    });
    setLastUpdated(new Date());
    setLoadError(failures.length ? `تعذر تحميل: ${[...new Set(failures)].join('، ')}` : '');
    setLoading(false);

    if (failures.length) {
      message.warning(`تعذر تحميل بعض بيانات لوحة التحكم: ${[...new Set(failures)].join('، ')}`);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const metrics = useMemo(() => {
    if (!dashboardData) return [];
    const { vehicleStats, fleetStats, lowStockCount } = dashboardData;
    const total = vehicleStats ? Number(vehicleStats.total) : null;
    const working = fleetStats
      ? Number(fleetStats.available_vehicles || 0)
      : vehicleStats && total !== null
        ? Math.max(
          total
          - Number(vehicleStats.maintenance || 0)
          - Number(vehicleStats.pending_license || 0)
          - Number(vehicleStats.retired || 0),
          0,
        )
        : null;
    const maintenance = fleetStats
      ? Number(fleetStats.in_maintenance_vehicles || 0) + Number(fleetStats.broken_vehicles || 0)
      : vehicleStats
        ? Number(vehicleStats.maintenance || 0)
        : null;
    const resolvedLowStock = lowStockCount !== null
      ? lowStockCount
      : fleetStats
        ? Number(fleetStats.low_stock_alerts || fleetStats.active_stock_alerts || 0)
        : null;
    return [
      { label: 'إجمالي السيارات', value: total, icon: <CarOutlined />, tone: 'navy' },
      { label: 'السيارات العاملة', value: working, icon: <CarOutlined />, tone: 'blue' },
      { label: 'السيارات الموجودة في الصيانة', value: maintenance, icon: <ToolOutlined />, tone: 'red' },
      { label: 'أصناف المخزون المنخفضة', value: resolvedLowStock, icon: <WarningOutlined />, tone: 'gold' },
    ];
  }, [dashboardData]);

  const tableColumns = [
    {
      title: 'نوع العملية',
      dataIndex: 'kind',
      width: 110,
      render: (kind) => (
        <Tag className={`dashboard-operation-tag dashboard-operation-tag--${kind}`}>
          {kind === 'stock' ? 'مخزون' : 'صيانة'}
        </Tag>
      ),
    },
    {
      title: 'التفاصيل',
      dataIndex: 'title',
      render: (title, record) => (
        <div className="dashboard-operation-details">
          <strong>{title}</strong>
          <span>{record.reference}</span>
        </div>
      ),
    },
    {
      title: 'التاريخ',
      dataIndex: 'date',
      width: 92,
      render: formatDate,
    },
    {
      title: 'الحالة',
      dataIndex: 'status',
      width: 100,
      render: (status, record) => (
        <span className="dashboard-operation-status">
          {record.kind === 'stock' && record.quantity !== null
            ? `${record.quantity > 0 ? '+' : ''}${formatNumber(record.quantity)}`
            : status}
        </span>
      ),
    },
  ];

  const todayLabel = new Intl.DateTimeFormat('ar-EG', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(new Date());
  const displayName = user?.first_name || user?.username || 'المستخدم';
  const roleLabel = user?.role === 'manager' ? 'مدير النظام' : user?.role === 'staff' ? 'موظف' : 'مستخدم';

  if (loading && !dashboardData) {
    return (
      <div className="dashboard-loading" dir="rtl">
        <Spin size="large" />
        <span>جارٍ تحميل بيانات لوحة التحكم...</span>
      </div>
    );
  }

  return (
    <main className="reference-dashboard" dir="rtl">
      <header className="dashboard-topbar no-print">
        <div className="dashboard-topbar__brand">
          <img src={COMPANY_LOGO} alt="شعار فتحي سليم للنقل والتجارة" />
          <div>
            <strong>فتحي سليم</strong>
            <span>للنقل والتجارة</span>
          </div>
        </div>
        <div className="dashboard-topbar__title">
          <h1>لوحة التحكم</h1>
          <span>نظرة عامة على الأسطول والمخازن والصيانة</span>
        </div>
        <div className="dashboard-topbar__tools">
          <Tooltip title={todayLabel}>
            <span className="dashboard-date">
              <CalendarOutlined />
              <span>{todayLabel}</span>
            </span>
          </Tooltip>
          <Button
            className="dashboard-icon-button"
            type="text"
            aria-label="فتح التنبيهات"
            onClick={() => navigate('/alerts')}
            icon={<Badge count={dashboardData?.activeAlertCount || 0} size="small"><BellOutlined /></Badge>}
          />
          <Dropdown
            placement="bottomLeft"
            menu={{
              items: [
                { key: 'profile', label: displayName, icon: <UserOutlined />, disabled: true },
                { type: 'divider' },
                { key: 'logout', label: 'تسجيل الخروج', icon: <LogoutOutlined /> },
              ],
              onClick: ({ key }) => {
                if (key === 'logout') onLogout();
              },
            }}
          >
            <button type="button" className="dashboard-user">
              <Avatar icon={<UserOutlined />} />
              <span><strong>{displayName}</strong><small>{roleLabel}</small></span>
            </button>
          </Dropdown>
          {isMobile && (
            <Button
              className="dashboard-icon-button dashboard-menu-toggle"
              type="text"
              aria-label={collapsed ? 'فتح القائمة' : 'إغلاق القائمة'}
              onClick={onToggleMenu}
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            />
          )}
        </div>
      </header>

      <section className="dashboard-hero" style={{ '--dashboard-truck-image': `url("${TRUCK_IMAGE}")` }}>
        <div className="dashboard-hero__copy">
          <span className="dashboard-hero__eyebrow">نقل موثوق.. وخدمة متكاملة</span>
          <h2>فتحي سليم للنقل والتجارة</h2>
          <p>إدارة أسطولك ومخازنك وصيانتك في مكان واحد</p>
        </div>
        <div className="dashboard-hero__mark">
          <img src={COMPANY_LOGO} alt="" />
          <span>منذ ١٩٨٧</span>
        </div>
      </section>

      <div className="dashboard-content">
        {loadError && (
          <div className="dashboard-data-warning" role="status">
            <WarningOutlined />
            <span>{loadError}</span>
            <Button type="link" onClick={loadDashboard} disabled={loading}>إعادة المحاولة</Button>
          </div>
        )}
        <section className="dashboard-metrics" aria-label="إحصائيات الأسطول والمخزون">
          {metrics.map((metric) => (
            <article className={`dashboard-metric dashboard-metric--${metric.tone}`} key={metric.label}>
              <span className="dashboard-metric__icon">{metric.icon}</span>
              <div className="dashboard-metric__text">
                <span>{metric.label}</span>
                <strong>{metric.value === null ? '—' : formatNumber(metric.value)}</strong>
              </div>
            </article>
          ))}
        </section>

        <section className="dashboard-middle-grid">
          <article className="dashboard-panel dashboard-stock-panel">
            <div className="dashboard-panel__heading">
              <div><h2>حركة المخزون</h2><p>الوارد والمنصرف خلال آخر ٦ أشهر</p></div>
            </div>
            {dashboardData?.months?.some((month) => month.additions || month.withdrawals) ? (
              <div className="dashboard-stock-chart" dir="ltr">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboardData.months} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="#e9eef4" strokeDasharray="3 3" />
                    <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#7c8795', fontSize: 11 }} />
                    <YAxis axisLine={false} tickLine={false} tick={{ fill: '#7c8795', fontSize: 10 }} />
                    <ChartTooltip
                      formatter={(value, name) => [formatNumber(value), name === 'additions' ? 'الوارد' : 'المنصرف']}
                      labelStyle={{ direction: 'rtl', textAlign: 'right' }}
                    />
                    <Bar dataKey="additions" name="الوارد" fill="#155eab" radius={[4, 4, 0, 0]} maxBarSize={24} />
                    <Bar dataKey="withdrawals" name="المنصرف" fill="#c91520" radius={[4, 4, 0, 0]} maxBarSize={24} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="لا توجد حركات مخزون في الفترة المحددة" />
            )}
            <div className="dashboard-chart-legend">
              <span><i className="dashboard-legend-dot dashboard-legend-dot--in" />الوارد</span>
              <span><i className="dashboard-legend-dot dashboard-legend-dot--out" />المنصرف</span>
            </div>
          </article>

          <article className="dashboard-panel dashboard-alert-panel">
            <div className="dashboard-panel__heading">
              <div><h2>التنبيهات المهمة</h2><p>تنبيهات النظام النشطة</p></div>
              <Badge count={dashboardData?.activeAlertCount || 0} showZero />
            </div>
            {dashboardData?.alerts?.length ? (
              <ul className="dashboard-alert-list">
                {dashboardData.alerts.slice(0, 4).map((alert) => (
                  <li key={alert.id}>
                    <span className={`dashboard-alert-icon dashboard-alert-icon--${alert.priority || 'normal'}`}>
                      <WarningOutlined />
                    </span>
                    <button type="button" onClick={() => navigate('/alerts')}>
                      <strong>{alert.title || 'تنبيه'}</strong>
                      <small>{alert.description || alert.vehicle_plate || 'تفاصيل التنبيه'}</small>
                    </button>
                    <span className="dashboard-alert-date">{formatDate(alert.created_at)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="لا توجد تنبيهات نشطة" />
            )}
            <Button className="dashboard-panel__footer-link" type="link" onClick={() => navigate('/alerts')}>
              جميع التنبيهات
            </Button>
          </article>

          <article className="dashboard-panel dashboard-shortcuts-panel">
            <div className="dashboard-panel__heading">
              <div><h2>اختصارات سريعة</h2><p>الوصول إلى المهام اليومية</p></div>
            </div>
            <div className="dashboard-shortcuts">
              <button type="button" onClick={() => navigate('/maintenance')}>
                <span className="dashboard-shortcut-icon dashboard-shortcut-icon--red"><ToolOutlined /></span>
                <span>أمر صيانة</span><PlusOutlined />
              </button>
              <button type="button" onClick={() => navigate('/spare-parts')}>
                <span className="dashboard-shortcut-icon dashboard-shortcut-icon--blue"><InboxOutlined /></span>
                <span>قطع الغيار</span><PlusOutlined />
              </button>
              <button type="button" onClick={() => navigate('/warehouses')}>
                <span className="dashboard-shortcut-icon dashboard-shortcut-icon--gold"><ShopOutlined /></span>
                <span>المخازن</span><PlusOutlined />
              </button>
              <button type="button" onClick={() => navigate('/vehicles')}>
                <span className="dashboard-shortcut-icon dashboard-shortcut-icon--navy"><CarOutlined /></span>
                <span>السيارات</span><PlusOutlined />
              </button>
            </div>
          </article>
        </section>

        <section className="dashboard-lower-grid">
          <article className="dashboard-panel dashboard-operations-panel">
            <div className="dashboard-panel__heading">
              <div><h2>آخر العمليات</h2><p>أحدث حركات المخزون وأوامر الصيانة المسجلة</p></div>
            </div>
            <Table
              className="dashboard-operations-table"
              columns={tableColumns}
              dataSource={dashboardData?.operations || []}
              pagination={false}
              size="small"
              locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="لا توجد عمليات مسجلة" /> }}
              scroll={{ x: 550 }}
            />
          </article>

          <article className="dashboard-panel dashboard-maintenance-panel">
            <div className="dashboard-panel__heading">
              <div><h2>توزيع الصيانة حسب النوع</h2><p>من سجلات الصيانة المسجلة</p></div>
            </div>
            {dashboardData?.maintenanceCounts?.length ? (
              <>
                <div className="dashboard-maintenance-chart" dir="ltr">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={dashboardData.maintenanceCounts}
                        dataKey="value"
                        nameKey="label"
                        innerRadius="57%"
                        outerRadius="82%"
                        paddingAngle={2}
                        stroke="#fff"
                        strokeWidth={2}
                      >
                        {dashboardData.maintenanceCounts.map((entry) => (
                          <Cell key={entry.key} fill={entry.color} />
                        ))}
                      </Pie>
                      <ChartTooltip formatter={(value, name) => [formatNumber(value), name]} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="dashboard-maintenance-legend">
                  {dashboardData.maintenanceCounts.map((entry) => (
                    <span key={entry.key}><i style={{ backgroundColor: entry.color }} />{entry.label} ({formatNumber(entry.value)})</span>
                  ))}
                </div>
              </>
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="لا توجد سجلات صيانة" />
            )}
          </article>

          <figure className="dashboard-technician">
            <img src={TECHNICIAN_IMAGE} alt="فني يقوم بصيانة شاحنة" />
            <figcaption><ToolOutlined /> صيانة موثوقة لأسطولك</figcaption>
          </figure>
        </section>

        <div className="dashboard-refresh-row">
          <span>
            {lastUpdated ? `آخر تحديث ${new Intl.DateTimeFormat('ar-EG', { hour: 'numeric', minute: '2-digit' }).format(lastUpdated)}` : todayLabel}
          </span>
          <Button icon={<ReloadOutlined spin={loading} />} onClick={loadDashboard} disabled={loading}>
            تحديث البيانات
          </Button>
        </div>
      </div>
    </main>
  );
};

export default Dashboard;
