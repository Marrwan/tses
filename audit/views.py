from rest_framework import status
from django.db.models import Q
from dateutil.parser import parse

from services.util import CustomApiRequestProcessorBase, CustomAPIResponseUtil
from audit.models import AuditLog
from audit.serializers import AuditLogSerializer
from rest_framework.permissions import IsAuthenticated

from rest_framework.views import APIView

class AuditLogListView(APIView, CustomApiRequestProcessorBase):
    permission_classes = [IsAuthenticated]
    serializer_class = None 

    
    def get(self, request):
        return self.process_request(request, self.fetch_paginated_list, filter_params=self.get_request_filter_params("email", "event"))

    def fetch_paginated_list(self, filter_params):
        queryset = self.fetch_list(filter_params=filter_params)
        page = self.paginate_queryset(queryset, request=self.request)
        data = AuditLogSerializer(page, many=True).data
        return self.get_paginated_list_response(data, queryset.count())

    def fetch_list(self, filter_params):
        queryset = AuditLog.objects.all()
        
        # Filtering
        if filter_params.get("email"):
            queryset = queryset.filter(email__icontains=filter_params.get("email"))
            
        if filter_params.get("event"):
             queryset = queryset.filter(event__iexact=filter_params.get("event"))
             
        if filter_params.get("from_date"):
            try:
                from_date = parse(filter_params.get("from_date"))
                queryset = queryset.filter(created_at__gte=from_date)
            except:
                pass
        
        if filter_params.get("to_date"):
            try:
                to_date = parse(filter_params.get("to_date"))
                queryset = queryset.filter(created_at__lte=to_date)
            except:
                pass
                
        return queryset.order_by("-created_at")
