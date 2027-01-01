from django.db import models
from django.core.validators import RegexValidator

class Company(models.Model):
    name = models.CharField(max_length=100, verbose_name='اسم الشركة')
    image = models.ImageField(upload_to='companies/', blank=True, null=True, verbose_name='شعار الشركة')
    contact_person = models.CharField(max_length=100, verbose_name='الشخص المسؤول')
    phone = models.CharField(max_length=11, blank=True, null=True, verbose_name='هاتف الشركة الأساسي')
    address = models.TextField(verbose_name='عنوان الشركة')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'شركة'
        verbose_name_plural = 'الشركات'

    def __str__(self):
        return self.name
    
    def add_phone_number(self, phone_number, phone_type='primary'):
        """Add a phone number for this company"""
        return CompanyPhoneNumber.objects.create(
            company=self,
            phone_number=phone_number,
            phone_type=phone_type
        )
    
    def get_all_phones(self):
        """Get all phone numbers for this company"""
        return self.phone_numbers.filter(is_active=True)


class CompanyPhoneNumber(models.Model):
    PHONE_TYPE_CHOICES = [
        ('primary', 'الرقم الأساسي'),
        ('secondary', 'رقم ثاني'),
        ('fax', 'الفاكس'),
        ('other', 'أخرى'),
    ]
    
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='phone_numbers', verbose_name='الشركة')
    phone_number = models.CharField(
        max_length=11, 
        verbose_name='رقم الهاتف',
        validators=[RegexValidator(
            regex=r'^[0-9]{11}$',
            message='يجب أن يكون الهاتف 11 رقم'
        )]
    )
    phone_type = models.CharField(max_length=20, choices=PHONE_TYPE_CHOICES, default='primary', verbose_name='نوع الهاتف')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'رقم هاتف الشركة'
        verbose_name_plural = 'أرقام هواتف الشركات'
        unique_together = ['company', 'phone_number']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.company.name} - {self.phone_number} ({self.get_phone_type_display()})"


class CompanyResponsible(models.Model):
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name='responsibles',
        verbose_name='الشركة',
    )
    name = models.CharField(max_length=100, verbose_name='اسم المسؤول')
    job_title = models.CharField(max_length=100, verbose_name='الوظيفة')
    phone = models.CharField(
        max_length=11,
        verbose_name='رقم التليفون',
        validators=[RegexValidator(r'^[0-9]{11}$', 'يجب أن يكون الهاتف 11 رقم')],
    )
    is_primary = models.BooleanField(default=False, verbose_name='مسؤول رئيسي')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مسؤول الشركة'
        verbose_name_plural = 'مسؤولو الشركات'
        ordering = ['-is_primary', '-created_at']

    def __str__(self):
        return f'{self.company.name} - {self.name} ({self.job_title})'

    def save(self, *args, **kwargs):
        if self.is_primary:
            CompanyResponsible.objects.filter(
                company=self.company,
                is_primary=True,
            ).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)


class Route(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='routes', verbose_name='الشركة')
    from_location = models.CharField(max_length=100, verbose_name='من')
    to_location = models.CharField(max_length=100, verbose_name='إلى')
    distance_km = models.IntegerField(verbose_name='المسافة (كم)')
    fixed_salary = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='الراتب الثابت')
    salary_per_ton = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='راتب الحمولة بالطن')
    salary_24_pallet = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='راتب 24 بالته')
    salary_26_pallet = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='راتب 26 بالته')
    salary_28_pallet = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='راتب 28 بالته')
    nollon = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='النولون (قيمة الرحلة بين الجراج والشركة)')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'خط سير'
        verbose_name_plural = 'خطوط السير'
        unique_together = ['company', 'from_location', 'to_location']

    def __str__(self):
        return f"{self.company.name}: {self.from_location} ← {self.to_location}"
