import React, { useCallback, useEffect, useState } from 'react';
import { Button, Card, Form, Input, InputNumber, Select, Table, Tag, message } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { sparePartsAPI, fetchAllPages } from '../services/api';

const CreatePurchaseInvoice = () => {
  const [suppliers, setSuppliers] = useState([]);
  const [parts, setParts] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allSuppliers, allParts, allWarehouses, allInvoices, allCategories] = await Promise.all([
        fetchAllPages(sparePartsAPI.getSuppliers),
        fetchAllPages(sparePartsAPI.getSpareParts),
        fetchAllPages(sparePartsAPI.getWarehouses),
        fetchAllPages(sparePartsAPI.getPurchaseInvoices),
        fetchAllPages(sparePartsAPI.getCategories),
      ]);
      setSuppliers(allSuppliers); setParts(allParts);
      setWarehouses(allWarehouses.filter((item) => item.warehouse_type === 'new_parts' && item.is_active));
      setInvoices(allInvoices);
      setCategories(allCategories);
    } catch (error) { message.error(error.response?.data?.detail || 'تعذر تحميل بيانات فاتورة التوريد'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const submit = async (values) => {
    try {
      const items = [];
      for (const item of values.items) {
        let sparePartId = item.spare_part;
        if (item.spare_part === 'manual') {
          let categoryId = item.category;
          if (item.category === 'manual') {
            const categoryResponse = await sparePartsAPI.createCategory({
              name: item.category_name,
              code: item.category_code || undefined,
              description: 'تصنيف أضيف من فاتورة المورد',
            });
            categoryId = categoryResponse.data.id;
          }
          const partResponse = await sparePartsAPI.createSparePart({
            name: item.manual_part_name,
            category: categoryId,
            supplier: values.supplier,
            tracking_mode: 'quantity',
            unit_price: Number(item.unit_price),
            min_stock_level: Number(item.min_stock_level || 5),
          });
          sparePartId = partResponse.data.id;
        }
        items.push({
          spare_part: sparePartId,
          description: item.description || '',
          quantity: Number(item.quantity),
          quantity_received: 0,
          unit_price: Number(item.unit_price),
          warehouse: item.warehouse,
          procurement_source: 'approved_supplier',
        });
      }
      await sparePartsAPI.createPurchaseInvoice({
        invoice_number: values.invoice_number,
        supplier: values.supplier,
        invoice_date: values.invoice_date,
        payment_type: values.payment_type || 'cash',
        status: 'pending',
        notes: values.notes || '',
        items,
      });
      message.success('تم إنشاء فاتورة التوريد');
      form.resetFields();
      load();
    } catch (error) {
      const detail = error.response?.data?.detail || error.response?.data?.items || 'تعذر إنشاء الفاتورة';
      message.error(typeof detail === 'string' ? detail : 'تحقق من بيانات الأصناف والمخازن');
    }
  };

  return (
    <div dir="rtl">
      <div style={{ marginBottom: 16 }}><h1 style={{ margin: 0 }}>فاتورة توريد قطع غيار</h1><small>توريد المورد إلى مخزن قطع جديدة مع إنشاء وحدات وتسلسل رقمي عند الاعتماد</small></div>
      <Card title="فاتورة جديدة" style={{ marginBottom: 16 }}>
        <Form form={form} layout="vertical" onFinish={submit}>
          <Card size="small" style={{ marginBottom: 12 }}>
            <Form.Item name="invoice_number" label="رقم فاتورة المورد" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item name="supplier" label="المورد" rules={[{ required: true }]}><Select>{suppliers.map((item) => <Select.Option key={item.id} value={item.id}>{item.name}</Select.Option>)}</Select></Form.Item>
            <Form.Item name="invoice_date" label="تاريخ الفاتورة" rules={[{ required: true }]}><Input type="date" /></Form.Item>
            <Form.Item name="payment_type" label="طريقة الدفع" initialValue="cash"><Select options={[{ value: 'cash', label: 'نقدي' }, { value: 'credit', label: 'آجل' }]} /></Form.Item>
            <Form.Item name="notes" label="ملاحظات"><Input.TextArea /></Form.Item>
          </Card>
          <Form.List name="items" initialValue={[{}]}>
            {(fields, { add, remove }) => <>
              {fields.map((field) => <Card size="small" key={field.key} extra={<Button danger size="small" onClick={() => remove(field.name)}>حذف الصنف</Button>} style={{ marginBottom: 8 }}>
                <Form.Item name={[field.name, 'spare_part']} label="قطعة الغيار" rules={[{ required: true }]}>
                  <Select>
                    {parts.map((item) => <Select.Option key={item.id} value={item.id}>{item.code} - {item.name}</Select.Option>)}
                    <Select.Option value="manual">+ صنف غير موجود / إدخال يدوي</Select.Option>
                  </Select>
                </Form.Item>
                <Form.Item noStyle shouldUpdate={(prev, curr) => prev.items?.[field.name]?.spare_part !== curr.items?.[field.name]?.spare_part}>
                  {() => form.getFieldValue(['items', field.name, 'spare_part']) === 'manual' && (
                    <>
                      <Form.Item name={[field.name, 'category']} label="تصنيف الصنف" rules={[{ required: true }]}>
                        <Select>
                          {categories.map((category) => <Select.Option key={category.id} value={category.id}>{category.name}</Select.Option>)}
                          <Select.Option value="manual">+ تصنيف جديد يدويًا</Select.Option>
                        </Select>
                      </Form.Item>
                      <Form.Item noStyle shouldUpdate={(prev, curr) => prev.items?.[field.name]?.category !== curr.items?.[field.name]?.category}>
                        {() => form.getFieldValue(['items', field.name, 'category']) === 'manual' && (
                          <Card size="small" style={{ marginBottom: 12, background: '#f8fafc' }}>
                            <Form.Item name={[field.name, 'category_name']} label="اسم التصنيف الجديد" rules={[{ required: true }]}><Input /></Form.Item>
                            <Form.Item name={[field.name, 'category_code']} label="كود التصنيف (اختياري)"><Input /></Form.Item>
                          </Card>
                        )}
                      </Form.Item>
                      <Form.Item name={[field.name, 'manual_part_name']} label="اسم الصنف الجديد" rules={[{ required: true }]}><Input /></Form.Item>
                      <Form.Item name={[field.name, 'min_stock_level']} label="حد التنبيه" initialValue={5}><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
                    </>
                  )}
                </Form.Item>
                <Form.Item name={[field.name, 'warehouse']} label="مخزن القطع الجديدة" rules={[{ required: true }]}><Select>{warehouses.map((item) => <Select.Option key={item.id} value={item.id}>{item.name} - {item.branch_name}</Select.Option>)}</Select></Form.Item>
                <Form.Item name={[field.name, 'quantity']} label="الكمية" rules={[{ required: true }]}><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
                <Form.Item name={[field.name, 'unit_price']} label="سعر الوحدة" rules={[{ required: true }]}><InputNumber min={0} step={0.01} style={{ width: '100%' }} /></Form.Item>
                <Form.Item name={[field.name, 'description']} label="الوصف"><Input /></Form.Item>
              </Card>)}
              <Button icon={<PlusOutlined />} onClick={() => add({})}>إضافة صنف فاتورة</Button>
            </>}
          </Form.List>
          <Button type="primary" htmlType="submit" style={{ marginTop: 16 }}>حفظ الفاتورة كقيد توريد معلّق</Button>
        </Form>
      </Card>
      <Card title="الفواتير الأخيرة">
        <Table rowKey="id" loading={loading} dataSource={invoices} pagination={{ pageSize: 10 }} columns={[
          { title: 'الرقم', dataIndex: 'invoice_number' }, { title: 'المورد', dataIndex: 'supplier_name' },
          { title: 'التاريخ', dataIndex: 'invoice_date' }, { title: 'الإجمالي', dataIndex: 'total_amount', render: (v) => `${Number(v || 0).toLocaleString('ar-EG')} ج.م` },
          { title: 'الحالة', dataIndex: 'status', render: (v) => <Tag color={v === 'received' ? 'green' : v === 'partial' ? 'gold' : 'blue'}>{v}</Tag> },
        ]} />
      </Card>
    </div>
  );
};

export default CreatePurchaseInvoice;
