import React, { useCallback, useEffect, useState } from 'react';
import { Button, Card, Col, DatePicker, Form, Input, Modal, Row, Select, Statistic, Table, Tabs, Tag, message } from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { sparePartsAPI, fetchAllPages } from '../services/api';
import dayjs from 'dayjs';

const WarehouseManagement = () => {
  const [suppliers, setSuppliers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [parts, setParts] = useState([]);
  const [transfers, setTransfers] = useState([]);
  const [payments, setPayments] = useState([]);
  const [installments, setInstallments] = useState([]);
  const [supplierFilter, setSupplierFilter] = useState('all');
  const [invoiceStatusFilter, setInvoiceStatusFilter] = useState('all');
  const [supplierDateRange, setSupplierDateRange] = useState(null);
  const [supplierMonth, setSupplierMonth] = useState(dayjs());
  const [paymentVisible, setPaymentVisible] = useState(false);
  const [paymentForm] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [supplierVisible, setSupplierVisible] = useState(false);
  const [transferVisible, setTransferVisible] = useState(false);
  const [supplierForm] = Form.useForm();
  const [transferForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allSuppliers, allOrders, allInvoices, allWarehouses, allParts, allTransfers, allPayments, allInstallments] = await Promise.all([
        fetchAllPages(sparePartsAPI.getSuppliers),
        fetchAllPages(sparePartsAPI.getPurchaseOrders),
        fetchAllPages(sparePartsAPI.getPurchaseInvoices),
        fetchAllPages(sparePartsAPI.getWarehouses),
        fetchAllPages(sparePartsAPI.getSpareParts),
        fetchAllPages(sparePartsAPI.getStockTransfers),
        fetchAllPages(sparePartsAPI.getSupplierPayments),
        fetchAllPages(sparePartsAPI.getSupplierInstallments),
      ]);
      setSuppliers(allSuppliers); setOrders(allOrders); setInvoices(allInvoices); setWarehouses(allWarehouses); setParts(allParts); setTransfers(allTransfers); setPayments(allPayments); setInstallments(allInstallments);
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل الموردين والمشتريات'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const saveSupplier = async (values) => {
    try { await sparePartsAPI.createSupplier(values); message.success('تمت إضافة المورد'); setSupplierVisible(false); supplierForm.resetFields(); load(); }
    catch (error) { message.error(error.response?.data?.detail || 'تعذر حفظ المورد'); }
  };

  const createTransfer = async (values) => {
    try {
      await sparePartsAPI.createStockTransfer({
        source_warehouse: values.source_warehouse,
        destination_warehouse: values.destination_warehouse,
        notes: values.notes,
        items: values.items.map((item) => ({ spare_part: item.spare_part, quantity: item.quantity })),
      });
      message.success('تم إنشاء أمر التحويل');
      setTransferVisible(false); transferForm.resetFields(); load();
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر إنشاء التحويل'); }
  };

  const receiveInvoice = async (record) => {
    try { await sparePartsAPI.markInvoiceAsReceived(record.id); message.success('تم استلام الفاتورة وتحديث الجرد ووحدات القطع'); load(); }
    catch (error) { message.error(error.response?.data?.detail || 'تعذر استلام الفاتورة'); }
  };

  const filteredSupplierInvoices = invoices.filter((invoice) => {
    const matchesSupplier = supplierFilter === 'all' || String(invoice.supplier) === String(supplierFilter);
    const matchesStatus = invoiceStatusFilter === 'all'
      || (invoiceStatusFilter === 'paid' && Number(invoice.paid_amount || 0) >= Number(invoice.total_amount || 0))
      || (invoiceStatusFilter === 'credit' && (invoice.payment_type === 'on_account' || invoice.payment_type === 'installment'))
      || (invoiceStatusFilter === 'pending' && invoice.status !== 'received');
    const matchesDate = !supplierDateRange
      || (!supplierDateRange[0] && !supplierDateRange[1])
      || (!supplierDateRange[0] || invoice.invoice_date >= supplierDateRange[0].format('YYYY-MM-DD'))
      && (!supplierDateRange[1] || invoice.invoice_date <= supplierDateRange[1].format('YYYY-MM-DD'));
    const matchesMonth = !supplierMonth || String(invoice.invoice_date).slice(0, 7) === supplierMonth.format('YYYY-MM');
    return matchesSupplier && matchesStatus && matchesDate && matchesMonth;
  });

  const supplierTotalInvoiced = filteredSupplierInvoices.reduce((sum, invoice) => sum + Number(invoice.total_amount || 0), 0);
  const supplierTotalPaid = payments
    .filter((payment) => supplierFilter === 'all' || String(payment.supplier) === String(supplierFilter))
    .reduce((sum, payment) => sum + Number(payment.amount || 0), 0);
  const supplierOutstanding = supplierTotalInvoiced - supplierTotalPaid;
  const filteredSupplierPayments = payments.filter((payment) =>
    (supplierFilter === 'all' || String(payment.supplier) === String(supplierFilter))
    && (!supplierMonth || String(payment.payment_date).slice(0, 7) === supplierMonth.format('YYYY-MM'))
  );
  const saveSupplierPayment = async (values) => {
    try {
      await sparePartsAPI.createSupplierPayment({
        supplier: values.supplier,
        invoice: values.invoice || null,
        installment: values.installment || null,
        amount: Number(values.amount),
        payment_date: values.payment_date.format('YYYY-MM-DD'),
        payment_method: values.payment_method,
        reference_number: values.reference_number || '',
        notes: values.notes || '',
      });
      message.success('تم تسجيل دفعة المورد');
      setPaymentVisible(false);
      paymentForm.resetFields();
      await load();
    } catch (error) {
      message.error(error.response?.data?.detail || error.response?.data?.amount?.[0] || 'تعذر تسجيل دفعة المورد');
    }
  };

  return (
    <div dir="rtl">
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <div><h1 style={{ margin: 0 }}>الموردون والمشتريات والمستودعات</h1><small>أوامر المورد والتوريد والاستلام والتحويل بين المخازن</small></div>
        <Button icon={<ReloadOutlined />} onClick={load}>تحديث</Button>
      </div>
      <Tabs items={[
        { key: 'suppliers', label: 'الموردون', children: <Card extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setSupplierVisible(true)}>مورد جديد</Button>}><Table rowKey="id" loading={loading} dataSource={suppliers} pagination={{ pageSize: 12 }} columns={[
          { title: 'المورد', dataIndex: 'name' }, { title: 'جهة الاتصال', dataIndex: 'contact_person' },
          { title: 'الهاتف', dataIndex: 'phone' }, { title: 'العنوان', dataIndex: 'address', ellipsis: true },
          { title: 'الحالة', dataIndex: 'is_approved', render: (v) => <Tag color={v ? 'green' : 'default'}>{v ? 'معتمد' : 'غير معتمد'}</Tag> },
        ]} /></Card> },
        { key: 'purchaseOrders', label: 'أوامر الشراء', children: <Card><Table rowKey="id" loading={loading} dataSource={orders} pagination={{ pageSize: 12 }} columns={[
          { title: 'رقم الأمر', dataIndex: 'order_number' }, { title: 'المورد', dataIndex: 'supplier_name' },
          { title: 'التاريخ', dataIndex: 'order_date' },
          { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag>{v}</Tag> },
        ]} /></Card> },
        { key: 'invoices', label: 'فواتير التوريد', children: <Card><Table rowKey="id" loading={loading} dataSource={invoices} pagination={{ pageSize: 12 }} columns={[
          { title: 'رقم الفاتورة', dataIndex: 'invoice_number' }, { title: 'المورد', dataIndex: 'supplier_name' },
          { title: 'التاريخ', dataIndex: 'invoice_date' }, { title: 'الإجمالي', dataIndex: 'total_amount', render: (v) => `${Number(v || 0).toLocaleString('ar-EG')} ج.م` },
          { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'received' ? 'green' : v === 'partial' ? 'gold' : 'blue'}>{v}</Tag> },
          { title: 'إجراء', render: (_, record) => record.status !== 'received' ? <Button size="small" onClick={() => receiveInvoice(record)}>اعتماد الاستلام</Button> : null },
        ]} /></Card> },
        { key: 'receipts', label: 'التحويلات والاستلام', children: <Card extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setTransferVisible(true)}>تحويل مخزني</Button>}><Table rowKey="id" loading={loading} dataSource={transfers} pagination={{ pageSize: 12 }} columns={[
          { title: 'رقم التحويل', dataIndex: 'transfer_number' }, { title: 'من', dataIndex: 'source_warehouse_name' },
          { title: 'إلى', dataIndex: 'destination_warehouse_name' }, { title: 'الحالة', dataIndex: 'status_display' },
        ]} /></Card> },
        { key: 'supplierAccounting', label: 'حساب الموردين', children: (
          <Card>
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12 }}>
              <Button type="primary" onClick={() => { paymentForm.resetFields(); setPaymentVisible(true); }}>تسجيل دفعة مورد</Button>
            </div>
            <Row gutter={[12, 12]} style={{ marginBottom: 16 }}>
              <Col xs={24} md={6}><Select value={supplierFilter} onChange={setSupplierFilter} style={{ width: '100%' }} options={[{ value: 'all', label: 'كل الموردين' }, ...suppliers.map((supplier) => ({ value: supplier.id, label: supplier.name }))]} /></Col>
              <Col xs={24} md={6}><Select value={invoiceStatusFilter} onChange={setInvoiceStatusFilter} style={{ width: '100%' }} options={[{ value: 'all', label: 'كل الفواتير' }, { value: 'pending', label: 'معلقة' }, { value: 'paid', label: 'مدفوعة' }, { value: 'credit', label: 'آجلة/أقساط' }]} /></Col>
              <Col xs={24} md={6}><DatePicker picker="month" value={supplierMonth} onChange={(value) => setSupplierMonth(value)} format="YYYY-MM" style={{ width: '100%' }} /></Col>
              <Col xs={24} md={6}><DatePicker.RangePicker value={supplierDateRange} onChange={setSupplierDateRange} style={{ width: '100%' }} /></Col>
            </Row>
            <Row gutter={[12, 12]} style={{ marginBottom: 16 }}>
              <Col xs={24} md={8}><Card><Statistic title="إجمالي الفواتير" value={supplierTotalInvoiced} suffix="ج.م" precision={2} /></Card></Col>
              <Col xs={24} md={8}><Card><Statistic title="المدفوع للموردين" value={supplierTotalPaid} suffix="ج.م" precision={2} /></Card></Col>
              <Col xs={24} md={8}><Card><Statistic title="المتبقي على الشركة" value={supplierOutstanding} suffix="ج.م" precision={2} valueStyle={{ color: supplierOutstanding > 0 ? '#cf1322' : '#389e0d' }} /></Card></Col>
            </Row>
            <Table
              rowKey="id"
              loading={loading}
              dataSource={filteredSupplierInvoices}
              pagination={{ pageSize: 12 }}
              scroll={{ x: 900 }}
              columns={[
                { title: 'رقم الفاتورة', dataIndex: 'invoice_number' },
                { title: 'المورد', dataIndex: 'supplier_name' },
                { title: 'التاريخ', dataIndex: 'invoice_date' },
                { title: 'طريقة الدفع', dataIndex: 'payment_type', render: (value) => value === 'cash' ? 'نقدي' : value === 'installment' ? 'أقساط' : 'آجل' },
                { title: 'الإجمالي', dataIndex: 'total_amount', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
                { title: 'الحالة', dataIndex: 'status', render: (value) => <Tag color={value === 'received' ? 'green' : value === 'cancelled' ? 'red' : 'gold'}>{value === 'received' ? 'مستلمة' : value === 'cancelled' ? 'ملغاة' : 'معلقة'}</Tag> },
              ]}
            />
            <Table
              style={{ marginTop: 16 }}
              rowKey="id"
              title={() => 'دفعات الموردين'}
              dataSource={filteredSupplierPayments}
              pagination={{ pageSize: 8 }}
              scroll={{ x: 700 }}
              columns={[
                { title: 'المورد', dataIndex: 'supplier_name', render: (value, record) => value || record.supplier || '—' },
                { title: 'رقم الفاتورة', dataIndex: 'invoice_number', render: (value) => value || '—' },
                { title: 'التاريخ', dataIndex: 'payment_date' },
                { title: 'طريقة الدفع', dataIndex: 'payment_method', render: (value) => value === 'bank_transfer' ? 'تحويل بنكي' : value === 'cheque' ? 'شيك' : value === 'cash' ? 'كاش' : value || 'أخرى' },
                { title: 'المبلغ', dataIndex: 'amount', render: (value) => `${Number(value || 0).toLocaleString('ar-EG')} ج.م` },
                { title: 'المرجع', dataIndex: 'reference_number', render: (value) => value || '—' },
              ]}
            />
          </Card>
        )},
      ]} />

      <Modal open={supplierVisible} title="مورد جديد" onCancel={() => setSupplierVisible(false)} onOk={() => supplierForm.submit()} destroyOnHidden>
        <Form form={supplierForm} layout="vertical" onFinish={saveSupplier}>
          <Form.Item name="name" label="اسم المورد" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="contact_person" label="جهة الاتصال" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="phone" label="الهاتف" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="email" label="البريد الإلكتروني"><Input /></Form.Item>
          <Form.Item name="address" label="العنوان" rules={[{ required: true }]}><Input.TextArea /></Form.Item>
          <Form.Item name="is_approved" label="معتمد" initialValue={true}><Select options={[{ value: true, label: 'معتمد' }, { value: false, label: 'غير معتمد' }]} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={paymentVisible} title="تسجيل دفعة مورد" onCancel={() => setPaymentVisible(false)} onOk={() => paymentForm.submit()} destroyOnHidden width={620}>
        <Form form={paymentForm} layout="vertical" onFinish={saveSupplierPayment}>
          <Form.Item name="supplier" label="المورد" rules={[{ required: true }]}><Select options={suppliers.map((supplier) => ({ value: supplier.id, label: supplier.name }))} /></Form.Item>
          <Form.Item name="invoice" label="الفاتورة"><Select allowClear options={invoices.map((invoice) => ({ value: invoice.id, label: `${invoice.invoice_number} - ${Number(invoice.total_amount || 0).toLocaleString('ar-EG')} ج.م` }))} /></Form.Item>
          <Form.Item name="payment_date" label="تاريخ الدفع" rules={[{ required: true }]}><DatePicker style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="amount" label="المبلغ المدفوع" rules={[{ required: true }]}><Input type="number" min={0.01} step={0.01} /></Form.Item>
          <Form.Item name="payment_method" label="طريقة الدفع" initialValue="cash"><Select options={[{ value: 'cash', label: 'نقدي' }, { value: 'bank_transfer', label: 'تحويل بنكي' }, { value: 'cheque', label: 'شيك' }, { value: 'other', label: 'أخرى' }]} /></Form.Item>
          <Form.Item name="reference_number" label="رقم المرجع أو الشيك"><Input /></Form.Item>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={transferVisible} title="تحويل مخزني" width={680} onCancel={() => setTransferVisible(false)} onOk={() => transferForm.submit()} destroyOnHidden>
        <Form form={transferForm} layout="vertical" onFinish={createTransfer}>
          <Form.Item name="source_warehouse" label="من مخزن" rules={[{ required: true }]}><Select>{warehouses.map((item) => <Select.Option key={item.id} value={item.id}>{item.name} - {item.branch_name}</Select.Option>)}</Select></Form.Item>
          <Form.Item name="destination_warehouse" label="إلى مخزن" rules={[{ required: true }]}><Select>{warehouses.map((item) => <Select.Option key={item.id} value={item.id}>{item.name} - {item.branch_name}</Select.Option>)}</Select></Form.Item>
          <Form.List name="items" initialValue={[{}]}>
            {(fields, { add, remove }) => <>
              {fields.map((field) => <Card size="small" key={field.key} style={{ marginBottom: 8 }} extra={<Button size="small" danger onClick={() => remove(field.name)}>حذف</Button>}>
                <Form.Item name={[field.name, 'spare_part']} label="قطعة الغيار" rules={[{ required: true }]}><Select>{parts.map((item) => <Select.Option key={item.id} value={item.id}>{item.code} - {item.name}</Select.Option>)}</Select></Form.Item>
                <Form.Item name={[field.name, 'quantity']} label="الكمية" rules={[{ required: true }]}><Input type="number" min={1} /></Form.Item>
              </Card>)}
              <Button onClick={() => add({})}>إضافة صنف</Button>
            </>}
          </Form.List>
          <Form.Item name="notes" label="ملاحظات"><Input.TextArea /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default WarehouseManagement;
