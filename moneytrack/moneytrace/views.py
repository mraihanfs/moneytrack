import logging
from datetime import timedelta
from django.db.models.aggregates import Sum
from django.http import HttpResponse, JsonResponse
from .models import Category, Transaction
from django.views.decorators.http import require_http_methods
from django.views import View, generic
from django.contrib.auth import authenticate,  logout, models
from django.contrib.sessions.models import Session
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from .core.permission import HasApiKeyWithPrefix
from .serializers import  RequestTransactionSerializer, ResponseTransactionGroupSerializer, ResponseTransactionSerializer, QueryParamGetTransactionSerializer

logger = logging.getLogger(__name__)

# Create your views here.



def check_if_account_had_session(user):
    unexpired_sessions = Session.objects.filter(
        expire_date__gte=timezone.now())
    for session in unexpired_sessions:
        if str(user.pk) == session.get_decoded().get('_auth_user_id'):
            return True
    return False


@require_http_methods(['GET'])
class IndexView (generic.ListView):
    context_object_name = 'latest_transasction'
    model = Transaction

    def get_queryset(self):
        return Transaction.objects.order_by('transaction_date')[-5]

class TransactionView(APIView):
    permission_classes = [HasApiKeyWithPrefix]

    def get(self, request):
        name = request.api_key_prefix
        
        serializer = QueryParamGetTransactionSerializer(data=request.query_params)
        if not serializer.is_valid():
            logger.warning(f"Invalid query params: {serializer.errors}")
            return JsonResponse({"message": "Invalid query params", "errors": serializer.errors}, status=400)
        logger.debug(f"Data params we received is {request.query_params.get('dataRange')} and {request.query_params.get('viewData')}")
        dataRange = serializer.validated_data.get('dataRange')
        viewData = serializer.validated_data.get('viewData')
        rangeData = None
        dataResponse = None
        if dataRange is not None and dataRange != "":
            match (dataRange.lower()):
                case 'today':
                    rangeDate = timezone.now().date()
                case 'weekly':
                    rangeDate = timezone.now().date() - timedelta(days=7)
                case 'monthly':
                    rangeDate = timezone.now().date() - timedelta(days=30)
                case 'all':
                    rangeDate = timezone.now().date() - timedelta(days=365*100)
                case _:
                    return JsonResponse({"message": "Please input a valid data range"}, status=400)
            if viewData is not None and viewData != "":
                match (viewData.lower()):
                    case 'group':
                        dataTransaction = Transaction.objects.filter(user=name, created_at__date__gte=rangeDate).values('category__name').annotate(total_amount=Sum('amount'))
                        logger.debug(f"Data from query is {dataTransaction}")
                        dataResponse = ResponseTransactionGroupSerializer(dataTransaction, many=True).data
                    case 'all':
                        dataTransaction = Transaction.objects.filter(user=name, created_at__date__gte=rangeDate).order_by('-created_at')
                        logger.debug(f"Data from query is {dataTransaction}")
                        dataResponse = ResponseTransactionSerializer(dataTransaction, many=True).data
                    case _:
                        return JsonResponse({"message": "Please input a valid view data"}, status=400)
            logger.debug(f"Data we received from {request.api_key_prefix} is {dataTransaction}")
        if dataResponse != None and dataResponse != "":
            return JsonResponse(dataResponse, safe=False, status=200)
        logger.warning(f"Data with name {name} not found")
        return JsonResponse({"message": "Data with this name: " + name + " is not found, Please use another token"}, status=404)

    def post(self, req):
        try:
            name = req.api_key_prefix
            obj = req.data.copy()
            logger.info(f"Data we received from {req.api_key_prefix}")
            newdata = {**obj, 'user': name}
            serializer = RequestTransactionSerializer(data=newdata)
            if serializer.is_valid():
                serializer.save()
                return JsonResponse({
                    "status": "success",
                    "message": "Transaction created successfully",
                    "id": serializer.instance.id
                }, status=201)
            return Response(serializer.errors, status=400)
        except Exception as e:
            logger.error(f"Data failed to save with error {e}")
            return HttpResponse(f"Data failed to save with error {e}", status=500)


class CategoryView(APIView):
    permission_classes = [HasApiKeyWithPrefix]
    
    def get(self, request):
        data = Category.objects.values_list().order_by('name').filter(is_active=True)
        dataJson = []
        for d in data:
            dataJson.append({'id': d[0], 'name': d[3]})
        return JsonResponse(dataJson, safe=False)
        
class Home(APIView):

    def get(self, request):
        content = {'message': 'Hello, World!'}
        return Response(content)
    
class MyTokenObtainPairView(TokenObtainPairView):
    serializer_class = MyTokenObtainPairSerializer