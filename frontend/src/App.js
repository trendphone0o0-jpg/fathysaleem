import React, { useState, useEffect, useRef } from 'react';
import { Routes, Route, Navigate, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu, Button, Avatar, Dropdown, Space, message, Input } from 'antd';
import {
  DashboardOutlined,
  CarOutlined,
  UserOutlined,
  TeamOutlined,
  FileTextOutlined,
  SettingOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  ShoppingOutlined,
  WarningOutlined,
  ShopOutlined,
  InboxOutlined,
  FileAddOutlined,
  BarChartOutlined,
  DollarOutlined,
  ToolOutlined,
  AlertOutlined,
  BellOutlined,
  FolderOutlined,
  RetweetOutlined,
  SearchOutlined,
  PlusOutlined,
  PrinterOutlined,
  SafetyOutlined,
} from '@ant-design/icons';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Journeys from './pages/Journeys';
import Drivers from './pages/Drivers';
import Vehicles from './pages/Vehicles';
import Trailers from './pages/Trailers';
import Branches from './pages/Branches';
import CustodyReports from './pages/CustodyReports';
import FuelAccounting from './pages/FuelAccounting';
import Companies from './pages/Companies';
import Reports from './pages/Reports';
import ReportSelector from './pages/ReportSelector';
import DriverAccounting from './pages/DriverAccounting';
import DriverAdvances from './pages/DriverAdvances';
import SpareParts from './pages/SpareParts';
import StockAlerts from './pages/StockAlerts';
import WarehouseManagement from './pages/WarehouseManagement';
import Warehouses from './pages/Warehouses';
import CreatePurchaseInvoice from './pages/CreatePurchaseInvoice';
import InventoryDashboard from './pages/InventoryDashboard';
import SparePartsReports from './pages/SparePartsReports';
import MaintenanceDashboard from './pages/MaintenanceDashboard';
import GarageExpenses from './pages/GarageExpenses';
import TrafficViolations from './pages/TrafficViolations';
import Licenses from './pages/Licenses';
import Documents from './pages/Documents';
import StockMovements from './pages/StockMovements';
import Employees from './pages/Employees';
import AnnualInspections from './pages/AnnualInspections';
import RentalShops from './pages/RentalShops';
import ControlCenter from './pages/ControlCenter';
import TripCardArchive from './pages/TripCardArchive';
import VehicleLifecycle from './pages/VehicleLifecycle';
import AlertCenter from './pages/AlertCenter';
import ComingSoonPage from './pages/ComingSoonPage';
import { authAPI, settingsAPI } from './services/api';
import './App.css';
import './styles/professional.css';
import './styles/app-theme.css';
import './styles/design-system.css';
import './styles/ui-refresh.css';

const { Header, Sider, Content } = Layout;

