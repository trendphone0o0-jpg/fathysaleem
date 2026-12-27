import React, { useState, useEffect, useCallback } from 'react';
import Modal from '../components/AppModal';
import { Card, Row, Col, Statistic, Table, DatePicker, Spin, message, Tag, Button, Space, Form, Input, InputNumber, Select } from 'antd';
import { ReloadOutlined, PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import api, { maintenanceAPI, sparePartsAPI, branchAPI, journeyAPI, fetchAllPages } from '../services/api';

const GarageExpenses = () => {
  const [loading, setLoading] = useState(false);
  const [maintenanceRecords, setMaintenanceRecords] = useState([]);
  const [maintenanceUsage, setMaintenanceUsage] = useState([]);
  const [purchaseInvoices, setPurchaseInvoices] = useState([]);
  const [journeys, setJourneys] = useState([]);
  const [custodyTransactions, setCustodyTransactions] = useState([]);
  const [rentalPayments, setRentalPayments] = useState([]);
  const [manualExpenses, setManualExpenses] = useState([]);
  const [vehicleTransactions, setVehicleTransactions] = useState([]);
  const [dateRange, setDateRange] = useState([dayjs().subtract(30, 'days'), dayjs()]);
  const [expenseModalVisible, setExpenseModalVisible] = useState(false);
  const [vehicleModalVisible, setVehicleModalVisible] = useState(false);
  const [editingExpense, setEditingExpense] = useState(null);
  const [editingVehicleTransaction, setEditingVehicleTransaction] = useState(null);
  const [expenseForm] = Form.useForm();
  const [vehicleForm] = Form.useForm();

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [maintenanceRes, usageRes, invoicesRes, journeysRes, custodyRes, rentalRes] = await Promise.all([
        fetchAllPages((params) => maintenanceAPI.getMaintenance(params)),
        sparePartsAPI.getMaintenanceUsage(),
        sparePartsAPI.getPurchaseInvoices(),
        journeyAPI.getJourneys({ page_size: 100 }),
        branchAPI.getAllBranchesSummary(),
        api.get('/rental/payments/'),
      ]);

      setMaintenanceRecords(maintenanceRes);
      setMaintenanceUsage(usageRes.data.results || usageRes.data || []);
      setPurchaseInvoices(invoicesRes.data.results || invoicesRes.data || []);
      setJourneys(journeysRes.data.results || journeysRes.data || []);
      setCustodyTransactions(custodyRes.data?.branches || custodyRes.data?.results || custodyRes.data || []);
      setRentalPayments(rentalRes.data.results || rentalRes.data || []);

      if (typeof window !== 'undefined') {
        const storedExpenses = JSON.parse(window.localStorage.getItem('garage_manual_expenses') || '[]');
        const storedVehicles = JSON.parse(window.localStorage.getItem('garage_vehicle_transactions') || '[]');
        setManualExpenses(storedExpenses);
        setVehicleTransactions(storedVehicles);
      }
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'خطأ في تحميل مصروفات الجراج';
      message.error(errorMsg);
      console.error('Error loading garage expenses:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const isWithinRange = (value) => {
    if (!value) return false;
    const current = dayjs(value);
    if (!current.isValid()) return false;
    if (!dateRange[0] || !dateRange[1]) return true;
    const start = dayjs(dateRange[0]).startOf('day').valueOf();
    const end = dayjs(dateRange[1]).endOf('day').valueOf();
    const timestamp = current.valueOf();
    return timestamp >= start && timestamp <= end;
  };

  const getMovementLabel = (movementType) => {
    const labels = {
      used: 'استخدام',
      returned_to_stock: 'إرجاع للمخزن',
      installed: 'تركيب مباشر',
    };
    return labels[movementType] || movementType || '—';
  };

  const saveLocalData = (key, value) => {
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(key, JSON.stringify(value));
    }
  };

  const resetExpenseModal = () => {
    setExpenseModalVisible(false);
    setEditingExpense(null);
    expenseForm.resetFields();
  };

  const resetVehicleModal = () => {
    setVehicleModalVisible(false);
    setEditingVehicleTransaction(null);
    vehicleForm.resetFields();
  };

  const openExpenseModal = (record = null) => {
    if (record) {
      setEditingExpense(record);
      expenseForm.setFieldsValue({
        description: record.description,
        amount: record.amount,
        expense_date: dayjs(record.date),
        notes: record.notes,
      });
    } else {
      setEditingExpense(null);
      expenseForm.resetFields();
    }
    setExpenseModalVisible(true);
  };

  const openVehicleModal = (record = null) => {
    if (record) {
      setEditingVehicleTransaction(record);
      vehicleForm.setFieldsValue({
        transaction_type: record.transaction_type,
        vehicle_name: record.vehicle_name,
        vehicle_plate: record.vehicle_plate,
        amount: record.amount,
        transaction_date: dayjs(record.date),
        notes: record.notes,
      });
    } else {
      setEditingVehicleTransaction(null);
      vehicleForm.resetFields();
    }
    setVehicleModalVisible(true);
  };

  const handleAddExpense = (values) => {
    const entryData = {
      description: values.description,
      amount: Number(values.amount || 0),
      date: dayjs(values.expense_date).format('YYYY-MM-DD'),
      notes: values.notes || '—',
    };

    let next = [];
    if (editingExpense) {
      next = manualExpenses.map((item) => item.id === editingExpense.id ? { ...item, ...entryData } : item);
      message.success('تم تعديل المصروف الطارئ بنجاح');
    } else {
      next = [{ id: Date.now(), ...entryData }, ...manualExpenses];
      message.success('تم إضافة المصروف الطارئ بنجاح');
    }

    setManualExpenses(next);
    saveLocalData('garage_manual_expenses', next);
    resetExpenseModal();
  };

  const handleDeleteExpense = (id) => {
    const next = manualExpenses.filter((item) => item.id !== id);
    setManualExpenses(next);
    saveLocalData('garage_manual_expenses', next);
    message.success('تم حذف المصروف الطارئ بنجاح');
  };

  const handleAddVehicleTransaction = (values) => {
    const entryData = {
      transaction_type: values.transaction_type,
      vehicle_name: values.vehicle_name,
      vehicle_plate: values.vehicle_plate,
      amount: Number(values.amount || 0),
      date: dayjs(values.transaction_date).format('YYYY-MM-DD'),
      notes: values.notes || '—',
    };

    let next = [];
    if (editingVehicleTransaction) {
      next = vehicleTransactions.map((item) => item.id === editingVehicleTransaction.id ? { ...item, ...entryData } : item);
      message.success('تم تعديل عملية المركبة بنجاح');
    } else {
      next = [{ id: Date.now(), ...entryData }, ...vehicleTransactions];
      message.success('تم تسجيل عملية المركبة بنجاح');
    }

    setVehicleTransactions(next);
    saveLocalData('garage_vehicle_transactions', next);
    resetVehicleModal();
  };

  const handleDeleteVehicleTransaction = (id) => {
    const next = vehicleTransactions.filter((item) => item.id !== id);
    setVehicleTransactions(next);
    saveLocalData('garage_vehicle_transactions', next);
    message.success('تم حذف عملية المركبة بنجاح');
  };

  const getExpenseRows = () => {
    const rows = [];

    maintenanceRecords.forEach((record) => {
      if (!isWithinRange(record.start_date || record.created_at)) return;
      rows.push({
        key: `maintenance-${record.id}`,
        category: 'صيانة',
        categoryColor: 'blue',
        date: record.start_date || record.created_at,
        vehicle: record.vehicle_plate || record.vehicle_info?.plate_number || '—',
        description: record.type === 'oil_change'
          ? `تغيير زيت — ${record.description || record.type_display || 'صيانة'}`
          : record.description || record.type_display || 'صيانة',
        source: record.location_display || 'ورشة',
        amount: Number(record.total_cost || 0),
        status: record.status_display || '—',
      });
    });

    maintenanceUsage.forEach((record) => {
      if (!isWithinRange(record.usage_date)) return;
      rows.push({
        key: `usage-${record.id}`,
        category: 'قطع غيار',
        categoryColor: 'orange',
        date: record.usage_date,
        vehicle: '—',
        description: `${record.spare_part_name || 'قطعة'} (${getMovementLabel(record.movement_type)})`,
        source: record.warehouse_name || '—',
        amount: Number(record.total_cost || 0),
        status: record.invoice_number ? `فاتورة: ${record.invoice_number}` : '—',
      });
    });

    purchaseInvoices.forEach((invoice) => {
      if (!isWithinRange(invoice.invoice_date)) return;
      rows.push({
        key: `invoice-${invoice.id}`,
        category: 'فاتورة شراء',
        categoryColor: 'green',
        date: invoice.invoice_date,
        vehicle: '—',
        description: `فاتورة ${invoice.invoice_number}`,
        source: invoice.supplier_name || '—',
        amount: Number(invoice.total_amount || 0),
        status: invoice.status_display || invoice.status || '—',
      });
    });

    journeys.forEach((journey) => {
      if (!isWithinRange(journey.start_date || journey.created_at)) return;
      const journeyExpense = Number(journey.total_expenses || 0);
      if (journeyExpense > 0) {
        rows.push({
          key: `journey-${journey.id}`,
          category: 'رحلات',
          categoryColor: 'purple',
          date: journey.start_date || journey.created_at,
          vehicle: journey.vehicle_plate || journey.vehicle?.plate_number || '—',
          description: `رحلة ${journey.journey_number || journey.id}`,
          source: journey.driver_name || journey.driver?.username || '—',
          amount: journeyExpense,
          status: journey.status || '—',
        });
      }

      const journeyNollon = Number(journey.total_nollon || 0);
      if (journeyNollon > 0) {
        rows.push({
          key: `nollon-${journey.id}`,
          category: 'النولون',
          categoryColor: 'geekblue',
          date: journey.start_date || journey.created_at,
          vehicle: journey.vehicle_plate || journey.vehicle?.plate_number || '—',
          description: `نولون ${journey.journey_number || journey.id}`,
          source: journey.driver_name || journey.driver?.username || '—',
          amount: journeyNollon,
          status: journey.status || '—',
        });
      }
    });

    if (Array.isArray(custodyTransactions)) {
      custodyTransactions.forEach((item) => {
        const amount = Number(item.amount || item.used || 0);
        if (amount <= 0 || !isWithinRange(item.created_at)) return;
        rows.push({
          key: `custody-${item.id || Math.random()}`,
          category: 'عهدة مكاتب',
          categoryColor: 'gold',
          date: item.created_at,
          vehicle: '—',
          description: item.notes || 'استهلاك عهدة',
          source: item.branch_name || item.branch || '—',
          amount,
          status: item.transaction_type_display || item.transaction_type || '—',
        });
      });
    }

    rentalPayments.forEach((payment) => {
      if (!isWithinRange(payment.payment_date)) return;
      rows.push({
        key: `rental-${payment.id}`,
        category: 'إيجار محلات',
        categoryColor: 'cyan',
        date: payment.payment_date,
        vehicle: '—',
        description: `دفع إيجار ${payment.reference_number || ''}`.trim(),
        source: payment.rental_contract?.rental_shop_info?.name || '—',
        amount: Number(payment.amount || 0),
        status: payment.status_display || payment.status || '—',
      });
    });

    manualExpenses.forEach((entry) => {
      if (!isWithinRange(entry.date)) return;
      rows.push({
        key: `manual-${entry.id}`,
        category: 'مصروفات طارئة',
        categoryColor: 'volcano',
        date: entry.date,
        vehicle: '—',
        description: entry.description,
        source: 'إدخال يدوي',
        amount: Number(entry.amount || 0),
        status: entry.notes || '—',
      });
    });

    vehicleTransactions.forEach((entry) => {
      if (!isWithinRange(entry.date)) return;
      rows.push({
        key: `vehicle-${entry.id}`,
        category: 'شراء/بيع مركبات',
        categoryColor: 'red',
        date: entry.date,
        vehicle: entry.vehicle_plate || entry.vehicle_name || '—',
        description: `${entry.transaction_type === 'sale' ? 'بيع' : 'شراء'} ${entry.vehicle_name || 'مركبة'}`,
        source: entry.transaction_type === 'sale' ? 'بيع' : 'شراء',
        amount: Number(entry.amount || 0),
        status: entry.notes || '—',
      });
    });

    return rows.sort((a, b) => dayjs(b.date).valueOf() - dayjs(a.date).valueOf());
  };

  const expenseRows = getExpenseRows();
  const maintenanceTotal = expenseRows.filter((row) => row.category === 'صيانة').reduce((sum, row) => sum + row.amount, 0);
  const sparePartsTotal = expenseRows.filter((row) => row.category === 'قطع غيار').reduce((sum, row) => sum + row.amount, 0);
  const invoiceTotal = expenseRows.filter((row) => row.category === 'فاتورة شراء').reduce((sum, row) => sum + row.amount, 0);
  const journeyTotal = expenseRows.filter((row) => row.category === 'رحلات').reduce((sum, row) => sum + row.amount, 0);
  const nollonTotal = expenseRows.filter((row) => row.category === 'النولون').reduce((sum, row) => sum + row.amount, 0);
  const custodyTotal = expenseRows.filter((row) => row.category === 'عهدة مكاتب').reduce((sum, row) => sum + row.amount, 0);
  const rentalTotal = expenseRows.filter((row) => row.category === 'إيجار محلات').reduce((sum, row) => sum + row.amount, 0);
  const emergencyTotal = expenseRows.filter((row) => row.category === 'مصروفات طارئة').reduce((sum, row) => sum + row.amount, 0);
  const vehicleTotal = expenseRows.filter((row) => row.category === 'شراء/بيع مركبات').reduce((sum, row) => sum + row.amount, 0);
  const grandTotal = maintenanceTotal + sparePartsTotal + invoiceTotal + journeyTotal + nollonTotal + custodyTotal + rentalTotal + emergencyTotal + vehicleTotal;

  const columns = [
    {
      title: 'الفئة',
      dataIndex: 'category',
      key: 'category',
      width: 120,
      render: (text, record) => <Tag color={record.categoryColor}>{text}</Tag>,
    },
    {
      title: 'التاريخ',
      dataIndex: 'date',
      key: 'date',
      width: 110,
      render: (value) => dayjs(value).format('YYYY-MM-DD'),
    },
    {
      title: 'المركبة',
      dataIndex: 'vehicle',
      key: 'vehicle',
      width: 120,
    },
    {
      title: 'الوصف',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: 'المصدر',
      dataIndex: 'source',
      key: 'source',
      width: 140,
    },
    {
      title: 'المبلغ',
      dataIndex: 'amount',
      key: 'amount',
      width: 120,
      render: (value) => `${Number(value || 0).toFixed(2)} ج.م`,
    },
    {
      title: 'الحالة/البيان',
      dataIndex: 'status',
      key: 'status',
      width: 160,
      render: (value) => value || '—',
    },
    {
      title: 'الإجراءات',
      key: 'actions',
      width: 120,
      render: (_, record) => {
        if (record.category === 'مصروفات طارئة') {
          return (
            <Space size="small">
              <Button icon={<EditOutlined />} size="small" onClick={() => openExpenseModal(record)} />
              <Button icon={<DeleteOutlined />} size="small" danger onClick={() => handleDeleteExpense(record.key.replace('manual-', ''))} />
            </Space>
          );
        }
        if (record.category === 'شراء/بيع مركبات') {
          return (
            <Space size="small">
              <Button icon={<EditOutlined />} size="small" onClick={() => openVehicleModal(record)} />
              <Button icon={<DeleteOutlined />} size="small" danger onClick={() => handleDeleteVehicleTransaction(record.key.replace('vehicle-', ''))} />
            </Space>
          );
        }
        return null;
      },
    },
  ];

  return (
    <div className="finance-expenses-page" dir="rtl">
      <Card
        title="مصروفات الجراج المجمعة"
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} onClick={loadData}>
              تحديث
            </Button>
          </Space>
        }
      >
        <Row gutter={16} style={{ marginBottom: 16 }}>
          <Col xs={24} lg={12}>
            <DatePicker.RangePicker
              value={dateRange}
              onChange={(dates) => setDateRange(dates || [dayjs().subtract(30, 'days'), dayjs()])}
              style={{ width: '100%' }}
            />
          </Col>
        </Row>

        <Spin spinning={loading}>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} sm={4}>
              <Statistic title="الصيانة" value={maintenanceTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={4}>
              <Statistic title="قطع غيار" value={sparePartsTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={4}>
              <Statistic title="فواتير شراء" value={invoiceTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={4}>
              <Statistic title="رحلات" value={journeyTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={4}>
              <Statistic title="نولون" value={nollonTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={4}>
              <Statistic title="عهدة مكاتب" value={custodyTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={4}>
              <Statistic title="إيجار محلات" value={rentalTotal} suffix="ج.م" />
            </Col>
          </Row>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} sm={12}>
              <Statistic title="مصروفات طارئة" value={emergencyTotal} suffix="ج.م" />
            </Col>
            <Col xs={24} sm={12}>
              <Statistic title="شراء/بيع مركبات" value={vehicleTotal} suffix="ج.م" />
            </Col>
          </Row>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col span={24}>
              <Statistic title="الإجمالي الكلي" value={grandTotal} suffix="ج.م" />
            </Col>
          </Row>

          <Card size="small" title="إدخالات سريعة" style={{ marginBottom: 16 }}>
            <Space>
              <Button type="primary" icon={<PlusOutlined />} onClick={() => openExpenseModal()}>
                إضافة مصروف طارئ
              </Button>
              <Button icon={<PlusOutlined />} onClick={() => openVehicleModal()}>
                تسجيل شراء/بيع مركبة
              </Button>
            </Space>
          </Card>

          <Table
            columns={columns}
            dataSource={expenseRows}
            pagination={{ pageSize: 10 }}
            rowKey="key"
            bordered
          />
        </Spin>
      </Card>

      <Modal title={editingExpense ? 'تعديل مصروف طارئ' : 'إضافة مصروف طارئ'} open={expenseModalVisible} onCancel={resetExpenseModal} onOk={() => expenseForm.submit()}>
        <Form form={expenseForm} layout="vertical" onFinish={handleAddExpense}>
          <Form.Item label="الوصف" name="description" rules={[{ required: true, message: 'الوصف مطلوب' }]}> 
            <Input />
          </Form.Item>
          <Form.Item label="المبلغ" name="amount" rules={[{ required: true, message: 'المبلغ مطلوب' }]}> 
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="التاريخ" name="expense_date" initialValue={dayjs()} rules={[{ required: true, message: 'التاريخ مطلوب' }]}> 
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="ملاحظات" name="notes">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title={editingVehicleTransaction ? 'تعديل شراء/بيع مركبة' : 'تسجيل شراء/بيع مركبة'} open={vehicleModalVisible} onCancel={resetVehicleModal} onOk={() => vehicleForm.submit()}>
        <Form form={vehicleForm} layout="vertical" onFinish={handleAddVehicleTransaction}>
          <Form.Item label="النوع" name="transaction_type" initialValue="purchase" rules={[{ required: true, message: 'النوع مطلوب' }]}> 
            <Select>
              <Select.Option value="purchase">شراء</Select.Option>
              <Select.Option value="sale">بيع</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item label="اسم المركبة" name="vehicle_name" rules={[{ required: true, message: 'اسم المركبة مطلوب' }]}> 
            <Input />
          </Form.Item>
          <Form.Item label="رقم اللوحة" name="vehicle_plate">
            <Input />
          </Form.Item>
          <Form.Item label="المبلغ" name="amount" rules={[{ required: true, message: 'المبلغ مطلوب' }]}> 
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="التاريخ" name="transaction_date" initialValue={dayjs()} rules={[{ required: true, message: 'التاريخ مطلوب' }]}> 
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="ملاحظات" name="notes">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default GarageExpenses;
