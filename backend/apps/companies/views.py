from rest_framework import generics, permissions, viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from .models import Company, Route, CompanyPhoneNumber
from .serializers import CompanySerializer, RouteSerializer, CompanyPhoneNumberSerializer

class CompanyPhoneNumberViewSet(viewsets.ModelViewSet):
    """ViewSet for managing company phone numbers"""
    serializer_class = CompanyPhoneNumberSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        company_id = self.request.query_params.get('company_id')
        if company_id:
            return CompanyPhoneNumber.objects.filter(company_id=company_id)
        return CompanyPhoneNumber.objects.all()
    
    @action(detail=False, methods=['post'])
    def add_phone(self, request):
        """Add a new phone number for a company"""
        company_id = request.data.get('company_id')
        phone_number = request.data.get('phone_number')
        phone_type = request.data.get('phone_type', 'primary')
        
        try:
            company = Company.objects.get(id=company_id)
        except Company.DoesNotExist:
            return Response({'error': 'الشركة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)
        
        phone_obj = CompanyPhoneNumber.objects.create(
            company=company,
            phone_number=phone_number,
            phone_type=phone_type
        )
        serializer = self.get_serializer(phone_obj)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['delete'])
    def delete_phone(self, request, pk=None):
        """Delete a phone number"""
        phone = self.get_object()
        phone.delete()
        return Response({'message': 'تم حذف رقم الهاتف بنجاح'})

class CompanyListCreateView(generics.ListCreateAPIView):
    queryset = Company.objects.all()
    serializer_class = CompanySerializer
    permission_classes = [permissions.IsAuthenticated]

class CompanyDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Company.objects.all()
    serializer_class = CompanySerializer
    permission_classes = [permissions.IsAuthenticated]

class RouteListCreateView(generics.ListCreateAPIView):
    serializer_class = RouteSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        company_id = self.request.query_params.get('company_id')
        if company_id:
            return Route.objects.filter(company_id=company_id, is_active=True).order_by('id')
        return Route.objects.select_related('company').order_by('id')

class RouteDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Route.objects.select_related('company').all()
    serializer_class = RouteSerializer
    permission_classes = [permissions.IsAuthenticated]

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def company_routes(request, company_id):
    try:
        company = Company.objects.get(id=company_id)
        routes = Route.objects.filter(company=company, is_active=True)
        serializer = RouteSerializer(routes, many=True)
        return Response(serializer.data)
    except Company.DoesNotExist:
        return Response({'error': 'الشركة غير موجودة'}, status=404)
