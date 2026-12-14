from rest_framework import serializers
from .models import Transaction, Category
from rest_framework_api_key import admin
    
class RequestTransactionSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        queryset=Category.objects.filter(is_active=True),
        slug_field='name'
    )
    
    class Meta:
        model = Transaction
        fields = ['amount', 'description', 'category', 'user']
        
        
class ResponseTransactionSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        queryset=Category.objects.filter(is_active=True),
        slug_field='name'
    )
    
    class Meta:
        model = Transaction
        fields = ['amount', 'description', 'category', 'created_at', 'amount']
        
class QueryParamGetTransactionSerializer(serializers.Serializer):
    dataRange = serializers.ChoiceField(choices=['today', 'weekly', 'monthly', 'all'], required=True)
    viewData = serializers.ChoiceField(choices=['group', 'all'], required=True)
    

class ResponseTransactionGroupSerializer(serializers.Serializer):
    category = serializers.CharField(source='category__name')
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    
class RequestCategorySerializer(serializers.ModelSerializer):
    name = serializers.CharField()
    is_active = serializers.BooleanField(required=False, default=True)
    
    class Meta:
        model= Category
        fields= ['name', 'is_active']