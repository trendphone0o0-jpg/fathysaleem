from rest_framework import serializers
from .models import Company, Route, CompanyPhoneNumber, CompanyResponsible

class CompanyPhoneNumberSerializer(serializers.ModelSerializer):
    phone_type_display = serializers.CharField(source='get_phone_type_display', read_only=True)
    
    class Meta:
        model = CompanyPhoneNumber
        fields = ['id', 'phone_number', 'phone_type', 'phone_type_display', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class CompanyResponsibleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyResponsible
        fields = ['id', 'name', 'job_title', 'phone', 'is_primary', 'is_active']
        read_only_fields = ['id']


class CompanySerializer(serializers.ModelSerializer):
    routes_count = serializers.SerializerMethodField()
    phone_numbers = CompanyPhoneNumberSerializer(many=True, read_only=True)
    responsibles = CompanyResponsibleSerializer(many=True, required=False)
    
    class Meta:
        model = Company
        fields = ['id', 'name', 'image', 'contact_person', 'phone', 'phone_numbers', 'address',
                 'is_active', 'routes_count', 'responsibles', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at', 'phone_numbers']

    def create(self, validated_data):
        responsibles = validated_data.pop('responsibles', [])
        company = super().create(validated_data)
        for responsible_data in responsibles:
            CompanyResponsible.objects.create(company=company, **responsible_data)
        return company

    def update(self, instance, validated_data):
        responsibles = validated_data.pop('responsibles', None)
        company = super().update(instance, validated_data)
        if responsibles is not None:
            company.responsibles.all().delete()
            for responsible_data in responsibles:
                CompanyResponsible.objects.create(company=company, **responsible_data)
        return company
    
    def validate_phone(self, value):
        if value and len(value) != 11:
            raise serializers.ValidationError('يجب أن يكون الهاتف 11 رقم')
        return value
    
    def get_routes_count(self, obj):
        return obj.routes.filter(is_active=True).count()

class RouteSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name', read_only=True)
    
    class Meta:
        model = Route
        fields = ['id', 'company', 'company_name', 'from_location', 'to_location', 
                 'distance_km', 'fixed_salary', 'salary_per_ton', 'salary_24_pallet',
                 'salary_26_pallet', 'salary_28_pallet', 'nollon', 'is_active',
                 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def validate(self, data):
        # Check for duplicate routes for the same company
        company = data.get('company')
        from_location = data.get('from_location')
        to_location = data.get('to_location')
        
        if company and from_location and to_location:
            existing_route = Route.objects.filter(
                company=company,
                from_location=from_location,
                to_location=to_location
            ).exclude(id=self.instance.id if self.instance else None).first()
            
            if existing_route:
                raise serializers.ValidationError(
                    'هذا الخط موجود بالفعل لهذه الشركة'
                )
        
        return data