function AppContent() {
  const navigate = useNavigate();
  const location = useLocation();
  const isDashboard = location.pathname === '/';
  const [isMobile, setIsMobile] = useState(() => window.innerWidth <= 768);
  const [collapsed, setCollapsed] = useState(() => window.innerWidth <= 768);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [globalSearch, setGlobalSearch] = useState('');
  const [themeMode, setThemeMode] = useState(() => localStorage.getItem('garage-theme') || 'auto');
  const [companyFooter, setCompanyFooter] = useState({
    company_name: 'فتحي سليم للنقل والتجارة',
    company_address: '',
    company_phone: '',
  });
  const globalSearchRef = useRef(null);
  const previousMobileState = useRef(isMobile);

  useEffect(() => {
    const handleResize = () => {
      const mobile = window.innerWidth <= 768;
      if (mobile !== previousMobileState.current) {
        setCollapsed(mobile);
        previousMobileState.current = mobile;
      }
      setIsMobile(mobile);
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  useEffect(() => {
    localStorage.setItem('garage-theme', themeMode);
    document.documentElement.dataset.theme = themeMode;
  }, [themeMode]);

  useEffect(() => {
    const handleShortcut = (event) => {
      const target = event.target;
      const isTyping = target instanceof HTMLElement && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName);
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        globalSearchRef.current?.focus();
        return;
      }
      if (isTyping || event.ctrlKey || event.metaKey || event.altKey) return;
      const shortcuts = {
        n: '/journeys?action=start',
        p: '/trip-card-archive',
        j: '/journeys',
        d: '/drivers',
        v: '/vehicles',
      };
      if (shortcuts[event.key.toLowerCase()]) {
        event.preventDefault();
        navigate(shortcuts[event.key.toLowerCase()]);
      }
    };
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, [navigate]);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      authAPI.getProfile()
        .then(response => {
          setUser(response.data);
        })
        .catch(() => {
          localStorage.removeItem('token');
        })
        .finally(() => {
          setLoading(false);
        });
    } else {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!localStorage.getItem('token')) return;
    settingsAPI.getSystemSettings()
      .then((response) => {
        setCompanyFooter({
          company_name: response.data?.company_name || 'فتحي سليم للنقل والتجارة',
          company_address: response.data?.company_address || '',
          company_phone: response.data?.company_phone || '',
        });
      })
      .catch(() => {});
  }, []);

  const handleLogout = () => {
    authAPI.logout()
      .then(() => {
        localStorage.removeItem('token');
        setUser(null);
        message.success('تم تسجيل الخروج بنجاح');
      })
      .catch(() => {
        localStorage.removeItem('token');
        setUser(null);
      });
  };

  const handleGlobalSearch = (value) => {
    const query = value.trim().toLowerCase();
    if (!query) return;
    if (query.includes('سائق') || query.includes('driver')) navigate('/drivers');
    else if (query.includes('موظف') || query.includes('employee') || query.includes('staff')) navigate('/employees');
    else if (query.includes('سيار') || query.includes('vehicle')) navigate('/vehicles');
    else if (query.includes('ترخيص') || query.includes('رخص') || query.includes('license')) navigate('/vehicle-licenses');
    else if (query.includes('فحص') || query.includes('inspection')) navigate('/annual-inspection');
    else if (query.includes('مستند') || query.includes('وثيق') || query.includes('document')) navigate('/documents');
    else if (query.includes('مخزون') || query.includes('حركة') || query.includes('stock')) navigate('/stock-movements');
    else if (query.includes('جول') || query.includes('journey')) navigate('/journeys');
    else if (query.includes('صيان') || query.includes('maintenance')) navigate('/maintenance');
    else if (query.includes('تقرير') || query.includes('report')) navigate('/reports/select');
    else message.info('ابحث عن سائق أو سيارة أو جولة أو صيانة');
  };

  const userMenu = (
    <Menu>
      <Menu.Item key="profile" icon={<UserOutlined />}>
        {user?.username}
      </Menu.Item>
      <Menu.Divider />
      <Menu.Item key="logout" icon={<LogoutOutlined />} onClick={handleLogout}>
        تسجيل الخروج
      </Menu.Item>
    </Menu>
  );

  const menuItems = [
    {
      key: 'main-home',
      label: '🏠 الرئيسية',
      icon: <DashboardOutlined />,
      children: [
        { key: '/', icon: <DashboardOutlined />, label: 'لوحة التحكم' },
        { key: '/control-center', icon: <BarChartOutlined />, label: 'مركز التشغيل' },
        { key: '/alerts', icon: <BellOutlined />, label: 'الإشعارات' },
        { key: '/reports/select', icon: <SearchOutlined />, label: 'البحث العام' },
      ],
    },
    {
      key: 'main-people',
      label: '👥 الأشخاص',
      icon: <TeamOutlined />,
      children: [
        { key: '/drivers', icon: <UserOutlined />, label: 'السائقون' },
        { key: '/employees', icon: <TeamOutlined />, label: 'الموظفون' },
      ],
    },
    {
      key: 'main-fleet',
      label: '🚛 الأسطول',
      icon: <CarOutlined />,
      children: [
        { key: '/vehicles', icon: <CarOutlined />, label: 'السيارات' },
        { key: '/trailers', icon: <CarOutlined />, label: 'المقطورات' },
        { key: '/vehicle-lifecycle', icon: <RetweetOutlined />, label: 'ربط سيارة ↔ مقطورة' },
      ],
    },
    {
      key: 'main-operations',
      label: '🛣️ التشغيل',
      icon: <FileTextOutlined />,
      children: [
        { key: '/journeys', icon: <FileTextOutlined />, label: 'الرحلات والجولات' },
        { key: '/journeys?action=start', icon: <PlusOutlined />, label: 'بدء رحلة' },
        { key: '/journeys?action=start&trip_type=private', icon: <PlusOutlined />, label: 'الرحلات الخاصة' },
        { key: '/companies?tab=companies', icon: <ShopOutlined />, label: 'الشركات' },
        { key: '/companies?tab=routes', icon: <FileTextOutlined />, label: 'الخطوط الثابتة' },
        { key: '/trip-card-archive', icon: <PrinterOutlined />, label: 'بطاقات الرحلات' },
      ],
    },
    {
      key: 'main-maintenance',
      label: '🔧 الصيانة',
      icon: <ToolOutlined />,
      children: [
        { key: '/maintenance', icon: <ToolOutlined />, label: 'طلبات وأوامر الصيانة' },
        { key: '/maintenance?tab=external', icon: <ToolOutlined />, label: 'الورش الخارجية' },
        { key: '/maintenance?tab=removed', icon: <RetweetOutlined />, label: 'القطع المستبدلة' },
        { key: '/spare-parts', icon: <ShoppingOutlined />, label: 'قطع الغيار والوحدات' },
        { key: '/stock-alerts', icon: <WarningOutlined />, label: 'تنبيهات المخزون' },
      ],
    },
    {
      key: 'main-stores',
      label: '📦 المخازن والمشتريات',
      icon: <InboxOutlined />,
      children: [
        { key: '/warehouses', icon: <InboxOutlined />, label: 'المخازن والفروع' },
        { key: '/inventory-dashboard', icon: <BarChartOutlined />, label: 'لوحة جرد المخازن' },
        { key: '/spare-parts', icon: <ShoppingOutlined />, label: 'دليل قطع الغيار' },
        { key: '/warehouse-management?tab=suppliers', icon: <TeamOutlined />, label: 'الموردون' },
        { key: '/warehouse-management?tab=purchaseOrders', icon: <FileTextOutlined />, label: 'أوامر الشراء' },
        { key: '/create-purchase-invoice', icon: <FileAddOutlined />, label: 'فاتورة توريد' },
        { key: '/warehouse-management?tab=receipts', icon: <InboxOutlined />, label: 'الاستلام والتحويلات' },
        { key: '/stock-movements', icon: <RetweetOutlined />, label: 'حركة المخزون' },
      ],
    },
    {
      key: 'main-finance',
      label: '💰 المالية',
      icon: <DollarOutlined />,
      children: [
        { key: '/custody-reports', icon: <DollarOutlined />, label: 'خزينة الجراج' },
        { key: '/fuel-accounting', icon: <DollarOutlined />, label: 'محاسبة محطات الوقود' },
        { key: '/driver-advances', icon: <FileAddOutlined />, label: 'عهد السائقين' },
        { key: '/accounting', icon: <UserOutlined />, label: 'حسابات السائقين' },
        { key: '/driver-advances', icon: <DollarOutlined />, label: 'السلف' },
        { key: '/garage-expenses', icon: <DollarOutlined />, label: 'المصروفات' },
        { key: '/journeys', icon: <FileTextOutlined />, label: 'التسويات' },
        { key: '/accounting', icon: <ShopOutlined />, label: 'حسابات الموردين', disabled: true },
        { key: '/reports?type=financial', icon: <BarChartOutlined />, label: 'الإيرادات' },
        { key: '/reports?type=financial', icon: <BarChartOutlined />, label: 'الأرباح' },
      ],
    },
    {
      key: 'main-real-estate',
      label: '🏪 العقارات والمحلات',
      icon: <ShopOutlined />,
      children: [
        { key: '/rental', icon: <ShopOutlined />, label: 'المحلات' },
        { key: '/rental?tab=contracts', icon: <TeamOutlined />, label: 'المستأجرون' },
        { key: '/rental?tab=contracts', icon: <FileTextOutlined />, label: 'عقود الإيجار' },
        { key: '/rental?tab=payments', icon: <FileAddOutlined />, label: 'التحصيلات' },
      ],
    },
    {
      key: 'main-licenses',
      label: '⚖️ التراخيص والمخالفات',
      icon: <WarningOutlined />,
      children: [
        { key: '/vehicle-licenses', icon: <WarningOutlined />, label: 'التراخيص والوثائق' },
        { key: '/vehicle-licenses', icon: <WarningOutlined />, label: 'رخص المقطورات' },
        { key: '/annual-inspection', icon: <FileTextOutlined />, label: 'الفحص الشهري والسنوي' },
        { key: '/traffic', icon: <AlertOutlined />, label: 'المخالفات' },
        { key: '/vehicle-licenses', icon: <SafetyOutlined />, label: 'التأمين' },
        { key: '/traffic', icon: <FileTextOutlined />, label: 'المطالبات التأمينية', disabled: true },
      ],
    },
    {
      key: 'main-reports',
      label: '📊 التقارير',
      icon: <BarChartOutlined />,
      children: [
        { key: '/reports/select', icon: <BarChartOutlined />, label: 'تقارير الأسطول' },
        { key: '/reports?type=drivers', icon: <UserOutlined />, label: 'السائقين' },
        { key: '/reports?type=summary', icon: <FileTextOutlined />, label: 'الرحلات' },
        { key: '/reports?type=summary', icon: <ShopOutlined />, label: 'الشركات' },
        { key: '/reports?type=vehicle_cost', icon: <CarOutlined />, label: 'تكلفة صيانة المركبات' },
        { key: '/maintenance', icon: <ToolOutlined />, label: 'الصيانة والقطع المستبدلة' },
        { key: '/spare-parts-reports', icon: <InboxOutlined />, label: 'المخازن وقطع الغيار' },
        { key: '/reports?type=financial', icon: <DollarOutlined />, label: 'المالية' },
        { key: '/reports/select', icon: <WarningOutlined />, label: 'المخالفات', disabled: true },
        { key: '/reports/select', icon: <ShopOutlined />, label: 'المحلات', disabled: true },
        { key: '/reports/select', icon: <FileTextOutlined />, label: 'تقارير مخصصة', disabled: true },
      ],
    },
    {
      key: 'main-admin',
      label: '⚙️ الإدارة',
      icon: <SettingOutlined />,
      children: [
        { key: '/users', icon: <TeamOutlined />, label: 'المستخدمون', disabled: true },
        { key: '/control-center', icon: <SettingOutlined />, label: 'الصلاحيات' },
        { key: '/branches', icon: <ShopOutlined />, label: 'الفروع' },
        { key: '/system-settings', icon: <SettingOutlined />, label: 'إعدادات النظام', disabled: true },
        { key: '/control-center', icon: <FileTextOutlined />, label: 'قوالب المستندات', disabled: true },
        { key: '/documents', icon: <FolderOutlined />, label: 'مركز المستندات' },
        { key: '/control-center', icon: <PrinterOutlined />, label: 'ترقيم المستندات', disabled: true },
        { key: '/audit-log', icon: <AlertOutlined />, label: 'سجل العمليات Audit Log', disabled: true },
      ],
    },
  ];
  const childrenFor = (key) => menuItems.find((item) => item.key === key)?.children || [];
  const dashboardMenuKeys = new Set();
  const makeDashboardGroup = (key, label, icon, children) => ({
    key,
    label,
    icon,
    children: children.filter((child) => {
      if (dashboardMenuKeys.has(child.key)) return false;
      dashboardMenuKeys.add(child.key);
      return true;
    }),
  });
  const adminChildren = childrenFor('main-admin');
  const dashboardMenuItems = [
    makeDashboardGroup('dashboard-home', 'الرئيسية', <DashboardOutlined />, childrenFor('main-home')),
    makeDashboardGroup('dashboard-operations', 'التشغيل والرحلات', <FileTextOutlined />, [
      ...childrenFor('main-operations'),
    ]),
    makeDashboardGroup('dashboard-maintenance', 'الصيانة وقطع الغيار', <ToolOutlined />, [
      ...childrenFor('main-maintenance'),
    ]),
    makeDashboardGroup('dashboard-stores', 'المخازن والمشتريات', <InboxOutlined />, [
      ...childrenFor('main-stores'),
    ]),
    makeDashboardGroup('dashboard-vehicles', 'السيارات والتراخيص', <CarOutlined />, [
      ...childrenFor('main-fleet'),
      ...childrenFor('main-licenses'),
    ]),
    makeDashboardGroup('dashboard-purchases', 'المالية', <ShoppingOutlined />, childrenFor('main-finance')),
    makeDashboardGroup('dashboard-reports', 'التقارير', <BarChartOutlined />, childrenFor('main-reports')),
    makeDashboardGroup('dashboard-users', 'المستخدمون والفروع', <TeamOutlined />, [
      ...childrenFor('main-people').filter((child) => child.key !== '/branches'),
      ...adminChildren.filter((child) => child.key === '/users' || child.key === '/branches'),
    ]),
    makeDashboardGroup('dashboard-settings', 'الإعدادات', <SettingOutlined />, [
      ...adminChildren.filter((child) => child.key !== '/users' && child.key !== '/branches'),
      ...childrenFor('main-real-estate'),
    ]),
  ];
  const currentLocation = `${location.pathname}${location.search}`;
  const hasExactMenuKey = menuItems.some((item) =>
    item.children?.some((child) => child.key === currentLocation),
  );
  const selectedMenuKey = hasExactMenuKey ? currentLocation : location.pathname;
  const menuEntries = menuItems.flatMap((item) => item.children || []);
  const currentMenuItem = menuEntries.find((item) => item.key === currentLocation)
    || menuEntries.find((item) => item.key.split('?')[0] === location.pathname);
  const pageTitle = currentMenuItem?.label || 'لوحة التحكم';

  if (loading) {
    return <div>جاري التحميل...</div>;
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login onLogin={setUser} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <Layout className={`app-shell${isDashboard ? ' app-shell--dashboard' : ''}`} dir="rtl">
      {isMobile && !collapsed && (
        <button
          type="button"
          className="app-sidebar-overlay no-print"
          aria-label="إغلاق القائمة"
          onClick={() => setCollapsed(true)}
        />
      )}
      <Sider
        className="app-sidebar"
        trigger={null}
        collapsible
        collapsed={collapsed}
        width={252}
        collapsedWidth={76}
      >
        <div className={`app-brand${collapsed ? ' app-brand--collapsed' : ''}`}>
          {!collapsed && (
            <>
              <img className="app-brand__logo" src={require('./styles/logo/logo.png')} alt="فتحي سليم للنقل والتجارة" />
              <span className="app-brand__name">فتحي سليم</span>
              <span className="app-brand__caption">للنقل والتجارة</span>
            </>
          )}
          {collapsed && (
            <img className="app-brand__logo app-brand__logo--collapsed" src={require('./styles/logo/logo.png')} alt="فتحي سليم" />
          )}
        </div>
        <Menu
          className="app-menu"
          theme="dark"
          mode="inline"
          selectedKeys={[selectedMenuKey]}
          items={dashboardMenuItems}
          onClick={({ key }) => {
            navigate(key);
            if (isMobile) setCollapsed(true);
          }}
        />
      </Sider>
      <Layout className={isDashboard ? 'app-dashboard-workspace' : undefined} dir="rtl">
        {!isDashboard && (
        <Header className="app-topbar no-print">
          <div className="app-topbar__leading">
            <Button
              className="app-sidebar-toggle"
              type="text"
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed(!collapsed)}
            />
            <div className="app-topbar__context">
              <span>إدارة الأسطول والمخازن</span>
              <strong>{pageTitle}</strong>
            </div>
          </div>
          <Space className="app-topbar__actions" size="middle">
            <div className="theme-switcher" role="group" aria-label="نمط العرض">
              {[
                ['light', '☀ فاتح'],
                ['auto', '◐ تلقائي'],
                ['dark', '● داكن'],
              ].map(([mode, label]) => (
                <button
                  type="button"
                  key={mode}
                  className={themeMode === mode ? 'theme-option active' : 'theme-option'}
                  onClick={() => setThemeMode(mode)}
                  aria-pressed={themeMode === mode}
                >
                  {label}
                </button>
              ))}
            </div>
            <Dropdown overlay={userMenu} placement="bottomRight">
              <Space className="app-user-menu">
                <Avatar icon={<UserOutlined />} />
                <span className="app-user-menu__name">{user.username}</span>
                <span className="app-user-menu__role">{user.role === 'manager' ? 'مدير' : user.role === 'staff' ? 'موظف' : 'سائق'}</span>
              </Space>
            </Dropdown>
          </Space>
        </Header>
        )}
        <Content className="app-main-content">
          {!isDashboard && <div className="app-quick-actions no-print">
            <Input.Search
              ref={globalSearchRef}
              allowClear
              enterButton={<SearchOutlined />}
              placeholder="ابحث عن سائق، سيارة، جولة..."
              onSearch={handleGlobalSearch}
              style={{ maxWidth: 360, flex: '1 1 260px' }}
            />
            <Space wrap>
              <Button type="primary" icon={<PlusOutlined />} onClick={() => navigate('/journeys?action=start')}>
                بدء جولة
              </Button>
              <Button icon={<PlusOutlined />} onClick={() => navigate('/journeys?action=start&trip_type=private')}>
                رحلة خاصة
              </Button>
              <Button icon={<PrinterOutlined />} onClick={() => navigate('/trip-card-archive')}>
                طباعة كارت
              </Button>
            </Space>
          </div>}
          <div className="app-page-container">
            <Routes>
            <Route path="/" element={
              <Dashboard
                user={user}
                onLogout={handleLogout}
                onToggleMenu={() => setCollapsed(!collapsed)}
                collapsed={collapsed}
                isMobile={isMobile}
              />
            } />
            <Route path="/journeys" element={<Journeys user={user} />} />
            <Route path="/drivers" element={<Drivers user={user} />} />
            <Route path="/vehicles" element={<Vehicles user={user} />} />
            <Route path="/trailers" element={<Trailers user={user} />} />
            <Route path="/vehicle-lifecycle" element={<VehicleLifecycle user={user} />} />
            <Route path="/maintenance" element={<MaintenanceDashboard user={user} />} />
            <Route path="/spare-parts" element={<SpareParts user={user} />} />
            <Route path="/warehouses" element={<Warehouses user={user} />} />
            <Route path="/warehouse-management" element={<WarehouseManagement user={user} />} />
            <Route path="/inventory-dashboard" element={<InventoryDashboard user={user} />} />
            <Route path="/stock-alerts" element={<StockAlerts user={user} />} />
            <Route path="/create-purchase-invoice" element={<CreatePurchaseInvoice user={user} />} />
            <Route path="/spare-parts-reports" element={<SparePartsReports user={user} />} />
            <Route path="/garage-expenses" element={<GarageExpenses user={user} />} />
            <Route path="/reports/select" element={<ReportSelector user={user} />} />
            <Route path="/reports" element={<Reports user={user} />} />
            <Route path="/control-center" element={<ControlCenter user={user} />} />
            <Route path="/accounting" element={<DriverAccounting user={user} />} />
            <Route path="/custody-reports" element={<CustodyReports user={user} />} />
            <Route path="/fuel-accounting" element={<FuelAccounting user={user} />} />
            <Route path="/branches" element={<Branches user={user} />} />
            <Route path="/companies" element={<Companies user={user} />} />
            <Route path="/traffic" element={<TrafficViolations user={user} />} />
            <Route path="/vehicle-licenses" element={<Licenses user={user} />} />
            <Route path="/documents" element={<Documents user={user} />} />
            <Route path="/stock-movements" element={<StockMovements user={user} />} />
            <Route path="/employees" element={<Employees user={user} />} />
            <Route path="/annual-inspection" element={<AnnualInspections user={user} />} />
            <Route path="/alerts" element={<AlertCenter user={user} />} />
            <Route path="/rental" element={<RentalShops user={user} />} />
            <Route path="/trip-card-archive" element={<TripCardArchive user={user} />} />

            <Route path="/contracts" element={<ComingSoonPage title="العقود" description="إدارة العقود والتجديدات والشروط." />} />
            <Route path="/person-files" element={<ComingSoonPage title="ملفات الأشخاص" description="ملفات الموظفين والسائقين والعملاء." />} />
            <Route path="/vehicle-components" element={<ComingSoonPage title="مكونات السيارات" description="إدارة القطع المكونة والملحقات والمواد." />} />
            <Route path="/external-workers" element={<ComingSoonPage title="العمال الخارجيون" description="سجل العمال والموردين الخارجيين." />} />
            <Route path="/oil-types" element={<ComingSoonPage title="الزيوت" description="قوائم الزيوت وفترات الاستبدال." />} />
            <Route path="/purchase-requests" element={<ComingSoonPage title="طلبات الشراء" description="إدارة طلبات الشراء الداخلية." />} />
            <Route path="/driver-advances" element={<DriverAdvances user={user} />} />
            <Route path="/driver-ledger" element={<Navigate to="/accounting" replace />} />
            <Route path="/advances" element={<DriverAdvances user={user} />} />
            <Route path="/settlements" element={<Navigate to="/journeys" replace />} />
            <Route path="/supplier-accounts" element={<ComingSoonPage title="حسابات الموردين" description="رصيد الموردين والمعاملات." />} />
            <Route path="/revenues" element={<Navigate to="/reports?type=financial" replace />} />
            <Route path="/profits" element={<Navigate to="/reports?type=financial" replace />} />
            <Route path="/tenants" element={<Navigate to="/rental?tab=contracts" replace />} />
            <Route path="/rent-contracts" element={<Navigate to="/rental?tab=contracts" replace />} />
            <Route path="/rent-dues" element={<ComingSoonPage title="الإيجارات المستحقة" description="مراقبة المستحقات والمدفوعات." />} />
            <Route path="/collections" element={<Navigate to="/rental?tab=payments" replace />} />
            <Route path="/tenant-account" element={<Navigate to="/rental?tab=contracts" replace />} />
            <Route path="/trailer-licenses" element={<Licenses user={user} />} />
            <Route path="/insurance" element={<Licenses user={user} />} />
            <Route path="/insurance-claims" element={<ComingSoonPage title="المطالبات التأمينية" description="متابعة المطالبات والتعويضات." />} />
            <Route path="/custom-reports" element={<ComingSoonPage title="تقارير مخصصة" description="إنشاء تقارير مخصصة حسب المتطلبات." />} />
            <Route path="/users" element={<ComingSoonPage title="المستخدمون" description="إدارة المستخدمين والأدوار." />} />
            <Route path="/permissions" element={<ComingSoonPage title="الصلاحيات" description="إدارة الصلاحيات والوصول." />} />
            <Route path="/system-settings" element={<ComingSoonPage title="إعدادات النظام" description="تكوين النظام والإشعارات والتفضيلات." />} />
            <Route path="/document-templates" element={<ComingSoonPage title="قوالب المستندات" description="ملفات القوالب والمستندات." />} />
            <Route path="/document-numbering" element={<ComingSoonPage title="ترقيم المستندات" description="تنظيم أرقام وتسلسل المستندات." />} />
            <Route path="/audit-log" element={<ComingSoonPage title="سجل العمليات" description="تتبع جميع العمليات والتغييرات." />} />
            <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </div>
        </Content>
        <footer className="app-footer no-print" dir="rtl">
          <div className="app-footer__company">
            <strong>{companyFooter.company_name}</strong>
            {companyFooter.company_address && <span>{companyFooter.company_address}</span>}
            {companyFooter.company_phone && <span>{companyFooter.company_phone}</span>}
          </div>
          <span>© {new Date().getFullYear()} جميع الحقوق محفوظة</span>
        </footer>
      </Layout>
    </Layout>
  );
}

function App() {
  return <AppContent />;
}

export default App;
